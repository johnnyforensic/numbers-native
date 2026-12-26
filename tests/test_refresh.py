"""Separate native pivot refresh from ordinary formula replay."""

from unittest import TestCase, skipUnless

from numbers_lab import refresh, util, workflow
from numbers_lab.wire import FormatError
from tests.test_pivots import HAVE, path
from tests.test_workbooks import TempLab, examples


class Semantics(TestCase):
    def test_numeric_presentation_change(self):
        self.assertEqual(
            workflow.stored_value(dict(kind="currency", value="2.40")),
            workflow.stored_value(dict(kind="number", value="2.4")),
        )
        self.assertNotEqual(
            workflow.stored_value(dict(kind="boolean", value=False)),
            workflow.stored_value(dict(kind="number", value="0")),
        )
        self.assertNotEqual(
            workflow.stored_value(dict(kind="blank")), workflow.stored_value(dict(kind="number", value="0"))
        )

    def test_requires_pivot(self):
        with self.assertRaises(FormatError):
            refresh.split(dict(sheets=[dict(name="A", tables=[])]))

    def test_visible_unique_pivot(self):
        t = dict(name="Results", pivot={})
        with self.assertRaises(FormatError):
            refresh.split(dict(sheets=[dict(name="A", hidden=True, tables=[t])]))
        with self.assertRaises(FormatError):
            refresh.split(dict(sheets=[dict(name="A", tables=[t, t])]))

    def test_one_value_per_label(self):
        sample = dict(
            header_rows=1,
            rows=3,
            cells=[
                dict(address="A2", kind="text", value="A"),
                dict(address="A3", kind="text", value="A"),
                dict(address="B2", kind="number", value="2"),
            ],
        )
        with self.assertRaises(FormatError):
            refresh.saved_values(sample, {"A"})
        sample["cells"][1]["value"] = "B"
        with self.assertRaises(FormatError):
            refresh.saved_values(sample, {"A", "C"})
        self.assertEqual(refresh.saved_values(sample, {"A", "B"})["B"]["kind"], "blank")
        sample["cells"][2]["kind"] = "text"
        with self.assertRaises(FormatError):
            refresh.saved_values(sample, {"A"})


@skipUnless(HAVE, "Requires the private native refresh captures")
class Observed(TempLab):
    after = examples / "expect/Refreshed.json"
    before = examples / "expect/PendingPivot.json"
    units = examples / "pivots/Units.json"

    def test_ledger(self):
        for i in (13, 49):
            report = self.cli(
                "check-refresh",
                path(f"{i:03}"),
                path(f"{i + 1:03}"),
                self.after,
                "--before-expect",
                self.before,
            )
            self.assertEqual(report["assertions"], [54, 54])
            self.assertEqual(report["changed_groups"], 1)
            self.assertEqual(report["unchanged_ordinary_tables"], 4)
            self.assertTrue(report["new_refresh_identity"] and report["stable_pivot_binding"])
            self.assertFalse(report["native_refresh_proven"])

    def test_newly_populated(self):
        report = self.cli("check-refresh", path(140), path(141), self.units)
        self.assertEqual(report["checked_groups"], 3)
        self.assertEqual(report["mode"], "first population")
        self.assertEqual(report["unchanged_ordinary_tables"], 1)

    def test_value_population(self):
        r = self.cli("check-refresh", path(143), path(144), examples / "pivots/Value.json")
        self.assertEqual(r["mode"], "first population")
        self.assertEqual(r["assertions"], [0, 10])
        self.assertEqual(r["checked_groups"], 3)

    def test_value_refresh(self):
        r = self.cli(
            "check-refresh",
            path(145),
            path(146),
            examples / "pivots/UpdatedValue.json",
            "--before-expect",
            examples / "pivots/PendingValue.json",
        )
        self.assertEqual(r["mode"], "updated totals")
        self.assertEqual(r["assertions"], [10, 10])
        self.assertEqual(r["checked_groups"], 3)
        self.assertEqual(r["changed_groups"], 1)

    def test_edit_is_not_refresh(self):
        self.assertIn(
            "ordinary table",
            self.cli(
                "check-refresh",
                path("048"),
                path("050"),
                self.after,
                "--before-expect",
                examples / "expect/Base.json",
                expected=2,
            )["detail"],
        )

    def test_no_refresh(self):
        self.assertIn(
            "refresh identity",
            self.cli(
                "check-refresh",
                path("050"),
                path("050"),
                self.after,
                "--before-expect",
                self.after,
                expected=2,
            )["detail"],
        )

    def test_expectations_must_correspond(self):
        with self.assertRaises(FormatError):
            refresh.verify(path(140), path(141), self.units, before_expect=self.before)
        with self.assertRaises(FormatError):
            refresh.verify(path("049"), path("050"), self.after)
        with self.assertRaises(FormatError):
            refresh.verify(path("049"), path("050"), self.before, before_expect=self.after)
        with self.assertRaises(FormatError):
            refresh.verify(path(138), path(141), self.units)

    def test_require_updated_group(self):
        for item in (self.before, self.after):
            spec = util.load(item)
            spec["pivots"][0]["values"].pop("Render A")
            (self.base / item.name).write_bytes(util.dump(spec))
        self.assertIn(
            "no asserted group",
            self.cli(
                "check-refresh",
                path("049"),
                path("050"),
                self.base / self.after.name,
                "--before-expect",
                self.base / self.before.name,
                expected=2,
            )["detail"],
        )

    def test_distinguish_pivot_programs(self):
        stats = self.cli("check", path("048"))
        self.assertEqual(stats["stored_formulas"], 11)
        self.assertEqual(stats["ordinary_formulas"], 7)
        self.assertEqual(stats["pivot_formulas"], 4)
        self.assertEqual(stats["opaque_ordinary_formulas"], 0)
        self.assertEqual(stats["opaque_pivot_formulas"], 4)
