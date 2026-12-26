"""Formula inspection, scope, privacy and safeguards for paired-result evidence."""

from unittest import TestCase, skipUnless

from numbers_lab import create, trace, util
from numbers_lab.wire import FormatError
from tests.test_formulas import A, B, C, D, S, tree
from tests.test_pivots import HAVE, path
from tests.test_workbooks import HAVE_SEEDS, TempLab, plan


def sample():
    def cell(a, expr):
        return dict(address=a, kind="number", formula=dict(canonical=True, expression=expr), value="522.97")

    def table(c, cells):
        return dict(uid=c.uid, name=c.name, cells=cells)

    data = table(
        A,
        [
            dict(address="B2", kind="text", value="private data"),
            cell("C2", '=IF(B2="restricted",D2,E2)'),
            cell("C3", "=C2+C2"),
            cell("D3", "=SUM($B)"),
            cell("F5", "=B2"),
        ],
    )
    work = table(
        B,
        [
            cell("B2", "=SUM(Logs::Runs::C2:C3)"),
            cell("B3", "=B2+B2"),
            cell("C3", "=Summary::Runs::B2"),
        ],
    )
    return dict(
        pending_recalculation=False,
        sheets=[
            dict(name=A.sheet, tables=[data], objects=[]),
            dict(name=B.sheet, tables=[work, table(C, [])], objects=[]),
            dict(name=D.sheet, tables=[table(D, [])], objects=[]),
        ],
    )


class Static(TestCase):
    def test_private_values_and_formulas_are_not_emitted(self):
        book = sample()
        report = trace.analyze(book, S, A.sheet, A.name, "C2")
        raw = util.dump(report)
        for marker in (b"522.97", b"private data", b"restricted", b"IF("):
            self.assertNotIn(marker, raw)
        self.assertEqual([r["branch_argument"] for r in report["direct_references"]], [False, True, True])
        self.assertEqual(report["downstream"]["count"], 3)

    def test_repeated_table_scope_and_shortest_distance(self):
        task = trace.analyze(sample(), S, A.sheet, A.name, "b2")
        self.assertEqual(task["query"]["cell"], "B2")
        self.assertEqual(task["downstream"]["count"], 6)
        self.assertEqual(task["downstream"]["direct"], 3)
        self.assertEqual(task["upstream"]["count"], 0)
        other = trace.analyze(sample(), S, C.sheet, C.name, "B2")
        self.assertEqual(other["downstream"]["count"], 1)
        self.assertEqual(other["downstream"]["formulas"][0]["table"], "Main")

    def test_compact_whole_column(self):
        task = trace.analyze(sample(), S, A.sheet, A.name, "D3")
        self.assertEqual(
            task["direct_references"],
            [
                dict(
                    sheet=A.sheet,
                    table=A.name,
                    kind="column",
                    token="$B",
                    cells="B2:B119",
                    branch_argument=False,
                )
            ],
        )
        self.assertEqual(trace.analyze(sample(), S, A.sheet, A.name, "B1")["downstream"]["count"], 0)
        self.assertEqual(trace.analyze(sample(), S, A.sheet, A.name, "B120")["downstream"]["count"], 0)

    def test_range_and_truncation(self):
        x = trace.analyze(sample(), S, B.sheet, B.name, "B2", limit=1)
        self.assertEqual(x["direct_references"][0]["cells"], "C2:C3")
        self.assertEqual((x["upstream"]["count"], x["upstream"]["direct"]), (2, 2))
        self.assertEqual(len(x["upstream"]["formulas"]), 1)
        self.assertTrue(x["upstream"]["truncated"])
        self.assertFalse(x["downstream"]["truncated"])

    def test_branch_arguments_and_mixed_anchors(self):
        expr = tree("=IF(D4,SUM(Logs::Runs::$B2:$C3),B$6)", B)
        refs = trace.spans(expr)
        self.assertEqual([r["token"] for r in refs], ["D4", "$B2:$C3", "B$6"])
        self.assertEqual([r["branch_argument"] for r in refs], [False, True, True])
        self.assertEqual(refs[1]["sheet"], "Logs")

    def test_unknowns_reported_and_never_traced_as_formulas(self):
        book = sample()
        book["sheets"][0]["tables"][0]["cells"][1]["formula"]["canonical"] = False
        result = trace.analyze(book, S, A.sheet, A.name, "B2")
        self.assertEqual(result["skipped_ordinary_programs"], 1)
        self.assertEqual(result["downstream"]["count"], 2)
        self.assertIn("Partial", result["notes"][-1])
        with self.assertRaisesRegex(FormatError, "noncanonical"):
            trace.analyze(book, S, A.sheet, A.name, "C2")

    def test_bad_query(self):
        for sheet, tbl, addr, limit in [
            ("Bad", "Runs", "B2", 8),
            ("Logs", "other", "B2", 8),
            ("Logs", "Runs", "B121", 2),
            ("Logs", "Runs", "@B2", 2),
            ("Logs", "Runs", "B2", 0),
            ("Logs", "Runs", "B2", 10001),
        ]:
            with self.assertRaises(FormatError):
                trace.analyze(sample(), S, sheet, tbl, addr, limit=limit)

    def test_cycle_guard(self):
        book = sample()
        book["sheets"][0]["tables"][0]["cells"][1]["formula"]["expression"] = "=C3*2"
        with self.assertRaisesRegex(FormatError, "circular"):
            trace.analyze(book, S, A.sheet, A.name, "C2")

    def test_linked_and_unrelated_changes(self):
        start = [("Logs", "Runs", "B2")]
        end = [("Summary", "Main", "B3")]
        result = trace.linked_changes(sample(), S, start, end)
        self.assertEqual((result["connected_results"], result["max_distance"]), (1, 3))
        with self.assertRaisesRegex(FormatError, "lacks a reference path"):
            trace.linked_changes(sample(), S, start, end + [("Summary", "Main", "C3")])
        with self.assertRaisesRegex(FormatError, "reproducible"):
            trace.linked_changes(sample(), S, start, [("Logs", "Runs", "A2")])

    def test_unresolved_links(self):
        b = sample()
        b["sheets"][0]["objects"].append(dict(kind="chart", data_sources=[]))
        b["sheets"][1]["tables"].append(dict(name="Pivot", uid="Empty", pivot={}, cells=[]))
        r = trace.analyze(b, S, A.sheet, A.name, "B2")
        self.assertEqual(r["unresolved_links"], 2)
        self.assertFalse(r["related_charts"] or r["source_pivots"])


@skipUnless(HAVE_SEEDS, "Local Blank controls required")
class NewWorkbook(TempLab):
    def test_command(self):
        create.create(plan(), self.src)
        r = self.cli("trace", self.src, "--sheet", "Proof", "--table", "Inputs", "--cell", "B2")
        self.assertEqual(r["downstream"]["formulas"][0]["cell"], "B4")
        self.assertTrue(r["pending_recalculation"])
        self.cli(
            "trace",
            self.src,
            "--sheet",
            "Proof",
            "--table",
            "Inputs",
            "--cell",
            "B2",
            "--limit",
            "0",
            expected=2,
        )


@skipUnless(HAVE, "Local native recalculation controls required")
class Captures(TempLab):
    def test_ledger_trace(self):
        r = self.cli("trace", path("048"), "--sheet", "Logs", "--table", "Runs", "--cell", "B2")
        self.assertEqual(r["downstream"]["count"], 5)
        self.assertEqual(r["excluded_pivot_programs"], 4)
        self.assertEqual(r["related_charts"][0]["chart_type"], "bar")
        self.assertTrue(r["source_pivots"][0]["manual_refresh"])
        self.assertNotIn(b"Confirmed", util.dump(r))

    def test_pivot_not_an_ordinary_cell(self):
        r = self.cli(
            "trace", path("048"), "--sheet", "Runs Pivot", "--table", "Runs Pivot", "--cell", "B3", expected=2
        )
        self.assertIn("separately", r["detail"])

    def test_opposing_chains_and_finite_listing(self):
        r = self.cli(
            "trace", path(171), "--sheet", "Review", "--table", "Series", "--cell", "B2", "--limit", 5
        )
        self.assertEqual(r["downstream"]["count"], 2057)
        self.assertEqual(len(r["downstream"]["formulas"]), 5)
        self.assertTrue(r["downstream"]["truncated"])
