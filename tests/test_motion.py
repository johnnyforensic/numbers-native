"""Identity, formula and error checks for row and column relocation."""

from unittest import TestCase, skipUnless

from numbers_lab import create, grid, motion, read, snapshot, util
from numbers_lab import formulas as fm
from numbers_lab.archive import Document
from numbers_lab.wire import FormatError
from tests.test_workbooks import HAVE_SEEDS, ROOT, TempLab, plan, workbook


def state(book, units=5, price=2):
    def values(sheet, name):
        return read.values_by_address(read.find_table(book, sheet, name))

    parts = values("Workshop", "Parts")
    checks = values("Workshop", "Checks")
    second = values("Linked", "Second")
    total = 12 + 42 + 27 + units * price
    expectations = [
        (
            parts,
            {
                "A2": "Oak",
                "A3": "Elm",
                "A4": "Pine",
                "A5": "Ash",
                "B1": "Price",
                "C1": "Units",
                "B5": price,
                "C5": units,
                "C6": 19 + units,
                "D2": 12,
                "D3": 42,
                "D4": 27,
                "D5": units * price,
                "D6": total,
            },
        ),
        (checks, {"B2": units, "C2": units, "D2": total, "B3": 7, "C3": 7, "D3": total}),
        (second, {"B2": units, "C2": units * price, "B3": 19 + units, "C3": total}),
    ]
    for cells, items in expectations:
        for addr, v in items.items():
            if not read.match_value(cells[addr], v):
                raise AssertionError((addr, v, cells[addr]))
    programs = [
        (
            parts,
            {
                "D2": "=C2*B2",
                "D3": "=C3*B3",
                "D4": "=C4*B4",
                "D5": "=C5*B5",
                "C6": "=SUM(C2:C5)",
                "D6": "=SUM(D2:D5)",
            },
        ),
        (
            checks,
            {
                "B2": "=Workshop::Parts::C5",
                "C2": "=Workshop::Parts::$C$5",
                "D2": "=SUM(Workshop::Parts::D2:D5)",
                "B3": "=Workshop::Parts::C3",
                "C3": "=Workshop::Parts::$C$3",
                "D3": "=Workshop::Parts::D6",
            },
        ),
        (
            second,
            {
                "B2": "=Workshop::Parts::C5",
                "C2": "=Workshop::Parts::D5",
                "B3": "=SUM(Workshop::Parts::$C$2:$C$5)",
                "C3": "=Workshop::Checks::D2",
            },
        ),
    ]
    for cells, items in programs:
        for addr, v in items.items():
            if cells[addr]["formula"].get("expression") != v:
                raise AssertionError((addr, v, cells[addr]["formula"]))


def axes(path):
    with Document(path) as d:
        t = read.find_table(read.project(d), "Workshop", "Parts")
        m = d.body(d.body(t["model_id"]).rid(46))
        return grid.axis(m, 4), grid.axis(m, 1)


def request(path, column=False):
    return dict(
        source_sha256=snapshot.fingerprint(path)["sha256"],
        sheet="Workshop",
        table="Parts",
        axis="column" if column else "row",
        label="Units" if column else "Ash",
        destination_label="Price" if column else "Pine",
        **{"from": "B" if column else 3, "to": "C" if column else 5},
    )


class Plain(TestCase):
    def test_mapping(self):
        self.assertEqual(motion.permutation(6, 2, 4), (0, 1, 4, 2, 3, 5))
        self.assertEqual(motion.permutation(6, 3, 1), (0, 2, 3, 1, 4, 5))

    def test_bound_permutations(self):
        for n in range(2, 19):
            for i in range(n):
                for j in range(n):
                    if i == j:
                        continue
                    x = motion.permutation(n, i, j)
                    y = motion.permutation(n, j, i)
                    self.assertEqual(list(range(n)), [y[z] for z in x])

    def test_duplicate(self):
        with self.assertRaises(FormatError):
            motion.permutation(4, 2, 2)

    def test_disjoint_range(self):
        t = fm.Context("x", "S", "T", 6, 4)
        tree = fm.parse("=SUM(B2:B3)", t, [t])
        with self.assertRaisesRegex(FormatError, "splits"):
            motion.update_reference(tree, t, 0, motion.permutation(6, 2, 4))

    def test_mixed_anchors(self):
        t = fm.Context("x", "S", "T", 6, 4)
        tree = fm.parse("=$B3+B$3+$B$3+B3", t, [t])
        u = motion.update_reference(tree, t, 0, motion.permutation(6, 2, 4))
        v = motion.update_reference(u, t, 1, motion.permutation(4, 1, 2))
        self.assertEqual(v.display(t), "$C5+C$5+$C$5+C5")

    def test_no_change_unrelated(self):
        t = fm.Context("x", "S", "T", 6, 4)
        u = fm.Context("y", "S", "U", 6, 4)
        tree = fm.parse("=U::B3+1", t, [t, u])
        self.assertEqual(motion.update_reference(tree, t, 0, motion.permutation(6, 2, 4)), tree)


@skipUnless(HAVE_SEEDS, "Local Blank controls required")
class Builds(TempLab):
    def setUp(self):
        super().setUp()
        create.create(plan("Moves"), self.src)
        self.step = self.base / "moved.numbers"

    def test_move_both_cli(self):
        p = self.base / "Move.json"
        for source, destination, column in ((self.src, self.step, False), (self.step, self.out, True)):
            before = snapshot.fingerprint(source)
            p.write_bytes(util.dump(request(source, column)))
            r = self.cli("move", source, p, destination)
            self.assertEqual(before, snapshot.fingerprint(source))
            self.assertTrue(r["native_recalculation_required"])
            self.assertTrue(r["formulas_affected"])
        state(workbook(self.out))
        x, y = axes(self.src)
        a, b = axes(self.out)
        self.assertEqual([x[i] for i in (0, 1, 3, 4, 2, 5)], a)
        self.assertEqual([y[i] for i in (0, 2, 1, 3)], b)

    def test_stale_input(self):
        with self.assertRaises(FormatError):
            motion.move(self.src, request(self.src) | {"source_sha256": "f" * 64}, self.out)
        self.assertFalse(self.out.exists())

    def test_wrong_header(self):
        for key in ("label", "destination_label"):
            with self.subTest(key=key), self.assertRaises(FormatError):
                motion.move(self.src, request(self.src) | {key: "wrong"}, self.out)
        self.assertFalse(self.out.exists())

    def test_header_footer_and_same(self):
        for k in (1, 6, 0, 3, True, 9):
            with self.subTest(to=k), self.assertRaises(FormatError):
                motion.move(self.src, request(self.src) | {"to": k}, self.out)
        self.assertFalse(self.out.exists())

    def test_split_range_atomic(self):
        p = plan("Moves")
        p["sheets"][0]["tables"][0]["rows"][-1][1] = dict(formula="=SUM(B2:B3)", expected=8)
        create.create(p, self.step)
        with self.assertRaisesRegex(FormatError, "splits"):
            motion.move(self.step, request(self.step), self.out)
        self.assertFalse(self.out.exists())

    def test_style_width_identity(self):
        p = plan("Moves")
        t = p["sheets"][0]["tables"][0]
        t["row_heights"] = [32, 33, 34, 35, 36, 37]
        del t["row_height"]
        t["styles"] = {"B3": {"color": "#BA3435", "bold": True}}
        t["column_widths"] = [140, 111, 99, 115]
        create.create(p, self.step)
        middle = self.base / "Intermediate.numbers"
        motion.move(self.step, request(self.step), middle)
        motion.move(middle, request(middle, True), self.out)
        t = read.find_table(workbook(self.out), "Workshop", "Parts")
        self.assertEqual(t["column_sizes"]["overrides"]["3"]["size"], 111)
        self.assertEqual(t["row_sizes"]["overrides"]["5"]["size"], 34)
        self.assertEqual(read.values_by_address(t)["C5"]["style"]["color"], "#BA3435")

    def test_reject_extension(self):
        p = plan("Moves")
        p["sheets"][0]["tables"][0]["quick_filter"] = {"column": "B", "hide": [3]}
        create.create(p, self.step)
        with self.assertRaises(FormatError):
            motion.move(self.step, request(self.step), self.out)
        self.assertFalse(self.out.exists())

    def test_no_overwrite(self):
        with self.assertRaises(FileExistsError):
            motion.move(self.src, request(self.src), self.src)


@skipUnless((ROOT / "research/controls/manifest.jsonl").exists(), "Native captures available in the lab only")
class Native(TestCase):
    def path(self, k):
        return next((ROOT / "research/controls").glob(str(k) + "-*.numbers"))

    def test_moved_native_replay(self):
        original = axes(self.path(130))
        for k, v in ((132, 5), (133, 11), (134, 13)):
            with self.subTest(k=k):
                b = workbook(self.path(k))
                state(b, v)
                self.assertEqual(b["pending_recalculation"], k == 132)
                x, y = axes(self.path(k))
                self.assertEqual(x[4], original[0][2])
                self.assertEqual(y[2], original[1][1])

    def test_preserved_programs(self):
        programs = []
        for k in (132, 133, 134):
            b = workbook(self.path(k))
            programs.append(
                [
                    c["formula"]["program_sha256"]
                    for sh in b["sheets"]
                    for t in sh["tables"]
                    for c in t["cells"]
                    if "formula" in c
                ]
            )
        self.assertEqual(len(programs[0]), 16)
        self.assertEqual(programs[0], programs[1])
        self.assertEqual(programs[1], programs[2])

    def test_transpose_and_column_insertion(self):
        for k, rel, fixed, unitrange, cost in (
            (120, "C2", "$C$2", "$B$2:$E$2", "C4"),
            (126, "C3", "$C$3", "$C$2:$C$5", "E3"),
            (129, "B3", "$B$3", "$B$2:$B$5", "D3"),
        ):
            with self.subTest(k=k):
                b = workbook(self.path(k))
                a = read.values_by_address(read.find_table(b, "Workshop", "Checks"))
                c = read.values_by_address(read.find_table(b, "Linked", "Second"))
                for target, addr, v, expression in [
                    (a, "B2", 5, "=Workshop::Parts::" + rel),
                    (a, "C2", 5, "=Workshop::Parts::" + fixed),
                    (c, "B2", 5, "=Workshop::Parts::" + rel),
                    (c, "C2", 10, "=Workshop::Parts::" + cost),
                    (c, "B3", 24, "=SUM(Workshop::Parts::" + unitrange + ")"),
                    (c, "C3", 91, "=Workshop::Checks::D2"),
                ]:
                    self.assertEqual(target[addr]["formula"]["expression"], expression)
                    self.assertTrue(read.match_value(target[addr], v))
                self.assertFalse(b["pending_recalculation"])

    def test_refuse_native_history(self):
        with self.assertRaises(FormatError):
            motion.move(self.path(133), request(self.path(133)), self.path(133))
