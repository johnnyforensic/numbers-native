"""Boundary, sparse and malformed tile directory checks."""

from pathlib import Path
from unittest import TestCase, skipUnless

from numbers_lab import check, create, edit, motion, read, tiles
from numbers_lab.archive import Document
from numbers_lab.graph import Transaction
from numbers_lab.wire import FormatError, Message as M, field, ref
from tests.test_workbooks import HAVE_SEEDS, TempLab, change, workbook

ROOT = Path(__file__).resolve().parents[1]


def sample(n=1025, touched=(2, 256, 257, 1024, 1025)):
    rows = [["Item", "Net"]] + [[None, None] for _ in range(n - 1)]
    for i in touched:
        if i <= n:
            rows[i - 1] = ["L" + str(i), i]
    return dict(sheets=[dict(name="Report", tables=[dict(name="Lines", rows=rows, row_height=22)])])


def op(row, old, new):
    return dict(sheet="Report", table="Lines", cell=f"B{row}", expect=old, set=new)


def directory(p, sheet=0):
    with Document(p) as d:
        tx = Transaction(d)
        mid = read.project(d)["sheets"][sheet]["tables"][0]["model_id"]
        return {
            n: (oid, [M(v).get(1) for v in d.body(oid).all(5)]) for n, oid in tiles.directory(tx, mid).items()
        }


class Policy(TestCase):
    def test_reject_long_extensions(self):
        for k in ("controls", "merges", "highlights", "quick_filter", "hidden_rows", "hidden_columns"):
            p = sample(257)
            p["sheets"][0]["tables"][0][k] = []
            with self.subTest(k=k), self.assertRaisesRegex(FormatError, "plain"):
                create.validate(p)

    def test_reject_oversize(self):
        with self.assertRaisesRegex(FormatError, "4096"):
            create.validate(sample(4097))
        p = sample(4096)
        p["sheets"][0]["tables"][0]["row_height"] = 25
        with self.assertRaisesRegex(FormatError, "too large"):
            create.validate(p)

    def test_aggregate_limit(self):
        p = sample(4096, ())
        t = p["sheets"][0]["tables"][0]
        t["rows"] = [[None] * 128] * 4096
        self.assertEqual(create.validate(p), 1)
        p["sheets"][0]["tables"].append(dict(name="Extra", rows=[["X", "Y"], ["A", 1]]))
        with self.assertRaisesRegex(FormatError, "524,288"):
            create.validate(p)


@skipUnless(HAVE_SEEDS, "Requires synthetic local controls")
class LongTables(TempLab):
    def test_sparse_boundaries(self):
        for n, want in (
            (256, {0: [0, 1, 255]}),
            (257, {0: [0, 1, 255], 1: [0]}),
            (513, {0: [0, 1, 255], 1: [0]}),
            (1025, {0: [0, 1, 255], 1: [0], 3: [255], 4: [0]}),
        ):
            with self.subTest(n=n):
                p = sample(n)
                dest = self.base / f"Test{n}.numbers"
                create.create(p, dest)
                self.assertEqual({k: v for k, (_, v) in directory(dest).items()}, want)
                self.assertEqual(read.verify_plan(workbook(dest), p, strict=True)["verified_cells"], n * 2)

    def test_maximum_height(self):
        p = sample(4096, (2, 257, 4096))
        create.create(p, self.src)
        self.assertEqual(list(directory(self.src)), [0, 1, 15])
        edit.patch(self.src, change(self.src, op(4096, 4096, 12)), self.out)
        p["sheets"][0]["tables"][0]["rows"][4095][1] = 12
        read.verify_plan(workbook(self.out), p, strict=True)

    def test_add_sparse_tile(self):
        p = sample()
        create.create(p, self.src)
        before = directory(self.src)
        edits = [op(513, None, 0), op(768, None, 7), op(257, 257, 29)]
        edit.patch(self.src, change(self.src, *edits), self.out)
        after = directory(self.out)
        self.assertEqual(list(after), [0, 1, 2, 3, 4])
        self.assertEqual(after[2][1], [0, 255])
        with Document(self.src) as a, Document(self.out) as b:
            stats = check.compare(a, b)
            self.assertEqual(stats["new_records"], [after[2][0]])
            self.assertEqual(stats["new_members"], [f"Index/Tables/Tile-{after[2][0]}.iwa"])
            self.assertTrue(stats["formula_programs_identical"])
            for idx in (0, 3, 4):
                self.assertEqual(before[idx], after[idx])
                self.assertNotIn(before[idx][0], stats["changed_records"])
        for row, n in ((513, 0), (768, 7), (257, 29)):
            p["sheets"][0]["tables"][0]["rows"][row - 1][1] = n
        read.verify_plan(workbook(self.out), p, strict=True)

    def test_sparse_first_only(self):
        p = sample(1025, ())
        create.create(p, self.src)
        self.assertEqual(list(directory(self.src)), [0])
        edit.patch(self.src, change(self.src, op(1025, None, 5)), self.out)
        self.assertEqual(list(directory(self.out)), [0, 4])
        p["sheets"][0]["tables"][0]["rows"][1024][1] = 5
        read.verify_plan(workbook(self.out), p, strict=True)

    def test_clear_only_cell(self):
        p = sample(513, ())
        p["sheets"][0]["tables"][0]["rows"][512][1] = 9
        create.create(p, self.src)
        edit.patch(self.src, change(self.src, op(513, 9, None)), self.out)
        # Clearing a numeric cell retains the native numeric format in a stored blank.
        self.assertEqual(directory(self.out)[2][1], [0])
        c = check.checked_cell(workbook(self.out), "Report", "Lines", "B513")
        self.assertEqual(c["kind"], "blank")
        self.assertNotIn("formula", c)
        read.verify_plan(workbook(self.out), sample(513, ()), strict=True)

    def test_invalid_edits(self):
        create.create(sample(), self.src)
        for x in (op(1026, None, 2), op(512, 1, 3), op(257, 257, {"formula": "=B256+3", "expected": 259})):
            with self.subTest(op=x), self.assertRaises(FormatError):
                edit.patch(self.src, change(self.src, x), self.out)
            self.assertFalse(self.out.exists())

    def test_no_long_move(self):
        create.create(sample(), self.src)
        request = dict(
            sheet="Report",
            table="Lines",
            axis="row",
            label="L256",
            destination_label="L257",
            source_sha256=change(self.src)["source_sha256"],
            **{"from": 256, "to": 257},
        )
        with self.assertRaises(FormatError):
            motion.move(self.src, request, self.out)
        self.assertFalse(self.out.exists())

    def test_malformed_index(self):
        create.create(sample(), self.src)
        with Document(self.src) as d:
            tx = Transaction(d)
            mid = read.project(d)["sheets"][0]["tables"][0]["model_id"]
            m = tx.body(mid)
            store = m.sub(4, 3)
            entries = store.all(1)
            duplicate = ref(1) + field(2, ref(M(entries[0]).rid(2)))
            for changed in (
                store.put(2, 512),
                store.replace(1, entries[::-1]),
                store.replace(1, [entries[0], duplicate] + entries[2:]),
                store.replace(1, entries[1:]),
                store.put(3, 0),
            ):
                tx.update(mid, m.within((4, 3), lambda _: changed))
                with self.assertRaises(FormatError):
                    tiles.directory(tx, mid)

    def test_no_invalid_offsets(self):
        create.create(sample(257), self.src)
        with Document(self.src) as d:
            tx = Transaction(d)
            mid = read.project(d)["sheets"][0]["tables"][0]["model_id"]
            a, b = M(ref(0)), M(ref(1))
            for invalid in ({1: [b]}, {0: [a, a]}, {0: [b, a]}, {2: [a]}, {0: [M(ref(256))]}):
                with self.assertRaisesRegex(FormatError, "invalid row"):
                    tiles.publish(tx, mid, invalid)


@skipUnless((ROOT / "research/controls/manifest.jsonl").is_file(), "Local app captures required")
class NativeLong(TestCase):
    def test_native_boundaries(self):
        from research.probe import file

        self.assertEqual(list(directory(file("147"))), [0, 3, 4])
        self.assertEqual(list(directory(file("150"), sheet=1)), list(range(16)))
        with Document(file("153")) as d:
            b = read.project(d)
            for addr, expected in (("B4095", 23), ("C4095", 46), ("D4095", 51), ("D4096", 28762)):
                self.assertTrue(read.match_value(check.checked_cell(b, "Ledger", "Events", addr), expected))
            self.assertTrue(read.match_value(check.checked_cell(b, "Sparse", "Marks", "B513"), 27))
