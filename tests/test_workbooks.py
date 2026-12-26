from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase, skipUnless

from numbers_lab import (
    calculation,
    check,
    create,
    edit,
    packing,
    read,
    snapshot,
    util,
    workflow,
)
from numbers_lab.archive import Document
from numbers_lab.wire import FormatError
from numbers_lab.wire import Message as M

ROOT = Path(__file__).resolve().parent.parent
examples = ROOT / "examples"


def plan(stem="Timber"):
    return util.load(examples / (stem + ".json"))


def workbook(p):
    with Document(p) as d:
        return read.project(d, hashes=True)


def value(r="B2", expect=2.4, **args):
    return dict(table="Inputs", sheet="Proof", cell=r, expect=expect, **args)


def change(src, *ops):
    return dict(source_sha256=snapshot.fingerprint(src)["sha256"], edits=list(ops))


class TempLab(TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.base = Path(tmp.name)
        self.src = self.base / "Before.numbers"
        self.out = self.base / "New.numbers"

    def cli(self, *args, expected=0):
        r = subprocess.run(
            [sys.executable, "-m", "numbers_lab", *map(str, args)], cwd=ROOT, capture_output=True, timeout=120
        )
        self.assertEqual(r.returncode, expected, (r.stdout + r.stderr)[:530])
        return json.loads(r.stderr if expected else r.stdout)


HAVE_SEEDS = (create.SEED_DIR / "manifest.json").is_file()


@skipUnless(HAVE_SEEDS, "Generate local Numbers controls first")
class New(TempLab):
    def test_examples(self):
        for path in sorted(examples.glob("*.json")):
            with self.subTest(plan=path.stem):
                ops = util.load(path)
                dest = self.base / (path.stem + ".numbers")
                result = create.create(ops, dest)
                self.assertFalse(result["native_verified"])
                self.assertEqual(result["sha256"], snapshot.fingerprint(dest)["sha256"])
                with Document(dest) as d:
                    info = check.structural(d)
                    b = read.project(d)
                    self.assertEqual(info["unresolved_references"], 0)
                    self.assertEqual(info["opaque_cells"], 0)
                    self.assertEqual(info["stored_formulas"], result["formulas"])
                    self.assertEqual(b["pending_recalculation"], bool(result["formulas"]))
                    self.assertEqual(
                        read.verify_plan(b, ops, strict=True)["verified_formulas"], result["formulas"]
                    )

    def test_repeated_table_names_and_long_chains(self):
        from examples.chain import sample

        data = sample()
        report = create.create(data, self.src)
        self.assertEqual(report["formulas"], 2057)
        b = workbook(self.src)
        self.assertEqual(read.verify_plan(b, data, strict=True)["verified_cells"], 4124)
        origin = check.checked_cell(b, "Review", "Checks", "B4")
        self.assertIn("Series::B2", origin["formula"]["expression"])

    def test_all_layout_slots(self):
        for n in range(1, 11):
            specs = [dict(name="T " + str(j), rows=[["Name", "Value"], ["Data", j]]) for j in range(n)]
            spec = dict(sheets=[dict(name="Index", tables=specs)])
            dest = self.base / (str(n) + ".numbers")
            create.create(spec, dest)
            b = workbook(dest)
            self.assertEqual(len(b["sheets"]), 1)
            self.assertEqual(len(b["sheets"][0]["tables"]), n)
            self.assertFalse(b["pending_recalculation"])

    def test_all_sheet_slots(self):
        p = dict(
            sheets=[
                dict(name="S " + str(i), tables=[dict(name="Report", rows=[["A", "B"], ["Case", i]])])
                for i in range(10)
            ]
        )
        s = p["sheets"][-1]["tables"][0]
        s["rows"][1][1] = dict(formula="=S 0::Report::B2+1", expected=1)
        create.create(p, self.out)
        b = workbook(self.out)
        self.assertEqual(len(b["sheets"]), 10)
        self.assertEqual(read.verify_plan(b, p, strict=True)["verified_cells"], 40)

    def test_fresh_identities(self):
        create.create(plan(), self.src)
        create.create(plan(), self.out)
        from numbers_lab.graph import identity

        with Document(self.src) as a, Document(self.out) as b:
            for k in ("documentUUID", "versionUUID"):
                self.assertNotEqual(identity(a)[k], identity(b)[k])
            self.assertTrue(check.compare(a, b)["formula_programs_identical"])

    def test_preserved_unknown_objects(self):
        n = create.create(plan("Timber"), self.src)
        self.assertGreater(n["byte_identical_records"], 500)

    def test_no_overwrite(self):
        self.out.write_bytes(b"test")
        with self.assertRaises(FileExistsError):
            create.create(plan(), self.out)
        self.assertEqual(self.out.read_bytes(), b"test")

    def test_invalid_table_settings(self):
        for pair in [
            dict(header_rows=4),
            dict(header_rows=True),
            dict(header_columns=2),
            dict(footer_rows=3),
            dict(header_rows=0, freeze_rows=True),
            dict(column_widths=[1, 40]),
            dict(row_heights=[24, 24]),
            dict(show_title="true"),
            dict(position=[1, -1]),
            dict(name=" leading"),
            dict(name="x::y"),
            dict(rows=[[1, 2], ["A"]]),
            dict(rows=[[]]),
            dict(rows=[["A"], ["A"]]),
            dict(unsupported="no"),
            dict(rows=[["A", "B"], [1, 2]]),
            dict(rows=[["A", "B"]] * 4097),
        ]:
            p = plan()
            p["sheets"][0]["tables"][0].update(pair)
            with self.subTest(t=tuple(pair)), self.assertRaises(ValueError):
                create.create(p, self.out)
            self.assertFalse(self.out.exists())

    def test_ambiguous_identifiers(self):
        for p in [
            dict(sheets=[]),
            dict(sheets=plan()["sheets"] * 2),
            dict(sheets=[dict(name="A", tables=plan()["sheets"][0]["tables"] * 2)]),
            dict(sheets=plan()["sheets"], external="yes"),
        ]:
            with self.assertRaises(ValueError):
                create.create(p, self.out)
            self.assertFalse(self.out.exists())

    def test_table_overlap(self):
        p = plan("RenderCosts")
        p["sheets"][1]["tables"][1]["position"] = [2, 2]
        with self.assertRaisesRegex(FormatError, "overlapping"):
            create.create(p, self.out)

    def test_bad_cell_types(self):
        for x in (
            "",
            {"date": "2024-02-31"},
            {"date": "2020-01-01", "duration": 1},
            {"formula": "=1"},
            {"formula": "=B4", "expected": None},
            {"formula": "=B2", "expected": 1},
            {"duration": True},
            {"number": "1e-10"},
            {"number": 2},
            {"rich_text": "text"},
            [1, 2],
            {"formula": "=B2:B3", "expected": 1},
        ):
            p = plan()
            p["sheets"][0]["tables"][0]["rows"][1][1] = x
            with self.subTest(x=x), self.assertRaises(ValueError):
                create.create(p, self.out)
            self.assertFalse(self.out.exists())

    def test_zero_blank_text_distinct(self):
        create.create(plan("Types"), self.src)
        b = workbook(self.src)
        t = read.values_by_address(read.find_table(b, "Types", "Values"))
        self.assertFalse(read.match_value(t["B10"], None))
        self.assertEqual(t["B8"]["value"], "=B2+100")
        self.assertNotIn("formula", t["B8"])
        self.assertEqual(check.checked_cell(b, "Types", "Values", "B9")["kind"], "blank")
        self.assertTrue(read.match_value(t["B10"], 0))
        self.assertFalse(read.match_value(t["B10"], False))
        self.assertFalse(read.match_value(t["B7"], 1))

    def test_bad_format_or_style(self):
        for pair in (
            dict(formats={"B2": "text"}),
            dict(formats={"B2": "date"}),
            dict(formats={"B2": "xx"}),
            dict(formats={"B2:B3": "number", "B3": "number"}),
            dict(styles={"B2": {"rainbow": True}}),
            dict(styles={"Z2": {"fill": "#222222"}}),
            dict(styles={"B2": {"fill": "#abc"}}),
            dict(styles={"B2": {"size": 0}}),
            dict(styles={"B2": {}}),
        ):
            p = plan()
            p["sheets"][0]["tables"][0].update(pair)
            with self.subTest(t=pair), self.assertRaises(ValueError):
                create.create(p, self.out)
            self.assertFalse(self.out.exists())

    def test_bad_control(self):
        for x in (
            "checkbox",
            "rating",
            dict(kind="slider", minimum=0, maximum=10, increment=3),
            dict(kind="popup", choices=["A", "A"]),
            dict(kind="stepper", increment=0),
            dict(kind="lever"),
        ):
            p = plan()
            p["sheets"][0]["tables"][0]["controls"] = {"B2": x}
            with self.subTest(x=x), self.assertRaises(ValueError):
                create.create(p, self.out)

    def test_merge_guards(self):
        for ranges in (["B2:C2"], ["A6:B6"], ["B6:C6", "B6:D6"], ["B6:B6"], ["B5:D5"], ["B6:F6"]):
            p = plan("Rules")
            p["sheets"][0]["tables"][0]["merges"] = ranges
            with self.subTest(merges=ranges), self.assertRaises(ValueError):
                create.create(p, self.out)
        p = plan("Rules")
        p["sheets"][0]["tables"][0]["rows"][4][1]["formula"] = "=C6+1"
        with self.assertRaisesRegex(FormatError, "covered"):
            create.create(p, self.out)

    def test_highlight_guards(self):
        for x in [
            [],
            [dict(when="gt", value=7)],
            [dict(when="lt", value="a", fill="#eeeeee", color="#010101")],
            [dict(when="text_is", value="East", fill="#eeeeee", color="#010101")],
        ]:
            p = plan("Rules")
            p["sheets"][0]["tables"][0]["highlights"] = {"D2:D4": x}
            with self.assertRaises(ValueError):
                create.create(p, self.out)

    def test_custom_guard(self):
        for x in (
            dict(name="Number"),
            dict(name="Due"),
            dict(kind="custom_text"),
            dict(suffix="units"),
            dict(currency="USD"),
        ):
            p = plan("Custom")
            p["sheets"][0]["tables"][0]["formats"]["B2"].update(x)
            with self.subTest(x=x), self.assertRaises(ValueError):
                create.create(p, self.out)

    def test_no_false_proof(self):
        p = plan()
        p["sheets"][0]["tables"][0]["rows"][-1][1]["expected"] = -1777
        create.create(p, self.src)
        with Document(self.src) as d:
            self.assertTrue(check.structural(d)["pending_recalculation"])
            with self.assertRaises(FormatError):
                workflow.verify(d, settled=True)
            with self.assertRaises(FormatError):
                read.verify_plan(read.project(d), plan())

    def test_setting_readback(self):
        p = plan("Rules")
        create.create(p, self.src)
        b = workbook(self.src)
        b["sheets"][0]["tables"][0]["cells"][7]["highlighting"]["cache_consistent"] = False
        with self.assertRaisesRegex(FormatError, "highlighting"):
            read.verify_plan(b, p)

    def test_cli_commands(self):
        self.assertTrue(self.cli("doctor")["ready_to_create"])
        self.assertTrue(self.cli("capabilities", "pivots")["guide_topics"])
        self.assertEqual(self.cli("functions", "SUM")["name"], "SUM")
        p = examples / "Timber.json"
        self.assertEqual(self.cli("lint", p, "--programs")["programs"][0]["expression"], "=SUM(B2:B3)")
        r = self.cli("create", p, self.src)
        self.assertTrue(r["native_recalculation_required"])
        self.assertEqual(self.cli("summary", self.src)["sha256"], r["sha256"])
        self.assertTrue(self.cli("check", self.src, "--spec", p, "--strict")["ok"])
        v = self.cli(
            "read", self.src, "--sheet", "Proof", "--table", "Inputs", "--range", "B2:B4", "--formulas-only"
        )
        self.assertEqual(len(v["sheets"][0]["tables"][0]["cells"]), 1)
        self.assertFalse(self.cli("check", self.src, "--settled", expected=2)["ok"])
        self.assertFalse(self.cli("create", p, self.src, expected=2)["ok"])

    def test_cli_stage_edit(self):
        create.create(plan(), self.src)
        before = snapshot.fingerprint(self.src)
        folder = self.base / "Copy"
        r = self.cli("stage", self.src, folder)
        self.assertEqual(r["sha256"], before["sha256"])
        self.assertEqual(self.cli("audit", self.src, folder)["changes"]["changed_records"], [])
        p = self.base / "patch.json"
        p.write_bytes(util.dump(change(self.src, value(set=5))))
        self.assertEqual(self.cli("edit", folder / "source.numbers", p, self.out)["edited_cells"], 1)
        self.assertTrue(self.cli("compare", self.src, self.out)["formula_programs_identical"])
        self.assertTrue(self.cli("snapshot", self.src, folder, "--verify")["verified"])
        self.assertEqual(before, snapshot.fingerprint(self.src))


@skipUnless(HAVE_SEEDS, "Generate local Numbers controls first")
class Edits(TempLab):
    def setUp(self):
        super().setUp()
        create.create(plan(), self.src)
        self.before = snapshot.fingerprint(self.src)

    def tearDown(self):
        self.assertEqual(self.before, snapshot.fingerprint(self.src))

    def test_source_precondition(self):
        data = change(self.src, value(set=9))
        data["source_sha256"] = "0" * 64
        with self.assertRaisesRegex(FormatError, "fingerprint"):
            edit.patch(self.src, data, self.out)
        self.assertFalse(self.out.exists())

    def test_cell_precondition(self):
        for op in (
            value(expect=2, set=5),
            value("A2", "Oak", set="Elm"),
            value("B4", 4, set=9),
            value("B99", None, set="X"),
            value("B2", True, set=7),
            value(set=2.4),
            value(),
        ):
            with self.subTest(op=op), self.assertRaises(FormatError):
                edit.patch(self.src, change(self.src, op), self.out)
            self.assertFalse(self.out.exists())

    def test_duplicate_cell(self):
        with self.assertRaisesRegex(FormatError, "duplicate"):
            edit.patch(self.src, change(self.src, value(set=1), value("b2", set=3)), self.out)
        self.assertFalse(self.out.exists())

    def test_precondition_atomicity(self):
        with self.assertRaises(FormatError):
            edit.patch(self.src, change(self.src, value(set=3), value("B3", 999, set=0)), self.out)
        self.assertFalse(self.out.exists())

    def test_clear(self):
        edit.patch(self.src, change(self.src, value(set=None)), self.out)
        b = workbook(self.out)
        self.assertEqual(check.checked_cell(b, "Proof", "Inputs", "B2")["kind"], "blank")
        self.assertTrue(b["pending_recalculation"])

    def test_style(self):
        op = value(
            style={"italic": True, "bold": True, "color": "#ffaaaa", "fill": "#012345"},
            format={"kind": "currency", "currency": "USD"},
        )
        edit.patch(self.src, change(self.src, op), self.out)
        cell = check.checked_cell(workbook(self.out), "Proof", "Inputs", "B2")
        self.assertEqual(cell["style"]["color"], "#FFAAAA")
        self.assertEqual(cell["data_format"]["currency"], "USD")

    def test_formula_replacement(self):
        old = dict(formula="=SUM(B2:B3)", expected=4)
        new = dict(formula="=B2+B3+1", expected=5)
        edit.patch(self.src, change(self.src, value("B4", old, set=new)), self.out)
        cell = check.checked_cell(workbook(self.out), "Proof", "Inputs", "B4")
        self.assertEqual(cell["formula"]["expression"], new["formula"])

    def test_add_formula(self):
        op = value(set=dict(formula="=B3*2", expected=3.2))
        edit.patch(self.src, change(self.src, op), self.out)
        self.assertEqual(
            check.checked_cell(workbook(self.out), "Proof", "Inputs", "B2")["formula"]["expression"], "=B3*2"
        )

    def test_remove_formula(self):
        old = dict(formula="=SUM(B2:B3)", expected=4)
        edit.patch(self.src, change(self.src, value("B4", old, set=2)), self.out)
        self.assertNotIn("formula", check.checked_cell(workbook(self.out), "Proof", "Inputs", "B4"))
        self.assertFalse(workbook(self.out)["pending_recalculation"])

    def test_pending_unknown(self):
        known = {8: {(3, 1), (4, 1)}}
        raw = M().put(2, calculation.owner_set(known))
        self.assertEqual(calculation.pending_points(raw, known), known)
        for m in (
            raw.put(1, 1),
            M().put(2, calculation.owner_set({8: {(3, 0)}})),
            M().put(2, calculation.owner_set({11: {(3, 1)}})),
        ):
            with self.assertRaises(FormatError):
                calculation.pending_points(m, known)

    def test_move_pending(self):
        old = dict(formula="=SUM(B2:B3)", expected=4)
        edit.patch(
            self.src,
            change(
                self.src, value("B4", old, set=2), value("B3", 1.6, set=dict(formula="=B2*2", expected=4.8))
            ),
            self.out,
        )
        with Document(self.out) as d:
            state = d.body(d.body(calculation.anchor(d)).rid(15))
            key = d.body(next(iter(calculation.roots(d).values()))).get(2)
            expected = {key: {(2, 1)}}
            self.assertEqual(calculation.pending_points(state, expected), expected)

    def test_cycle_rejection(self):
        with self.assertRaisesRegex(FormatError, "circular"):
            edit.patch(self.src, change(self.src, value(set=dict(formula="=B4+1", expected=5))), self.out)
        self.assertFalse(self.out.exists())

    def test_output_guards(self):
        for path in (self.src, self.base / "New.xlsx"):
            with self.assertRaises((FormatError, FileExistsError)):
                edit.patch(self.src, change(self.src, value(set=9)), path)

    def test_blank_currency(self):
        obj = plan("RenderCosts")
        source = self.base / "Costs.numbers"
        create.create(obj, source)
        change1 = dict(sheet="Logs", table="Runs", cell="B6", expect=None, set=0)
        edit.patch(source, change(source, change1), self.out)
        cell = check.checked_cell(workbook(self.out), "Logs", "Runs", "B6")
        self.assertEqual(cell["kind"], "currency")
        self.assertEqual(cell["value"], "0")

    def test_pending_preserved(self):
        edit.patch(self.src, change(self.src, value(set=3.4)), self.out)
        with Document(self.out) as d:
            b = read.project(d)
            self.assertTrue(b["pending_recalculation"])
            self.assertTrue(read.match_value(check.checked_cell(b, "Proof", "Inputs", "B4"), 4))

    @skipUnless(sys.platform == "darwin", "Exclusive folder publication uses macOS")
    def test_repackage(self):
        for name in ("package", "folder", "single"):
            out = self.base / (name + ".numbers")
            report = packing.package(self.src, out, name, compact=True)
            self.assertTrue(report["exact_logical_repack"])
            with Document(self.src) as x, Document(out) as y:
                self.assertEqual(check.compare(x, y)["changed_records"], [])
                self.assertTrue(check.repacked(x, y)["ok"])
            if name != "single":
                back = self.base / ("Back-" + name + ".numbers")
                packing.package(out, back, "single")
                with Document(self.src) as x, Document(back) as y:
                    self.assertEqual(check.compare(x, y)["changed_records"], [])

    def test_repack_size_guard(self):
        with self.assertRaises(FormatError):
            packing.package(self.src, self.out, "single", smaller=True)
        self.assertFalse(self.out.exists())


class SavedFormulaText(TestCase):
    def setUp(self):
        self.cell = dict(kind="rich_text", value="Oak", address="A1", formula={"canonical": True})
        table = dict(name="Inputs", rows=1, columns=1, cells=[self.cell])
        self.book = dict(sheets=[dict(name="Proof", tables=[table])], pending_recalculation=False)

    def test_rich_result_compares_text_but_not_edit_preconditions(self):
        self.assertTrue(read.match_result(self.cell, "Oak"))
        self.assertFalse(read.match_result(self.cell, "oak"))
        self.assertFalse(read.match_value(self.cell, "Oak"))
        self.assertFalse(read.match_result(self.cell, 0))
        self.assertFalse(read.match_result(dict(self.cell, formula={"canonical": False}), "Oak"))
        del self.cell["formula"]
        self.assertFalse(read.match_result(self.cell, "Oak"))

    def test_kind_is_still_exact(self):
        expected = dict(sheet="Proof", table="Inputs", cell="A1", value="Oak", kind="rich_text")
        check.assertions(self.book, {"cells": [expected]})
        with self.assertRaises(FormatError):
            check.assertions(self.book, {"cells": [dict(expected, kind="text")]})
        with self.assertRaises(FormatError):
            check.assertions(self.book, {"cells": [dict(expected, value="Pine")]})
