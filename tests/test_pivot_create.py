"""Controlled pivot creation is distinct from field changes on an existing workbook."""

from __future__ import annotations
from copy import deepcopy
from unittest import TestCase, skipUnless
from numbers_lab import check, pivot_create as pc, read, refresh, snapshot, util
from numbers_lab.archive import Document
from numbers_lab.wire import FormatError
from tests.test_pivots import HAVE, path
from tests.test_workbooks import TempLab, examples, workbook

P = examples / "pivots"
READY = (pc.DIR / "manifest.json").is_file()


def sample(name="Runs"):
    return util.load(P / (name + ".json"))


def profile(rows, **kw):
    tab = dict(name="Records", rows=rows, **kw)
    return pc.profile(dict(sheets=[dict(name="Source", tables=[tab])]), "Group", "Units")


class Profile(TestCase):
    base = [["Group", "Units"], ["Alpha", 1], ["Beta", 2]]

    def test_joint_profile(self):
        self.assertEqual(pc.profile(sample(), "Vendor", "Cash"), [3, 10, 2, 3, 3])
        self.assertEqual(pc.profile(sample("Shifts"), "Team", "Cost"), [3, 2, 2, 10])
        self.assertEqual(profile(self.base), [3, 2])

    def test_labels(self):
        for label in (None, 1, "aLPHA", "Alpha", "Two  spaces", "Label 2", "abc/", "Trailing ", "A" * 49):
            with self.subTest(label=label), self.assertRaises(FormatError):
                profile([*self.base[:2], [label, 2]])

    def test_column_typing(self):
        for val in (
            "Seven",
            False,
            {"formula": "=1+2", "expected": 3},
            {"date": "2024-03-24"},
            {"number": "1.12"},
        ):
            with self.subTest(val=val), self.assertRaises(FormatError):
                profile([*self.base[:2], ["Beta", val]])
        for values in ([None, None], ["One", "Two"]):
            with self.assertRaises(FormatError):
                profile([self.base[0], ["Alpha", values[0]], ["Beta", values[1]]])

    def test_units(self):
        for field in ("Status", "Vendor", "CASH", "Other"):
            with self.assertRaises(FormatError):
                pc.profile(sample(), "Vendor", field)
        with self.assertRaises(FormatError):
            pc.profile(sample(), "Status", "Cash")

    def test_unrecognized_format(self):
        for spec in (
            {"B2": {"kind": "currency", "currency": "USD", "decimals": 2}},
            {"B2:B3": {"kind": "percentage"}},
            {"B2:B3": {"kind": "currency", "currency": "GBP", "decimals": 2}},
            {"A2:A3": {"kind": "number"}},
        ):
            with self.subTest(spec=spec), self.assertRaises(FormatError):
                profile(self.base, formats=spec)

    def test_bounds(self):
        for nr, nc in ((2, 2), (129, 2), (4, 9)):
            rows = [["Group", "Units", "Time", "Cost", "Fee", "Tax", "Sales", "Orders", "Count"][:nc]] + [
                ["East" if i % 2 else "West", *([1] * (nc - 1))] for i in range(nr - 1)
            ]
            with self.subTest(nr=nr, nc=nc), self.assertRaises(FormatError):
                profile(rows)

    def test_unsupported_models(self):
        for options in (
            dict(header_rows=0),
            dict(header_columns=0),
            dict(footer_rows=1),
            dict(merges=[]),
            dict(hidden_columns=["B"]),
            dict(quick_filter={}),
            dict(controls={}),
            dict(position=[0, 0]),
        ):
            with self.subTest(options=options), self.assertRaises(FormatError):
                profile(self.base, **options)
        for opt in ("charts", "objects", "print_scale"):
            spec = sample()
            spec["sheets"][0][opt] = []
            with self.assertRaises(FormatError):
                pc.profile(spec, "Vendor", "Cash")
        with self.assertRaises(FormatError):
            pc.profile(util.load(examples / "RenderCosts.json"), "Vendor", "Cash")

    def test_namespace(self):
        p = sample()
        p["sheets"][0]["name"] = "RUNS PIVOT"
        with self.assertRaises(FormatError):
            pc.profile(p, "Vendor", "Cash")
        with self.assertRaises(FormatError):
            profile([["Group", "Units", "UNITS"], ["One", 1, 2], ["Two", 3, 4]])


@skipUnless(READY, "Local blank pivot control required")
class Builder(TempLab):
    def test_cli(self):
        r = self.cli("create-pivot", P / "Runs.json", self.out, "--row", "Vendor", "--sum", "Cash")
        self.assertTrue(r["requires_manual_refresh"] and not r["native_verified"])
        data = self.cli("check", self.out)
        self.assertEqual((data["stored_formulas"], data["unpopulated_pivots"]), (0, 1))
        self.assertIn("empty pivot", self.cli("check", self.out, "--settled", expected=2)["detail"])
        t = workbook(self.out)["sheets"][1]["tables"][0]
        self.assertEqual(t["pivot"]["values"][0]["header"], "Cash")
        self.assertTrue(t["pivot"]["needs_initial_refresh"])

    def test_two_shapes_and_no_residual_content(self):
        for name, row, measure in (("Shifts", "Team", "Cost"), ("Runs", "Vendor", "Cash")):
            p = sample(name)
            dest = self.base / (name + ".numbers")
            pc.build(p, dest, row, measure)
            with Document(dest) as d:
                self.assertFalse(d.body(1).sub(8).rid(5))
                for r in d.objects.values():
                    for label in (b"Amber", b"Blue", b"Gold", b"Records", b"Units"):
                        self.assertNotIn(label, r.payloads[0])
                b = read.project(d)
                self.assertEqual(len(b["sheets"]), 2)
                self.assertEqual(len(d.of_kind(6001)), 3)
                pc.shadow_check(d, b, p["sheets"][0]["tables"][0]["rows"], pc.profile(p, row, measure))

    def test_fresh_rule_identity(self):
        pc.build(sample(), self.out, "Vendor", "Cash")
        pc.build(sample(), self.src, "Vendor", "Cash")
        with Document(self.src) as a, Document(self.out) as b:
            first = a.of_kind(6370)[0].body
            second = b.of_kind(6370)[0].body
            for i in (3, 5, 19, 20):
                self.assertNotEqual(first.get(i), second.get(i))
            self.assertEqual(first.get(17), second.get(17))
            self.assertEqual(first.get(18), second.get(18))
            self.assertEqual(first.get(7), 1)

    def test_protect_dest(self):
        self.out.write_bytes(b"KEEP")
        with self.assertRaises(FileExistsError):
            pc.build(sample(), self.out, "Vendor", "Cash")
        self.assertEqual(self.out.read_bytes(), b"KEEP")

    def test_register(self):
        other = self.base / "alternate"
        original = pc.DIR / pc.NAME
        rep = pc.register(original, destination=other)
        self.assertEqual(rep["trial_builds"], 2)
        self.assertEqual(snapshot.digest_file(original), snapshot.digest_file(other / pc.NAME))
        with self.assertRaises(FormatError):
            pc.register(original, destination=other)
        (other / "manifest.json").chmod(0o600)
        (other / "manifest.json").write_bytes(b"{}")
        with self.assertRaises(FormatError):
            pc.build(sample(), self.out, "Vendor", "Cash", _root=other)
        self.assertFalse(self.out.exists())

    def test_no_partial_output(self):
        p = sample()
        p["sheets"][0]["tables"][0]["rows"][3][1] = "mixed"
        with self.assertRaises(FormatError):
            pc.build(p, self.out, "Vendor", "Cash")
        self.assertFalse(self.out.exists())

    def test_reject_symlink(self):
        self.src.symlink_to(pc.DIR / pc.NAME)
        with self.assertRaises(FormatError):
            pc.register(self.src, check_only=True)

    def test_blank_source_not_zero(self):
        pc.build(sample(), self.out, "Vendor", "Cash")
        book = workbook(self.out)
        self.assertTrue(read.match_value(check.checked_cell(book, "Logs", "Runs", "B5"), 0))
        self.assertTrue(read.match_value(check.checked_cell(book, "Logs", "Runs", "B6"), None))
        with Document(self.out) as d:
            altered = sample()["sheets"][0]["tables"][0]["rows"]
            altered[5][1] = 0
            with self.assertRaises(FormatError):
                pc.shadow_check(d, book, altered, [3, 10, 2, 3, 3])


@skipUnless(HAVE, "Local pivot authoring captures required")
class Native(TempLab):
    def test_wrong_controls(self):
        for n in (137, 139, 141, 155, 156, 160, 163):
            with self.subTest(control=n), self.assertRaises(FormatError):
                pc.register(path(n), check_only=True)

    def test_real_first_refresh(self):
        for i, j, name, normal in (
            (156, 157, "ShiftTotals", 4),
            (158, 160, "VendorTotals", 13),
            (159, 161, "ShiftTotals", 4),
        ):
            r = refresh.verify(path(i), path(j), P / (name + ".json"))
            self.assertEqual(r["assertions"], [0, 21])
            self.assertEqual(r["checked_groups"], 4)
            self.assertEqual(r["redundant_bold_overrides_removed"], normal)
            self.assertTrue(r["new_refresh_identity"])

    def test_source_edit(self):
        r = refresh.verify(
            path(162), path(163), P / "VendorUpdated.json", before_expect=P / "VendorPending.json"
        )
        self.assertEqual(r["changed_groups"], 1)
        self.assertEqual(r["assertions"], [21, 21])
        self.assertEqual(r["redundant_bold_overrides_removed"], 0)
        with Document(path(160)) as a, Document(path(162)) as b:
            diff = check.compare(a, b)
            self.assertEqual(len(diff["changed_records"]), 2)
            self.assertTrue(diff["formula_programs_identical"])

    def test_ordinary_source_changes_still_fail(self):
        with Document(path(158)) as a, Document(path(160)) as b:
            old = refresh.split(read.project(a, hashes=True))[0]
            new = refresh.split(read.project(b, hashes=True))[0]
            with self.assertRaises(FormatError):
                refresh.verify_source(a, b, old, new)
            for key, v in (
                ("value", "Other"),
                ("style", {"bold": False}),
                ("cell_sha256", "fake"),
                ("inherited_style", {}),
                ("style_ids", []),
            ):
                changed = deepcopy(new)
                changed["Logs", "Runs"]["cells"][0][key] = v
                with self.subTest(key=key), self.assertRaises(FormatError):
                    refresh.verify_source(a, b, old, changed, first_fill=True)

    def test_native_extents(self):
        for n, name, values in (
            (166, "Narrow", dict(Alpha=1, Beta=2)),
            (167, "Wide", dict(Alpha=351, Beta=353, Delta=340, Gamma=352)),
        ):
            t = workbook(path(n))["sheets"][1]["tables"][0]
            cells = refresh.saved_values(t, values.keys())
            for label, value in values.items():
                self.assertTrue(read.match_value(cells[label], value))
