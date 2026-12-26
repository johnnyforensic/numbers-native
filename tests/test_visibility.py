"""Visibility, manual hiding and editable native Quick Filter controls."""

from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase, skipUnless

from numbers_lab import calculation as ca
from numbers_lab import check, create, edit, read, snapshot, util
from numbers_lab import formulas as fm
from numbers_lab import visibility as vis
from numbers_lab.archive import Document
from numbers_lab.wire import FormatError

ROOT = Path(__file__).resolve().parents[1]
LOCAL = (ROOT / "research/controls/manifest.jsonl").is_file()
SEEDS = (create.SEED_DIR / "manifest.json").is_file()


def plan():
    return util.load(ROOT / "examples/Visibility.json")


class Validation(TestCase):
    def setUp(self):
        self.t = fm.Context("", "S", "T", 6, 4, 1, 1, 1)
        self.spec = plan()["sheets"][0]["tables"][0]

    def test_integer_filter(self):
        self.assertEqual(vis.quick(self.t, self.spec), (1, [6, 7], [2, 3]))

    def test_letters(self):
        self.assertEqual((vis.column("C"), vis.column("DA")), (2, 104))
        for s in ("4", "a", "B3", "$$", "ABCD", "", None):
            with self.subTest(s=s), self.assertRaises(FormatError):
                vis.column(s)

    def test_hidden_indices(self):
        self.assertEqual(
            vis.manual(self.t, {"hidden_rows": [4, 3], "hidden_columns": ["D", "C"]}), ([2, 3], [2, 3])
        )
        for opt in [
            dict(hidden_rows=[1]),
            dict(hidden_rows=[6]),
            dict(hidden_columns=["A"]),
            dict(hidden_columns=["E"]),
            dict(hidden_rows=[2, 2]),
            dict(hidden_rows=[2, 3, 4, 5]),
            dict(hidden_columns=["B", "C", "D"]),
        ]:
            with self.subTest(opt=opt), self.assertRaises(FormatError):
                vis.manual(self.t, opt)

    def test_prohibited_hide_sets(self):
        for x in [[], [2, 4, 6, 7], [7, 7], [12], [None], ["Blue"], [True], [2.5]]:
            self.spec["quick_filter"]["hide"] = x
            with self.subTest(values=x), self.assertRaises(FormatError):
                vis.quick(self.t, self.spec)

    def test_scope(self):
        for x in ("AB", "F", "A1"):
            self.spec["quick_filter"]["column"] = x
            with self.assertRaises(FormatError):
                vis.quick(self.t, self.spec)


@skipUnless(SEEDS, "Requires table controls")
class New(TestCase):
    def test_build_and_read_rules(self):
        with TemporaryDirectory() as tmp:
            p = Path(tmp) / "Work.numbers"
            spec = plan()
            r = create.create(spec, p)
            self.assertEqual(r["formulas"], 8)
            with Document(p) as d:
                b = read.project(d)
                self.assertEqual(b["sheets"][0]["tables"][0]["filtered_rows_indices"], [3, 4])
                self.assertEqual(b["sheets"][1]["tables"][0]["filtered_rows_indices"], [3, 5])
                self.assertEqual(b["sheets"][2]["tables"][0]["hidden_columns_indices"], ["C"])
                self.assertEqual(read.verify_plan(b, spec, strict=True)["verified_settings"], 52)
                self.assertEqual(check.structural(d)["notes"], [])

    def test_no_ambiguous_composition(self):
        with TemporaryDirectory() as tmp:
            for change in [dict(hidden_rows=[4]), dict(hidden_columns=["D"]), dict(merges=["C2:D2"])]:
                spec = plan()
                spec["sheets"][0]["tables"][0].update(change)
                p = Path(tmp) / "Work.numbers"
                with self.subTest(change=change), self.assertRaises(FormatError):
                    create.create(spec, p)
                self.assertFalse(p.exists())

    def test_filtered_table_edit_refused(self):
        with TemporaryDirectory() as tmp:
            p = Path(tmp) / "Input.numbers"
            out = Path(tmp) / "Forbidden.numbers"
            spec = plan()
            create.create(spec, p)
            for sh, t, v in [("Numbers", "Jobs", 2), ("Names", "Season", 2), ("Manual", "Records", 3)]:
                op = dict(
                    source_sha256=snapshot.fingerprint(p)["sha256"],
                    edits=[dict(sheet=sh, table=t, cell="B2", expect=v, set=7)],
                )
                with self.subTest(sheet=sh), self.assertRaisesRegex(FormatError, "filtered|hidden|filter"):
                    edit.patch(p, op, out)
                self.assertFalse(out.exists())


@skipUnless(LOCAL, "Requires the private native controls")
class Evidence(TestCase):
    def test_native_predicates(self):
        from research.probe import file

        for k, j, hidden in [
            ("112", 1, [5, 7, 9]),
            ("114", 2, [2, 3, 6]),
            ("115", 0, ["Elm", "Oak", "Pine"]),
        ]:
            with Document(file(k)) as d:
                t = read.project(d)["sheets"][0]["tables"][0]
                m = d.body(t["model_id"])
                self.assertEqual(t["filtered_rows"], 3)
                self.assertEqual(t["filter"]["rules"][0]["hide"], hidden)
                old, modern = vis.rule_programs(t["uid"], d.body(ca.roots(d)[t["uid"]]).get(1), j, hidden)
                self.assertEqual(old.raw, d.body(m.rid(38)).raw)
                self.assertEqual(modern.raw, d.body(m.sub(70, 2, 3).rid(8)).raw)

    def test_native_manual(self):
        from research.probe import file

        with Document(file("116")) as d:
            t = read.project(d)["sheets"][0]["tables"][0]
            self.assertEqual(t["hidden_rows_indices"], [3])
            self.assertEqual(t["hidden_columns_indices"], ["C"])
            self.assertNotIn("filter", t)

    def test_native_edited(self):
        from research.visibility_cases import verify

        for k, x, stale in [("117", 2, True), ("118", 7, False), ("119", 7, False)]:
            r = verify(k, x, stale)
            self.assertEqual(r["verified"]["verified_formulas"], 8)
            self.assertEqual(r["visibility"][0]["filtered_rows_indices"], [3, 4] if stale else [2, 3, 4])
            self.assertEqual(r["visibility"][1]["filtered_rows_indices"], [3, 5])
            self.assertEqual(r["visibility"][2]["hidden_rows_indices"], [3])

    def test_filter_all(self):
        from research.probe import file

        with Document(file("113")) as d:
            table = read.project(d)["sheets"][0]["tables"][0]
            self.assertEqual(table["filtered_rows_indices"], [2, 3, 4, 5])
            self.assertTrue(read.match_value(read.values_by_address(table)["D6"], 99))
