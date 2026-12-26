"""Chart lengths, every point at both ends, category labels and native dependency tiles."""

from copy import deepcopy
from unittest import TestCase, skipUnless

from examples.series import expectations, sample
from numbers_lab import chart_setup, charts, check, create, formulas, linked, read, trace
from numbers_lab.archive import Document
from numbers_lab.wire import FormatError, Message
from tests.test_charts import HAVE_CHARTS, inspect_graph
from tests.test_workbooks import HAVE_SEEDS, TempLab


def source(days=21, columns=2):
    return formulas.Context("35D09B0B-CAC2-4FB7-8205-8F3F00E286ED", "Log", "Series", days + 1, columns, 1, 1)


def plan_for(kind, count):
    p = chart_setup.demo(kind)
    sh = p["sheets"][0]
    table = sh["tables"][0]
    table["row_height"] = 22
    rows = table["rows"]
    del rows[1:]
    for i in range(1, count + 1):
        numbers = [i + 2 * j for j in range(chart_setup.SHAPES[kind])]
        rows.append(numbers if kind in linked.XY else [f"S{i:03d}", *numbers])
    sh["charts"][0]["box"][:2] = [510, 90]
    return p


class ChartLimits(TestCase):
    def test_previous_limit_and_new_boundary(self):
        spec = dict(type="line", table="Series", box=[0, 0, 400, 200])
        for days in (2, 20, 21, 127, 128, 129, 255, 256, 257, 365, 366):
            with self.subTest(days=days):
                _, t, cols, _ = linked.config(spec, "Log", [source(days)])
                self.assertEqual(t.rows - t.hr, days)
                self.assertEqual(cols, [1])
        for days in (1, 367, 4095):
            with self.subTest(days=days), self.assertRaisesRegex(FormatError, "body rows"):
                linked.config(spec, "Log", [source(days)])
        with self.assertRaisesRegex(FormatError, "numeric columns"):
            linked.config(spec, "Log", [source(21, 8)])

    def test_point_count_and_labels_never_silently_shrink(self):
        rows = plan_for("column", 366)["sheets"][0]["tables"][0]["rows"]
        for wrong in [rows[:-1], rows + [["Extra", 0]], rows[:-1] + [["Missing"]]]:
            with self.assertRaisesRegex(FormatError, "incomplete"):
                linked.data(source(366), "column", [1], wrong)
        for last in [["S001", 0], ["S366", None], ["S366", ""], ["S366", False]]:
            with self.subTest(last=last), self.assertRaises(FormatError):
                linked.data(source(366), "column", [1], rows[:-1] + [last])

    def test_category_program_order_matters(self):
        for n in (21, 129, 366):
            t = source(n)
            program = linked.mediator(t, [1], "series").sub(3)
            names = program.all(3)
            self.assertEqual(len(names), n)
            self.assertEqual(names[0], linked.program(t.uid, 0, 1))
            self.assertEqual(names[-1], linked.program(t.uid, 0, n))
            for changed in (names[:-1], names[:-1] + names[:1], names[::-1]):
                self.assertNotEqual(charts.source_digest(program), charts.source_digest(program.replace(3, changed)))

    def test_independent_comparison_for_every_supported_length(self):
        for n in range(2, linked.MAX_POINTS + 1):
            with self.subTest(n=n):
                chart = expectations(n, 0, 20)["charts"][0]
                expected = [0] + [4 + (i * 3) % 5 for i in range(2, n)] + [20]
                self.assertEqual(chart["values"], expected)
                self.assertEqual(len(chart["labels"]), n)
                self.assertEqual(chart["labels"][-1], f"D{n:03d}")
        for n, totals in [(21, [138, 156, 179]), (70, [434, 452, 475]), (366, [2208, 2226, 2249])]:
            for j, (x, y) in enumerate([(11, 14), (29, 14), (29, 37)]):
                checks = expectations(n, x, y)["cells"]
                self.assertEqual([c["value"] for c in checks[-2:]], [totals[j], j])
        with self.assertRaises(ValueError):
            expectations(367)

    def test_example_has_independent_endpoints(self):
        baseline, after = sample(), sample(first=29, last=37)
        self.assertEqual(len(baseline["sheets"]), 3)
        self.assertEqual(sum(len(s["tables"]) for s in baseline["sheets"]), 7)
        for p, results in [(baseline, [11, 14, 434, 0]), (after, [29, 37, 475, 2])]:
            rows = p["sheets"][0]["tables"][1]["rows"]
            self.assertEqual([r[1]["expected"] for r in rows[1:]], results)
            programs = [
                cell for sh in p["sheets"] for table in sh["tables"] for row in table["rows"]
                for cell in row if isinstance(cell, dict) and "formula" in cell
            ]
            self.assertEqual(len(programs), 144)
        for kw in [dict(days=1), dict(days=367), dict(first=-1), dict(last=True)]:
            with self.assertRaises(ValueError):
                sample(**kw)


@skipUnless(HAVE_SEEDS and HAVE_CHARTS, "Requires registered table and chart controls")
class LinkedSeries(TempLab):
    def verify_kind(self, kind, n):
        p = plan_for(kind, n)
        dest = self.base / f"{kind}-{n}.numbers"
        create.create(p, dest)
        with Document(dest) as doc:
            inspect_graph(self, doc)
            self.assertFalse(check.structural(doc)["notes"])
            book = read.project(doc)
            read.verify_plan(book, p, strict=True)
            chart, = book["sheets"][0]["objects"]
            values = chart["cached_grid"]
            if kind in linked.ONE:
                values = [[series[0] for series in values]]
            expected = [[i + 2 * j for i in range(1, n + 1)] for j in range(chart_setup.SHAPES[kind])]
            self.assertEqual(values, expected)
            owner, = [obj.body for obj in doc.of_kind(4008) if obj.body.get(3) == 2]
            coordinates = set()
            origins = []
            for oid in owner.sub(13).refs(1):
                bucket = doc.body(oid, 4009)
                origins.append((bucket.get(3), bucket.get(2)))
                for node in map(Message, bucket.all(4)):
                    col, row = node.get(1), node.get(2)
                    self.assertEqual((bucket.get(2), bucket.get(3)), (col // 32 * 32, row // 128 * 128))
                    self.assertNotIn((col, row), coordinates)
                    coordinates.add((col, row))
            self.assertEqual(origins, sorted(set(origins)))
            self.assertIn((255, 0), coordinates)
            self.assertEqual(origins[:2], [(0, 0), (0, 224)])
            categories = {row for col, row in coordinates if col == 2}
            self.assertEqual(categories, set() if kind in linked.XY else set(range(n)))
            series = {row for col, row in coordinates if col == 1}
            self.assertEqual(series, set(range(n if kind in linked.ONE else chart_setup.SHAPES[kind])))

    def test_all_types_at_21(self):
        for kind in chart_setup.SHAPES:
            with self.subTest(kind=kind):
                self.verify_kind(kind, 21)

    def test_all_types_at_366(self):
        for kind in chart_setup.SHAPES:
            with self.subTest(kind=kind):
                self.verify_kind(kind, 366)

    def test_beyond_cap_has_no_output(self):
        with self.assertRaisesRegex(FormatError, "367 body rows"):
            create.create(plan_for("line", 367), self.src)
        self.assertFalse(self.src.exists())

    def test_shifted_program_or_missing_point_fails(self):
        p = plan_for("line", 21)
        create.create(p, self.src)
        with Document(self.src) as doc:
            book = read.project(doc)
        for key in ("cached_grid", "source_program_sha256", "column_labels"):
            trial = deepcopy(book)
            chart = trial["sheets"][0]["objects"][0]
            if key == "cached_grid":
                chart[key][-1].pop()
            elif key == "column_labels":
                chart[key][-1] = chart[key][0]
            else:
                chart[key] = "0" * 64
            with self.subTest(key=key), self.assertRaises(FormatError):
                read.verify_plan(trial, p, strict=True)

    def test_typed_series_guards_and_missing_computed_point(self):
        p = sample(days=21, first=0, last=1)
        create.create(p, self.src)
        with Document(self.src) as doc:
            b = read.project(doc)
        expected = expectations(days=21, first=0, last=1)
        expected["pending_recalculation"] = True
        self.assertTrue(check.assertions(b, expected)["ok"])
        for bad in (True, "1", None):
            trial = deepcopy(expected)
            trial["charts"][0]["values"][-1] = bad
            with self.subTest(value=bad), self.assertRaises(FormatError):
                check.assertions(b, trial)
        del p["sheets"][1]["tables"][0]["rows"][-1][-1]["expected"]
        with self.assertRaisesRegex(FormatError, "missing fields"):
            read.verify_plan(b, p, strict=True)

    def test_cross_sheet_links_at_both_ends(self):
        p = sample(days=366)
        result = create.create(p, self.src)
        self.assertEqual((result["formulas"], result["charts"]), (736, 1))
        with Document(self.src) as doc:
            inspect_graph(self, doc)
            book = read.project(doc)
            read.verify_plan(book, p, strict=True)
            chart, = book["sheets"][0]["objects"]
            self.assertEqual(chart["column_labels"][::365], ["D001", "D366"])
            self.assertEqual(chart["cached_grid"][0][::365], [11, 14])
            for cell, target in [("B2", "B2"), ("B3", "B367")]:
                info = trace.inspect(doc, "Overview", "Inputs", cell, limit=80)
                self.assertEqual(len(info["related_charts"]), 1)
                direct = info["downstream"]["formulas"][0]
                self.assertEqual((direct["sheet"], direct["table"], direct["cell"]), ("Log", "Daily", target))
