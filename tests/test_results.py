"""Typed formula predictions, conditional results and the saved-copy requirement."""

from copy import deepcopy
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase, skipUnless
from unittest.mock import patch

from numbers_lab import cells, check, create, edit, highlights, proof, read, snapshot, util, workflow
from numbers_lab.archive import Document
from numbers_lab.wire import FormatError
from tests.test_workbooks import HAVE_SEEDS, TempLab, examples, plan, workbook


def optional_value():
    return {"formula": '=IF(B2<3,"",B2)', "expected": ""}


def forecast(label, value):
    return {"kind": label, "value": value, "formula": {"canonical": True}, "cached": True}


class ResultTypes(TestCase):
    def test_tall_native_pdf_retains_the_dimension_guard(self):
        page = {"page": 1, "text": "D366 37", "size": [612, 8248]}
        rule = {"contains": ["D366 37"], "min_size": [600, 8248], "max_size": [700, 10000]}
        self.assertEqual(proof.grade([page], {"pages": [rule]}), 3)
        for limit in (8192, 10001):
            with self.subTest(limit=limit), self.assertRaises(FormatError):
                proof.grade([page], {"pages": [dict(rule, max_size=[700, limit])]})

    def test_empty_string_is_an_explicit_formula_prediction(self):
        self.assertEqual(cells.prediction(optional_value()), "")
        self.assertEqual(edit.split(optional_value()), ('=IF(B2<3,"",B2)', ""))
        self.assertEqual(cells.literal("", formula_result=True), (3, ""))
        with self.assertRaises(FormatError):
            cells.literal("")
        with self.assertRaises(FormatError):
            edit.split("")

    def test_unknown_and_untyped_results_fail_closed(self):
        for item in [
            {"formula": "=1"},
            {"formula": "=1", "expected": None},
            {"formula": "=1", "expected": {"error": "unknown"}},
            {"formula": "=1", "expected": {"blank": True}},
            {"formula": "=1", "expected": []},
            {"formula": "=1", "expected": "", "otherwise": 0},
        ]:
            with self.subTest(item=item), self.assertRaises(FormatError):
                edit.split(item)

    def test_blank_zero_empty_boolean_and_error_are_distinct(self):
        cases = [
            ({"kind": "blank"}, None),
            (forecast("number", "0"), 0),
            (forecast("text", ""), ""),
            (forecast("boolean", False), False),
        ]
        for i, (cell, _) in enumerate(cases):
            for j, (_, expected) in enumerate(cases):
                self.assertEqual(read.match_result(cell, expected), i == j)
                self.assertFalse(read.match_result({"kind": "error", "formula": {}}, expected))
        self.assertEqual(len({workflow.stored_value(x) for x, _ in cases}), 4)

    def test_quoted_empty_is_not_a_missing_branch(self):
        item = forecast("text", "")
        self.assertFalse(read.match_result(item, " "))
        self.assertFalse(read.match_result(item, "Not recorded"))
        self.assertFalse(read.match_result(item, None))
        self.assertFalse(read.match_result({"kind": "text", "value": ""}, ""))

    def test_highlight_priority_uses_typed_result(self):
        base = dict(fill="#016952", color="#FFFFFF")
        rules = highlights.validate([dict(base, when="ge", value=8), dict(base, when="gt", value=0)])
        self.assertEqual(highlights.winner(rules, forecast("number", "10")), 0)
        self.assertEqual(highlights.winner(rules, forecast("currency", "4")), 1)
        self.assertEqual(highlights.winner(rules, forecast("number", "0")), highlights.NOMATCH)
        self.assertEqual(highlights.winner(rules, forecast("text", "")), highlights.NOMATCH)
        with self.assertRaises(FormatError):
            highlights.winner(rules, forecast("text", "4"))

    def test_saved_rich_text_needs_a_recognized_formula(self):
        rules = highlights.validate([dict(when="text_is", value="Ready", fill="#016952", color="#FFFFFF")])
        self.assertEqual(highlights.winner(rules, forecast("rich_text", "ready")), 0)
        self.assertEqual(highlights.winner(rules, forecast("rich_text", "")), highlights.NOMATCH)
        for item in [{"kind": "rich_text", "value": "Ready"}, forecast("rich_text", "Ready")]:
            item["formula"] = {"canonical": False}
            with self.assertRaises(FormatError):
                highlights.winner(rules, item)

    def test_rule_assertions_require_a_consistent_typed_match(self):
        style = {"cache_consistent": True, "applied_rule": 1}
        item = dict(forecast("number", "21"), address="B2", highlighting=style)
        t = dict(name="Readings", rows=2, columns=2, cells=[item])
        b = dict(pending_recalculation=False, sheets=[dict(name="Signals", tables=[t])])
        expected = dict(sheet="Signals", table="Readings", cell="B2", applied_rule=1)
        self.assertTrue(check.assertions(b, {"cells": [expected]})["ok"])
        for bad in [True, 1.0, 0, None, "1", 11]:
            with self.subTest(value=bad), self.assertRaises(FormatError):
                check.assertions(b, {"cells": [dict(expected, applied_rule=bad)]})
        for stale in [False, None]:
            style["cache_consistent"] = stale
            with self.assertRaises(FormatError):
                check.assertions(b, {"cells": [expected]})

    def test_missing_predictions_cannot_hide_in_a_verified_plan(self):
        with self.assertRaises(FormatError):
            cells.prediction({"formula": '=IF(FALSE,1,"")', "expected": None})
        self.assertEqual(cells.prediction({"formula": "=1-1", "expected": 0}), 0)
        self.assertIs(cells.prediction({"formula": "=FALSE", "expected": False}), False)


class SavedCopyProof(TestCase):
    def test_matching_files_and_mid_check_changes(self):
        page = dict(page=1, size=[612, 792], text="Readings", bounds=[], links=[], destinations=[])
        state = dict(unpopulated_pivots=0, proof_requires_native_save=False, sheets=1)
        with TemporaryDirectory() as tmp:
            workbook = Path(tmp) / "Work.numbers"
            pdf = Path(tmp) / "Work.pdf"
            spec = dict(layout="one_page_per_sheet", pages=[dict(contains=["Readings"])])
            for change in [None, workbook, pdf]:
                workbook.write_bytes(b"workbook")
                pdf.write_bytes(b"export")

                def inspect(*args, **kwargs):
                    export = snapshot.fingerprint(pdf)
                    if change:
                        change.write_bytes(b"different")
                    return [page], export

                with (
                    patch.object(proof, "Document"),
                    patch.object(proof.check, "structural", return_value=state),
                    patch.object(proof, "inspect_pdf", side_effect=inspect),
                ):
                    if change is None:
                        result = proof.proof(workbook, pdf, spec)
                        self.assertEqual(result["workbook_sha256"], snapshot.digest_file(workbook))
                        self.assertEqual(result["pdf_sha256"], snapshot.digest_file(pdf))
                        self.assertEqual(result["pdf_checks"], 1)
                    else:
                        with self.subTest(change=change.name), self.assertRaisesRegex(FormatError, "changed during"):
                            proof.proof(workbook, pdf, spec)


@skipUnless(HAVE_SEEDS, "Requires registered table controls")
class FormulaResults(TempLab):
    def make(self, name="Signals"):
        p = plan(name)
        create.create(p, self.src)
        return p, workbook(self.src)

    def patch_input(self, **change):
        edit.patch(self.src, {"source_sha256": snapshot.digest_file(self.src), "edits": [change]}, self.out)

    def test_mixed_results_and_owners(self):
        p, b = self.make()
        r = read.verify_plan(b, p, strict=True)
        self.assertEqual((r["verified_cells"], r["verified_formulas"]), (25, 12))
        t = read.find_table(b, "Signals", "Readings")
        self.assertEqual(t["highlight_specs"], 3)
        watched = [c for c in t["cells"] if "highlighting" in c]
        self.assertEqual(len(watched), 12)
        self.assertTrue(all(c["formula"]["canonical"] and c["highlighting"]["cache_consistent"] for c in watched))
        with Document(self.src) as d:
            self.assertFalse(check.structural(d)["notes"])
            self.assertEqual(len(d.of_kind(6010)), 3)
            owner, = [r for r in d.of_kind(4008) if r.body.get(3) == 3]
            self.assertEqual(len(owner.body.sub(4).all(1)), 12)
        for c in watched:
            self.assertTrue(c["cached"])

    def test_expected_styles_before_and_after(self):
        for name in ("Signals", "SignalsAfter"):
            p = plan(name)
            path = self.base / (name + ".numbers")
            create.create(p, path)
            b = workbook(path)
            spec = util.load(examples / "expect" / (name + ".json"))
            with self.assertRaisesRegex(FormatError, "pending recalculation"):
                check.assertions(b, spec)
            spec["pending_recalculation"] = True
            result = check.assertions(b, spec)
            self.assertTrue(result["ok"])
            self.assertFalse(result["native_recalculation_proven"])

    def test_edited_input_keeps_rules_programs_and_pending_state(self):
        self.make()
        self.patch_input(sheet="Signals", table="Readings", cell="B2", expect=3, set=8)
        with Document(self.src) as before, Document(self.out) as after:
            self.assertTrue(check.compare(before, after)["formula_programs_identical"])
            for code in (6010, 4008, 4009):
                self.assertEqual([r.encode() for r in before.of_kind(code)], [r.encode() for r in after.of_kind(code)])
            self.assertTrue(check.structural(after)["pending_recalculation"])
            with self.assertRaises(FormatError):
                workflow.verify(after, settled=True)

    def test_rewriting_a_rule_cell_is_still_refused(self):
        p, _ = self.make()
        f = p["sheets"][0]["tables"][0]["rows"][1][2]
        for change in [
            dict(cell="C2", expect=f, set=0),
            dict(cell="C2", expect=f, style={"bold": True}),
            dict(cell="B2", expect=3, set=8, style={"bold": True}),
            dict(cell="B2", expect=3, set=optional_value()),
        ]:
            with self.subTest(change=change), self.assertRaises(FormatError):
                self.patch_input(sheet="Signals", table="Readings", **change)
            self.assertFalse(self.out.exists())

    def test_stale_or_malformed_rules_fail_verification(self):
        p, b = self.make()
        item = check.checked_cell(b, "Signals", "Readings", "E2")
        item["highlighting"]["cache_consistent"] = False
        with self.assertRaisesRegex(FormatError, "highlighting"):
            read.verify_plan(b, p)
        item["highlighting"] = {"cache_consistent": True, "rules": {"unmodeled": True}}
        with self.assertRaisesRegex(FormatError, "highlighting"):
            read.verify_plan(b, p)

    def test_old_cell_guard_includes_empty_formula_and_program(self):
        p = plan("Timber")
        p["sheets"][0]["tables"][0]["rows"][-1][-1] = optional_value()
        create.create(p, self.src)
        target = dict(sheet="Proof", table="Inputs", cell="B4")
        for wrong in (None, "", 0, dict(optional_value(), formula='=""')):
            with self.subTest(wrong=wrong), self.assertRaises(FormatError):
                self.patch_input(**target, expect=wrong, set="Changed")
        self.patch_input(**target, expect=optional_value(), set="Changed")
        result = check.checked_cell(workbook(self.out), "Proof", "Inputs", "B4")
        self.assertNotIn("formula", result)
        self.assertEqual(result["value"], "Changed")

    def test_new_empty_formula_on_blank_input(self):
        p = plan("Timber")
        p["sheets"][0]["tables"][0]["rows"][-1][-1] = None
        create.create(p, self.src)
        self.patch_input(sheet="Proof", table="Inputs", cell="B4", expect=None, set=optional_value())
        cell = check.checked_cell(workbook(self.out), "Proof", "Inputs", "B4")
        self.assertTrue(read.match_value(cell, ""))
        self.assertTrue(cell["formula"]["canonical"])

    def test_empty_mixed_with_unknown_predictions_rejected(self):
        for bad in (None, {"error": "DIV/0"}, {"number": ""}, {"date": ""}):
            p = plan("Signals")
            p["sheets"][0]["tables"][0]["rows"][1][-1]["expected"] = bad
            with self.subTest(value=bad), self.assertRaises(FormatError):
                create.create(p, self.src)
            self.assertFalse(self.src.exists())

    def test_unsupported_rule_combinations(self):
        p = plan("Signals")
        for key in ("B4", "A2", "C1", "D2"):
            trial = deepcopy(p)
            t = trial["sheets"][0]["tables"][0]
            t["highlights"] = {key: t["highlights"]["C2:C5"]}
            with self.subTest(target=key), self.assertRaises(FormatError):
                create.create(trial, self.src)
            self.assertFalse(self.src.exists())

    def test_preview_name_alone_cannot_make_a_fresh_plan_ready(self):
        self.make()
        for index, data in enumerate([b"", b"not a preview", b"\xff\xd8\xff\xd9"]):
            candidate = self.base / f"Test-{index}.numbers"
            with Document(self.src) as doc:
                doc.save(candidate, overrides={"preview.jpg": data})
            with Document(candidate) as doc:
                state = check.structural(doc)
                self.assertEqual(state["native_preview_present"], index == 2)
                self.assertTrue(state["pending_recalculation"])
                self.assertTrue(state["proof_requires_native_save"])
            with self.assertRaisesRegex(FormatError, "save, reopen"):
                proof.proof(candidate, self.base / "unused.pdf", {})

    def test_proof_refuses_untouched_plan_even_without_formulas(self):
        for computed in (False, True):
            p = plan("Timber")
            if not computed:
                p["sheets"][0]["tables"][0]["rows"][-1][-1] = 4
            src = self.base / f"Timber-{computed}.numbers"
            create.create(p, src)
            original = snapshot.digest_file(src)
            stage = self.base / f"Check-{computed}"
            report = workflow.stage(src, stage)
            self.assertFalse(report["structural"]["native_preview_present"])
            self.assertTrue(report["structural"]["proof_requires_native_save"])
            self.assertIn("Work.numbers", report["proof_steps"][0])
            with patch.object(proof, "inspect_pdf") as render:
                for candidate in (src, stage / "Work.numbers"):
                    with self.assertRaisesRegex(FormatError, "stage SOURCE"):
                        proof.proof(candidate, self.base / "unused.pdf", {})
                render.assert_not_called()
            self.assertTrue(workflow.evidence(src, stage)["baseline"]["sha256_matches"])
            self.assertEqual(snapshot.digest_file(src), original)
