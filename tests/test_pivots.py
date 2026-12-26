"""Check field authoring, cache separation and the native refresh captures."""

from unittest import TestCase, skipUnless
from uuid import UUID

from numbers_lab import check, graph, pivots, read, snapshot, util, workflow
from numbers_lab.archive import Document
from numbers_lab.wire import FormatError, field
from numbers_lab.wire import Message as M
from tests.test_workbooks import ROOT, TempLab, workbook

ARTIFACTS = ROOT / "research/controls"
HAVE = (ARTIFACTS / "manifest.jsonl").is_file()


def path(n):
    return next(ARTIFACTS.glob(str(n) + "-*.numbers"))


def request(n=138, **overrides):
    return (
        dict(
            source_sha256=snapshot.fingerprint(path(n))["sha256"],
            sheet="Records Pivot",
            table="Records Pivot",
            source_sheet="Source",
            source_table="Records",
            row="Group",
            sum="Units",
        )
        | overrides
    )


def info(n):
    return workbook(path(n))["sheets"][1]["tables"][0]["pivot"]


def simple():
    return dict(
        rows=4,
        columns=2,
        header_rows=1,
        header_columns=1,
        footer_rows=0,
        cells=[
            dict(address="A1", kind="text", value="Team"),
            dict(address="B1", kind="text", value="Sales"),
            dict(address="A2", kind="text", value="Alpha"),
            dict(address="B2", kind="number", value="3.5"),
            dict(address="A3", kind="text", value="Beta"),
            dict(address="B3", kind="number", value="4"),
            dict(address="A4", kind="text", value="Alpha"),
        ],
    )


LABELS = dict(row="Team", sum="Sales")


class FieldSafety(TestCase):
    def test_allow_blank_amount(self):
        self.assertEqual(pivots.resolve(simple(), LABELS), 1)

    def test_mixed_or_wrong_types(self):
        for assignment in [
            dict(kind="currency"),
            dict(kind="error"),
            dict(kind="text"),
            dict(data_format={"kind": "percentage"}),
            dict(formula={"expression": "=1"}),
        ]:
            item = simple()
            item["cells"][3].update(assignment)
            with self.subTest(change=assignment), self.assertRaises(FormatError):
                pivots.resolve(item, LABELS)

    def test_ambiguous_names(self):
        for change in ("ALPHA", "Alpha ", "Beta\tPlus", ""):
            item = simple()
            item["cells"][-1]["value"] = change
            with self.assertRaises(FormatError):
                pivots.resolve(item, LABELS)

    def test_different_heading(self):
        for override in [dict(row="Sales"), dict(sum="Team"), dict(sum="sales"), dict(row="Team2")]:
            with self.assertRaises(FormatError):
                pivots.resolve(simple(), LABELS | override)

    def test_group_definition(self):
        origin = M(field(7, 1) + field(9, 2, 1) + field(18, b"untouched"))
        group, measure = [graph.uuid_pair(UUID(int=i).bytes) for i in (17, 19)]
        a = pivots.configuration(origin, group, measure)
        b = pivots.configuration(origin, group, measure)
        self.assertEqual(a.sub(3, 1).get(1), group)
        self.assertEqual(a.sub(5, 1).get(1), measure)
        self.assertEqual(a.sub(5, 1).get(3), 2)
        self.assertEqual(a.get(7), 1)
        self.assertEqual(a.get(9), origin.get(9))
        self.assertEqual(a.get(18), origin.get(18))
        self.assertNotEqual(a.get(19), b.get(19))
        self.assertNotEqual(a.get(20), b.get(20))


@skipUnless(HAVE, "Native controls are private to the lab")
class Native(TempLab):
    def test_cli(self):
        spec = self.base / "request.json"
        spec.write_bytes(util.dump(request()))
        report = self.cli("configure-pivot", path(138), spec, self.out)
        self.assertEqual(report["records"] - report["byte_identical_records"], 2)
        self.assertTrue(report["requires_manual_refresh"])
        result = self.cli("check", self.out)
        self.assertEqual(result["unpopulated_pivots"], 1)
        self.assertIn("empty pivot", self.cli("check", self.out, "--settled", expected=2)["detail"])
        t = workbook(self.out)["sheets"][1]["tables"][0]
        self.assertEqual(t["pivot"]["values"][0]["header"], "Units")
        self.assertEqual(t["pivot"]["row_fields"][0]["header"], "Group")
        self.assertTrue(t["pivot"]["needs_initial_refresh"])
        self.assertEqual(t["pivot"]["refresh_uuid"], info(138)["refresh_uuid"])
        self.assertEqual(t["cells"], workbook(path(138))["sheets"][1]["tables"][0]["cells"])

    def test_existing_native_definition(self):
        p = info(139)
        self.assertFalse(p["empty"])
        self.assertEqual(p["values"][0]["column"], "C")
        self.assertEqual(p["values"][0]["header"], "Value")
        self.assertEqual(p["values"][0], info(143)["values"][0])
        self.assertEqual(p["row_fields"], info(143)["row_fields"])
        self.assertEqual(p["refresh_uuid"], info(138)["refresh_uuid"])

    def test_actual_refresh(self):
        r = info(140)
        s = info(141)
        self.assertTrue(r["empty"])
        self.assertFalse(s["empty"])
        self.assertTrue(r["needs_initial_refresh"])
        self.assertFalse(s["needs_initial_refresh"])
        self.assertNotEqual(r["refresh_uuid"], s["refresh_uuid"])
        self.assertEqual(r["row_fields"], s["row_fields"])
        self.assertEqual(r["values"], s["values"])
        params = request()
        params.pop("source_sha256")
        spec = dict(pivots=[dict(**params, values={"Amber": 6, "Blue": 5, "Gold": 4})])
        self.assertEqual(check.assertions(workbook(path(141)), spec)["assertions"], 4)
        with self.assertRaises(FormatError):
            check.assertions(workbook(path(140)), spec)
        with Document(path(141)) as doc:
            self.assertTrue(workflow.verify(doc, settled=True)["ok"])

    def test_duplicate_or_existing(self):
        for n in (139, 140, 141, 143):
            with self.subTest(n=n), self.assertRaises(FormatError):
                pivots.configure(path(n), request(n), self.out)
            self.assertFalse(self.out.exists())

    def test_source_and_shape_guards(self):
        for changes in (
            dict(sheet="Source"),
            dict(table="Records"),
            dict(source_table="Bad"),
            dict(source_sha256="0" * 64),
            dict(row="Value"),
            dict(sum="Other"),
            dict(column="A"),
        ):
            with self.subTest(change=changes), self.assertRaises(FormatError):
                pivots.configure(path(138), request(**changes), self.out)
            self.assertFalse(self.out.exists())

    def test_compare_measured_program(self):
        with Document(path(138)) as d:
            source = read.contexts(d)[0]
            self.assertEqual(d.of_kind(6370)[0].body.get(17), pivots.whole_source(source.uid))

    def test_source_dollars(self):
        t = workbook(path("048"))["sheets"][0]["tables"][0]
        self.assertEqual(pivots.resolve(t, dict(row="Vendor", sum="Cash")), 1)
        data = read.values_by_address(t)
        self.assertEqual(data["B6"]["kind"], "blank")
        self.assertTrue(read.match_value(data["B5"], 0))

    def test_comparison(self):
        with Document(path(138)) as before, Document(path(140)) as after:
            diff = check.compare(before, after)
            self.assertEqual(diff["changed_kinds"], {6370: 1, 11006: 1})
            self.assertEqual(diff["removed_records"], [])
            self.assertEqual(diff["new_records"], [])
            self.assertEqual(diff["byte_identical_records"], 755)
