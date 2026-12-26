"""Research regression cases on archived synthetic controls. No private workbook needed."""

from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase, skipUnless

from numbers_lab import check, edit, read, snapshot, util
from numbers_lab.archive import Document
from numbers_lab.wire import FormatError

ROOT = Path(__file__).resolve().parents[1]
CONTROL = ROOT / "research" / "controls"
HAVE_CONTROLS = (CONTROL / "manifest.jsonl").is_file()


@skipUnless(HAVE_CONTROLS, "Requires the local research controls")
class Native(TestCase):
    @classmethod
    def setUpClass(cls):
        from research import verify

        cls.verify = verify

    def path(self, k):
        (p,) = CONTROL.glob("%03d-*.numbers" % k)
        return p

    def get(self, k):
        with Document(self.path(k)) as d:
            return read.project(d)

    def plan(self, k, name):
        return read.verify_plan(self.get(k), util.load(ROOT / "examples" / (name + ".json")))

    def table(self, k, name):
        return next(t for sh in self.get(k)["sheets"] for t in sh["tables"] if t["name"] == name)

    def values(self, k, name, items):
        idx = read.values_by_address(self.table(k, name))
        for addr, v in items.items():
            self.assertTrue(read.match_value(idx[addr], v), (k, addr, idx[addr], v))
        return idx

    def compare(self, k, j):
        with Document(self.path(k)) as d, Document(self.path(j)) as e:
            return check.compare(d, e)

    def refuse(self, k, name, addr, expect, new):
        p = self.path(k)
        s = next(sh for sh in self.get(k)["sheets"] if any(t["name"] == name for t in sh["tables"]))
        plan = dict(
            source_sha256=snapshot.fingerprint(p)["sha256"],
            edits=[dict(sheet=s["name"], table=name, cell=addr, expect=expect, set=new)],
        )
        with TemporaryDirectory() as tmp:
            dest = Path(tmp) / "New.numbers"
            with self.assertRaises(FormatError):
                edit.patch(p, plan, dest)
            self.assertFalse(dest.exists())

    def test_all_manifests(self):
        self.assertGreaterEqual(self.verify.integrity()["snapshots"], 59)

    def test_first_native_formulas(self):
        for k, expected in [
            (4, [4, 6.4, 25.6, 1, 2.4]),
            (5, [6, 10.4, 62.4, 1, 4.4]),
            (6, [6, 10.4, 62.4, 1, 4.4]),
        ]:
            table = read.find_table(self.get(k), "Sheet 2", "Table 1")
            items = read.values_by_address(table)
            for addr, v in zip(["B2", "C2", "D2", "E2", "B3"], expected):
                self.assertTrue(read.match_value(items[addr], v))
                self.assertTrue(items[addr]["formula"]["canonical"])
        for k in (5, 6):
            self.assertTrue(self.compare(4, k)["formula_programs_identical"])

    def test_opposing_native_chains(self):
        from research import chain

        r = chain.replay()
        self.assertEqual([s["changes"] for s in r["states"]], [None, 2057, 2054, 2054])

    def test_timber_native_edit(self):
        self.values(10, "Inputs", {"B2": 3.4, "B4": 5})
        self.assertTrue(self.compare(7, 10)["formula_programs_identical"])

    def test_ledger_original(self):
        self.assertEqual(self.verify.prove_costs.check()["result"], "passed")

    def test_ledger_published(self):
        r = self.verify.costs()
        self.assertEqual([s["pivot_render_a"] for s in r["states"]], [4, 4, 6, 7])
        self.assertEqual([s["confirmed"] for s in r["states"]], [7.5, 9.5, 9.5, 10.5])
        self.assertTrue(all(x["assertions"] == [54, 54] for x in r["changes"]))

    def test_explicit_refresh(self):
        for k in (13, 49):
            b = self.get(k)
            ok = check.assertions(b, util.load(self.verify.EXPECT / "PendingPivot.json"))
            self.assertEqual(ok["assertions"], 54)
            with self.assertRaisesRegex(FormatError, "pivot mismatch"):
                check.assertions(b, util.load(self.verify.EXPECT / "Refreshed.json"))

    def test_native_pivot_note(self):
        for k in (48, 49, 50, 51):
            (obj,) = self.get(k)["sheets"][1]["objects"]
            self.assertEqual(obj["kind"], "shape_or_text")
            self.assertTrue(obj["text"].endswith("Organize › Pivot Options › Refresh."))
            self.assertFalse(obj["locked"])

    def test_native_grid(self):
        x = self.verify.prove_formulas.check()
        self.assertEqual(
            (x["count"], x["sentinel_mismatches"], x["expected_to_change_after_single_edit"]), (62, 95, 54)
        )

    def test_complete_function_index(self):
        x = self.verify.catalog.verify()
        self.assertEqual((x["cases"], x["changed"], x["registered_names"]), (429, 330, 331))

    def test_index_whole_column(self):
        result = self.values(60, "Audit", {"C7": "Quantity"})
        self.assertFalse(result["C7"]["formula"]["canonical"])
        self.values(62, "Audit", {"C7": 2})
        self.values(63, "Audit", {"C7": 3})

    def test_native_axis_tokens(self):
        idx = read.values_by_address(self.table(58, "Measure"))
        for coord in ("D2", "D3", "D4", "D5", "E2", "F2", "F3", "F4"):
            self.assertTrue(idx[coord]["formula"]["canonical"], coord)
        self.assertEqual(idx["D2"]["formula"], idx["D3"]["formula"])
        self.assertEqual(idx["D2"]["value"], "14")
        self.assertEqual(idx["F2"]["value"], "38")

    def test_advanced_native(self):
        r = self.verify.prove_advanced.check_advanced()
        self.assertEqual([x["matches_with_native_values"] for x in r["states"]], [0, 238, 238])
        self.assertEqual((r["changed_on_edit"], r["new_names"]), (206, 217))

    def test_app_branch_tokens(self):
        idx = read.values_by_address(self.table(52, "Branch"))
        for addr in ("D2", "D3", "D4", "D5", "E2", "E3", "E5"):
            self.assertTrue(idx[addr]["formula"]["canonical"], addr)
        self.assertIn(34, idx["D2"]["formula"]["tokens"])
        self.assertNotIn(34, idx["D5"]["formula"]["tokens"])

    def test_probe_findings(self):
        errors = [
            c
            for sh in self.get(54)["sheets"]
            for t in sh["tables"]
            for c in t["cells"]
            if c["kind"] == "error"
        ]
        self.assertEqual(len(errors), 1)
        self.assertIn("MONTHNAME", errors[0]["formula"]["functions"])
        self.assertEqual(errors[0]["error"]["code"], 8)
        conv = read.find_table(self.get(54), "Conversions", "Results")
        hexcell = read.values_by_address(conv)["C3"]
        self.assertEqual(hexcell["kind"], "number")
        self.assertEqual(hexcell["data_format"]["base"], 16)

    def test_surgical_edit(self):
        result = self.compare(12, 19)
        self.assertEqual((result["common_records"], result["byte_identical_records"]), (1020, 1017))
        self.assertEqual(result["changed_kinds"], {6002: 1, 4011: 1, 11006: 1})
        self.assertFalse(result["new_records"] or result["removed_records"])
        self.assertTrue(result["formula_programs_identical"])
        self.assertTrue(self.get(19)["pending_recalculation"])
        self.assertEqual(
            check.assertions(self.get(20), util.load(self.verify.EXPECT / "Refreshed.json"))["assertions"], 54
        )

    def test_reformula(self):
        c = self.values(21, "Inputs", {"B2": 4.4, "B3": 2.6, "B4": 14})
        self.assertEqual(c["B4"]["formula"]["expression"], "=SUM(B2:B3)*2")
        self.assertTrue(c["B3"]["style"]["bold"])

    def test_sparse_patch(self):
        self.values(22, "Runs", {"B6": 0.75, "C2": 6})
        self.values(22, "Production costs", {"B2": 8.25, "B3": 24, "B4": 0})
        self.values(22, "Reconciliation", {"B2": 7.5, "B3": 0.75})

    def test_typed_roundtrip(self):
        r = self.plan(29, "Types")
        self.assertEqual((r["verified_cells"], r["verified_formulas"]), (64, 15))
        self.assertTrue(self.compare(23, 29)["formula_programs_identical"])

    def test_live_errors(self):
        c = self.values(30, "Division", {"B2": 0, "D2": "Check input", "D3": -1, "E2": True, "E3": True})
        self.assertEqual(c["C2"]["error"]["meaning"], "division_by_zero")
        self.assertEqual(c["C3"]["error"]["meaning"], "propagated")
        self.values(33, "Division", {"B2": 4, "C2": 3, "D2": 3, "C3": 9, "D3": 9, "E2": False, "E3": False})
        self.assertTrue(self.compare(30, 33)["formula_programs_identical"])

    def test_bands(self):
        r = self.plan(31, "Bands")
        self.assertEqual(r["verified_formulas"], 5)
        t = self.table(31, "Bands")
        self.assertEqual((t["header_rows"], t["header_columns"], t["footer_rows"]), (2, 2, 2))
        self.assertEqual(self.table(31, "Plain")["header_rows"], 0)

    def test_corner_cells(self):
        self.values(32, "Edges", {"B2": 3, "AG129": 12, "DX255": 13, "B256": 18})
        self.assertTrue(self.compare(28, 32)["formula_programs_identical"])

    def test_insert_row(self):
        self.values(34, "Parts", {"A3": "Beech", "D3": 40, "D4": 10, "B7": 32, "D7": 131})
        c = self.values(34, "Checks", {"B2": 5, "C2": 5, "D2": 131})
        self.assertEqual(c["C2"]["formula"]["expression"], "=Workshop::Parts::$B$4")
        self.assertEqual(c["D2"]["formula"]["expression"], "=SUM(Workshop::Parts::D2:D6)")
        self.values(34, "Second", {"B2": 5, "C2": 10, "B3": 32, "C3": 131})

    def test_delete_row(self):
        self.assertEqual(self.plan(35, "Moves")["verified_formulas"], 16)
        self.assertEqual(
            self.values(35, "Checks", {"B2": 5})["B2"]["formula"]["expression"], "=Workshop::Parts::B3"
        )
        self.assertFalse(self.compare(25, 35)["formula_programs_identical"])

    def test_deleted_reference(self):
        for table in ("Checks", "Second"):
            idx = read.values_by_address(self.table(46, table))
            for k in ["B2", "C2"]:
                self.assertEqual(idx[k]["formula"]["expression"], "=#REF!")
                self.assertEqual(idx[k]["error"]["meaning"], "invalid_reference")
        self.values(46, "Parts", {"B5": 19, "D5": 81})

    def test_sort(self):
        self.values(36, "Parts", {"A2": "Pine", "A3": "Elm", "A4": "Ash", "A5": "Oak"})
        self.values(36, "Checks", {"B2": 7, "C2": 7, "B3": 5, "C3": 5, "D2": 91})

    def test_categories(self):
        t = self.table(37, "Parts")
        self.assertEqual(t["categories"][0]["group_nodes"], 4)
        self.refuse(37, "Parts", "B2", 9, 11)

    def test_controls(self):
        self.plan(39, "CellControls")
        c = self.values(
            40, "Options", dict(B2=False, B3=4, B4=55, B5=6, B6="Gold", C2=0, C3=8, C4=57, C5=7, C6=4)
        )
        self.assertEqual(
            [c["B" + str(i)]["control"]["name"] for i in range(2, 7)],
            ["checkbox", "rating", "slider", "stepper", "popup"],
        )
        self.assertTrue(self.compare(39, 40)["formula_programs_identical"])

    def test_custom_formats(self):
        idx = self.values(44, "Grid", {"B2": 5000, "B3": "West", "B5": 14})
        self.assertEqual(
            [idx["B" + str(i)]["data_format"]["kind"] for i in (2, 3, 4)],
            ["custom_number", "custom_text", "custom_date"],
        )

    def test_highlights(self):
        self.plan(43, "Rules")
        c = self.values(43, "Grid", {"B5": 19, "C2": "Good", "D2": 7})
        self.assertEqual(c["D2"]["highlighting"]["applied_rule"], 1)
        self.assertIsNone(c["C2"]["highlighting"].get("applied_rule"))
        c = self.values(44, "Grid", {"B5": 14, "C2": "Check", "D2": 2})
        self.assertEqual(c["D2"]["highlighting"]["applied_rule"], 2)
        self.assertEqual(c["C2"]["highlighting"]["applied_rule"], 1)

    def test_merges(self):
        for k in (43, 44):
            self.assertEqual(self.table(k, "Grid")["merge_ranges"], ["B6:C6", "B7:D7"])
        self.assertEqual(self.table(45, "Grid")["merge_ranges"], ["B6:C6"])

    def test_refusals(self):
        for op in [
            (12, "Runs Pivot", "B3", 4, 5),
            (30, "Division", "B2", 0, 4),
            (35, "Parts", "B2", 3, 5),
            (40, "Options", "B4", 55, 45),
            (44, "Grid", "B2", 5000, 8000),
        ]:
            with self.subTest(op=op):
                self.refuse(*op)
