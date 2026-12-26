"""Native chart encoding, dependency owners, guardrails and measured app observations."""

from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase, skipUnless

from numbers_lab import calculation as ca
from numbers_lab import chart_setup, check, create, drawings, linked, read, util
from numbers_lab import formulas as fm
from numbers_lab.archive import Document
from numbers_lab.wire import FormatError
from numbers_lab.wire import Message as M

ROOT = Path(__file__).resolve().parents[1]
HAVE_SEEDS = (create.SEED_DIR / "manifest.json").is_file()
HAVE_CHARTS = (linked.DIR / "manifest.json").is_file()
HAVE_CONTROLS = (ROOT / "research/controls/manifest.jsonl").is_file()


def inspect_graph(test, d):
    wrappers = d.of_kind(5021)
    mediators = {r.oid: r.body.string(2) for r in d.of_kind(12006)}
    engine = d.body(ca.anchor(d))
    tracker = engine.sub(2)
    identifiers = {m.get(1): fm.from_cf(m.sub(2)) for m in map(M, tracker.sub(3).all(1))}
    owners = {r.body.rid(11): r for r in d.of_kind(4008) if r.body.get(3) == 2}
    test.assertEqual(len(owners), len(wrappers))
    test.assertEqual(len(set(mediators.values())), len(wrappers))
    test.assertEqual(set(owners), {r.oid for r in wrappers})
    for r in wrappers:
        meta = r.body.sub(10000)
        mid = meta.rid(8)
        uid = mediators[mid]
        test.assertEqual(uid, identifiers[owners[r.oid].body.get(2)])
        test.assertEqual(uid, fm.from_pair(owners[r.oid].body.sub(1)))
        test.assertIn(owners[r.oid].oid, tracker.refs(6))
        test.assertIn(r.oid, d.body(r.body.sub(1).rid(2), 2).refs(2))
        test.assertIn(mid, r.infos[0].packed(5))
        test.assertEqual(
            set(owners[r.oid].infos[0].packed(5)),
            set(owners[r.oid].body.sub(13).refs(1) + owners[r.oid].body.sub(15).refs(1)),
        )
        m = d.body(mid)
        axis = 8 if m.sub(3).get(5) == 1 else 7
        test.assertEqual(1 + len(m.sub(3).all(1)), len(owners[r.oid].body.sub(axis).all(1)))
        test.assertEqual(m.sub(1).get(3), len(m.sub(3).all(1)))
    test.assertEqual(tracker.get(5), sum(len(r.body.all(4)) for r in d.of_kind(4009)))


class Basics(TestCase):
    def test_palette(self):
        self.assertEqual(len(linked.CODES), 26)
        self.assertEqual(chart_setup.SHAPES.keys(), linked.CODES.keys())
        self.assertNotIn("3D donut", linked.CODES)

    def test_xy(self):
        t = fm.Context("", "Study", "Pairs", 3, 2, 1, 0)
        labels, groups, coords = linked.data(t, "scatter", [0, 1], [["X", "Y"], [1, 2], [3, 4]])
        self.assertEqual(
            (labels, groups, coords), (["X", "Y"], ["Untitled 1", "Untitled 2"], [[1.0, 3.0], [2.0, 4.0]])
        )

    def test_unsupported_chart(self):
        for kind in ["3D donut", "pivot", "pie-chart", 0]:
            with self.subTest(kind=kind), self.assertRaises(FormatError):
                linked.control(kind)

    def test_pie_zero_total(self):
        with self.assertRaises(FormatError):
            linked.data(
                fm.Context("", "S", "T", 3, 2, 1, 1), "pie", [1], [["A", "B"], ["One", 0], ["Two", 0]]
            )

    def test_category_uniqueness(self):
        with self.assertRaises(FormatError):
            linked.data(
                fm.Context("", "S", "T", 3, 2, 1, 1), "line", [1], [["A", "B"], ["One", 2], ["one", 3]]
            )

    def test_object_clearance(self):
        with self.assertRaises(FormatError):
            drawings.reserve([(0, 0, 50, 50)], (50, 50, 100, 100), (10, 10, 10, 10))

    def test_source_programs(self):
        t = fm.Context("35D09B0B-CAC2-4FB7-8205-8F3F00E286ED", "S", "T", 5, 2, 1, 1)
        for by_row, expected in ((False, 1), (True, 4)):
            x = linked.mediator(t, [1], t.uid, by_row)
            self.assertEqual(x.sub(1).get(3), expected)
            self.assertEqual(len(x.sub(3).all(1)), expected)
            self.assertEqual(len(x.sub(3).all(3)), 4)
            self.assertEqual(len(x.sub(3).all(4)), 1)
            self.assertEqual(fm.from_cf(M(x.sub(3, 1, 1).all(1)[0]).sub(28, 1)), t.uid)


@skipUnless(HAVE_SEEDS and HAVE_CHARTS, "Requires local table and chart controls")
class Builds(TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.dir = Path(tmp.name)
        self.dest = self.dir / "New.numbers"

    def test_registry(self):
        result = chart_setup.register(linked.DIR, check_only=True)
        self.assertEqual(result["trial_builds"], 26)
        self.assertFalse(result["installed"])

    def test_build_atlas(self):
        plan = util.load(ROOT / "examples/charts/Atlas.json")
        info = create.create(plan, self.dest)
        self.assertEqual(info["charts"], 26)
        with Document(self.dest) as d:
            inspect_graph(self, d)
            self.assertEqual(check.structural(d)["notes"], [])
            self.assertEqual(read.verify_plan(read.project(d), plan, strict=True)["verified_cells"], 71)

    def test_build_linked(self):
        plan = util.load(ROOT / "examples/charts/Linked.json")
        r = create.create(plan, self.dest)
        self.assertEqual((r["sheets"], r["tables"], r["charts"], r["formulas"]), (3, 4, 5, 3))
        with Document(self.dest) as d:
            inspect_graph(self, d)

    def test_no_pins(self):
        with self.assertRaises(FormatError):
            create.create(chart_setup.demo("column"), self.dest, _chart_root=self.dir)
        self.assertFalse(self.dest.exists())

    def test_malformed_sources(self):
        for kind, patch in [
            ("bar", {"header_columns": 0}),
            ("bubble", {"header_columns": 1}),
            ("column", {"footer_rows": 1}),
            ("pie", {"rows": [["A", "B"], ["One", -1], ["Two", 3]]}),
            ("area", {"rows": [["A", "B"], ["First", None], ["Last", 1]]}),
            ("mixed", {"rows": [["A", "B"], ["F", 1], ["L", 2]]}),
        ]:
            p = chart_setup.demo(kind)
            p["sheets"][0]["tables"][0].update(patch)
            with self.subTest(kind=kind), self.assertRaises(FormatError):
                create.create(p, self.dest)
            self.assertFalse(self.dest.exists())

    def test_incorrect_bindings(self):
        for changes in [
            dict(source_sheet="Missing"),
            dict(table="Missing"),
            dict(axis="A"),
            dict(box=[50, 50, 300, 300]),
            dict(box=[80, 360, 300, 245]),
        ]:
            p = chart_setup.demo("pie")
            p["sheets"][0]["charts"][0].update(changes)
            with self.subTest(changes=changes), self.assertRaises(FormatError):
                create.create(p, self.dest)
            self.assertFalse(self.dest.exists())

    def test_fallback_guards(self):
        for kind, fallback in [("donut", 5), ("radar", 2)]:
            with linked.control(kind) as d:
                (r,) = d.of_kind(5021)
                self.assertEqual(r.payloads[1], bytes([8, fallback]))
                with self.assertRaises(FormatError):
                    r.changed(r.body.within((10000,), lambda m: m.put(1, 1)))


@skipUnless(HAVE_CONTROLS, "Requires archived local evidence")
class Native(TestCase):
    def test_second_edit(self):
        from research import atlas

        results = [
            atlas.verify(k, x, stale)
            for k, x, stale in [("096", 12, True), ("097", 21, False), ("098", 14, False)]
        ]
        self.assertTrue(all(len(x["charts"]) == 26 for x in results))
        for k in linked.CODES:
            self.assertEqual(len({repr(x["charts"][k]) for x in results}), 3, k)

    def test_native_graph(self):
        from research.probe import file

        for i in ("096", "097", "098"):
            with Document(file(i)) as d:
                inspect_graph(self, d)

    def test_native_chart_readback(self):
        from research.chart_trials import trial
        from research.probe import file

        for n, val in [("072", 12), ("073", 22), ("074", 15)]:
            with Document(file(n)) as d:
                b = read.project(d)
                checks = read.verify_plan(b, trial(val, n == "072"), strict=True)
                self.assertEqual(checks["pending_recalculation"], n == "072")
                self.assertEqual(checks["verified_formulas"], 3)

    def test_native_style_inheritance(self):
        from research.probe import file

        with Document(file("097")) as d:
            a = read.project(d)["sheets"][0]["tables"][0]["cells"][0]
            self.assertNotIn("bold", a["style"])
            self.assertTrue(a["inherited_style"]["bold"])

    def test_raw_chart_patch(self):
        from research.probe import file

        for k, cell, stored in [("099", 10, 10), ("100", 30, 10), ("111", 35, 35)]:
            with Document(file(k)) as d:
                s = read.project(d)["sheets"][0]
                t = s["tables"][0]
                self.assertTrue(read.match_value(read.values_by_address(t)["B2"], cell))
                self.assertEqual([c["cached_grid"][0][0] for c in s["objects"]], [stored, stored])

    def test_package_change(self):
        from research.probe import file

        with Document(file("101")) as a, Document(file("102")) as b:
            self.assertEqual(a.container, "package+Index.zip")
            self.assertEqual(b.container, "zip+Index")
            self.assertTrue(check.compare(a, b)["formula_programs_identical"])
            t = read.project(b)["sheets"][0]["tables"][0]
            self.assertTrue(read.match_value(read.values_by_address(t)["B4"], 5))
