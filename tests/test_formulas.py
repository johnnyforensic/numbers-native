from __future__ import annotations

from unittest import TestCase
from uuid import UUID

from numbers_lab import features, reference
from numbers_lab import formulas as f
from numbers_lab.wire import FormatError, field, ref


def context(n, tab="Runs", sheet="Logs"):
    return f.Context(
        str(UUID(int=n)).upper(),
        sheet,
        tab,
        120,
        60,
        1,
        1,
        1,
        ("Name", "Units", "Rate", "Paid", "Code", "Label"),
    )


A = context(201)
B = context(202, "Main", "Summary")
C = context(203, "Runs", "Summary")
D = context(204, "Team B", "Team's list")
S = [A, B, C, D]


def tree(value, ctx=A):
    return f.parse(value, ctx, S)


class References(TestCase):
    def test_address_roundtrips(self):
        for col in range(1024):
            for row in [0, 120, 999999]:
                self.assertEqual((row, col), f.parse_address(f.address(row, col)))

    def test_bad_addresses(self):
        for s in ("A0", "A01", "A 1", "WXYZ2", "ZZZ3", "A1000001", "$A1", "B$5", "4", "A", ""):
            with self.assertRaises(FormatError):
                f.parse_address(s)

    def test_writable_catalog(self):
        self.assertEqual(f.PROVEN, set(f.ARITY))
        self.assertLessEqual(f.PROVEN, reference.HELP.keys())
        self.assertLessEqual(f.PROVEN, reference.IDS.keys())

    def test_help_urls(self):
        self.assertEqual(len(reference.HELP), 355)
        self.assertTrue(
            all(s.startswith("https://support.apple.com/guide/functions/") for s in reference.HELP.values())
        )
        self.assertEqual(reference.function_info("SUMIF")["direct_writer"], "tested")

    def test_unknown_function_fail(self):
        with self.assertRaises(FormatError):
            reference.function_info("Nonexistent_Apple_function")
        with self.assertRaises(FormatError):
            reference.installed("../foo")

    def test_verified_examples(self):
        self.assertEqual(set(reference.trials()["function_arities"]), f.PROVEN)
        self.assertEqual(len(reference.HELP.keys() & reference.IDS.keys()), 355)
        self.assertEqual(reference.IDS["PHI"], 385)
        for name in f.PROVEN:
            result = reference.function_info(name, examples=True)
            self.assertTrue(result["examples"], name)
            self.assertFalse(set(result["native_trial_arity"]) - set(result["writer_arity"]), name)
        self.assertEqual(reference.catalog(manual=True)["count"], len(reference.HELP) - len(f.PROVEN))
        with self.assertRaises(FormatError):
            reference.catalog("", examples=True)

    def test_guide_matrix(self):
        rows = features.topics()
        self.assertEqual(list(range(1, 175)), [r["n"] for r in rows])
        self.assertTrue(all(r["url"].startswith("https://support.apple.com/guide/numbers/") for r in rows))
        self.assertGreaterEqual(features.search("pivot")["matches"], 5)
        self.assertTrue(any(t["n"] == 63 for t in features.search("refresh", tasks=True)["tasks"]))

    def test_name_lookup(self):
        self.assertEqual(tree("=Runs::C3", B).v[0], C)
        self.assertEqual(tree("=Logs::Runs::C3", B).v[0], A)
        self.assertEqual(tree("='Team''s list'::Team B::C3", B).v[0], D)
        self.assertEqual(tree("=Summary::Runs::B2", A).v[0], C)
        self.assertEqual(tree("=RUNS::B2", A).v[0], A)
        with self.assertRaises(FormatError):
            tree("=Runs::A1", D)

    def test_bracket_header(self):
        self.assertEqual(tree("=SUM([uNiTs])").display(A), "SUM($B$2:$B$119)")
        with self.assertRaises(FormatError):
            tree("=SUM([Unknown])")
        m = f.Context(A.uid, A.sheet, A.name, 4, 2, 1, 0, 0, ("Units", "UNITS"))
        with self.assertRaises(FormatError):
            f.parse("=SUM([units])", m, [m])

    def test_anchors(self):
        expressions = [
            "=B2",
            "=$B$2",
            "=$B2",
            "=B$2",
            "=SUM($B$2:$C$8)",
            "=SUM(B2:C8)",
            "=SUM($B2:C$8)",
            "=SUM(B$2:$C8)",
            "=SUM($B2:$C8)",
            "=SUM(B$2:C$8)",
        ]
        for expr in expressions:
            for origin in ((1, 3), (0, 0), (39, 40), (119, 59)):
                for t in (A, B):
                    expr1 = expr.replace("B2", "Logs::Runs::B2") if t == B and expr == "=B2" else expr
                    node = tree(expr1, t)
                    raw = f.encode(node, t, origin)
                    r = f.decode(raw, t, origin, S)
                    self.assertTrue(r["canonical"], expr1)
                    self.assertEqual("=" + node.display(t), r["expression"])

    def test_operators(self):
        for op in f.OPS:
            n = tree("=B2" + op + "C2")
            self.assertEqual(n.tag, "binary")
            self.assertEqual(f.decode(f.encode(n, A, (2, 4)), A, (2, 4), S)["expression"], "=B2" + op + "C2")

    def test_precedence(self):
        n = tree("=1+2*3^4/5")
        self.assertEqual(n.v, "+")
        self.assertEqual(n.args[1].v, "/")
        self.assertEqual(n.args[1].args[0].v, "*")
        self.assertEqual(n.args[1].args[0].args[1].v, "^")

    def test_qualified_string(self):
        for s in ('=IF(C2=1,"a""b","月")', "=-A2", "=(A2+B2)*25%", "=True", "=IFERROR(1/C2,-2)"):
            n = tree(s)
            r = f.decode(f.encode(n, A, (2, 4)), A, (2, 4), S)
            self.assertTrue(r["canonical"])
            self.assertEqual(r["expression"], "=" + n.display(A))

    def test_malformed_inputs(self):
        for s in (
            "",
            "==1",
            "SUM(1)",
            "=$B$0",
            "=B2 B2",
            "=SUM()",
            "=SUM(B2,)",
            "=SUM(B2:B2)",
            "=ZZZ10",
            "=A1000",
            "=Outside::A1",
            "=Book::Logs::Runs::A1",
            "=Sheet!A1",
            "=IF(C2,1)",
            "=SUM(B2;C2)",
            "=1.2.3",
            "=A1#",
            "=SUM(B2:C$3)",
            '=STOCK("ABC")',
            "=SOMME(1,2)",
            "=IFERROR(1/0)",
            "=1^2^3",
            "=-1^2",
            "=B2=C2=A2",
            "=SUM(B3:B1)",
            '=COUNTIF(B2,">2")',
            '=SUMIF(B2:B4,"A",C2:C3)',
            "=1+" * 100,
            "=1" * 900,
        ):
            with self.subTest(s=s), self.assertRaises(FormatError):
                tree(s)

    def test_spill_guard(self):
        for s in (
            "=A2:D5",
            "=C2:C6*2",
            "=ABS(A2:A3)",
            "=INDEX(B2:C3,0,1)",
            "=INDEX(B2:C3,1)",
            "=IF(1,A2:A4,1)",
            "=SUM(B2:B3*2)",
            "=-(A2:A3)",
            "=COUNTIF(A2:A3,C2:C3)",
        ):
            with self.subTest(s=s), self.assertRaises(FormatError):
                tree(s)

    def test_grouping_of_imported_postfix_programs(self):
        for expression in [
            "=(B2+C2)*2",
            "=B2-(C2-D2)",
            "=B2/(C2*D2)",
            "=B2+(C2+D2)",
            "=B2^(C2^D2)",
            "=(B2^C2)^D2",
            "=(-B2)^D2",
            "=-(B2+C2)",
            "=(B2+C2)%",
            "=(B2>C2)=TRUE",
        ]:
            with self.subTest(expression=expression):
                raw = f.encode(tree(expression), A, (1, 4))
                tokens = f.M(raw).sub(1).all(1)
                without_lists = field(1, b"".join(field(1, t) for t in tokens if f.M(t).get(1) != 25))
                projection = f.decode(without_lists, A, (1, 4), S)
                self.assertEqual(projection["expression"], expression)
                self.assertFalse(projection["canonical"])
                self.assertEqual(f.encode(tree(projection["expression"]), A, (1, 4)), raw)

    def test_unsupported_reference_classes_remain_opaque(self):
        for token, name in [(66, "category"), (68, "view"), (70, "spill")]:
            raw = field(1, field(1, ref(token)))
            result = f.decode(raw, A, (1, 4), S)
            self.assertFalse(result["canonical"])
            self.assertTrue(result["unmodeled"])
            self.assertNotIn("expression", result)
            self.assertEqual(result["limitation"], name + " reference")

    def test_unknown_token(self):
        raw = field(1, field(1, ref(909)))
        r = f.decode(raw, A, (2, 4), S)
        self.assertTrue(r["unmodeled"])
        self.assertFalse(r["canonical"])
        self.assertNotIn("expression", r)

    def test_range_edges(self):
        n = tree("=SUM(B2:B5)+C2+Summary::Main::B3+C2")
        points, ranges, flag = f.dependencies(n, A)
        self.assertEqual(len(points), 2)
        self.assertEqual(ranges, [(A.uid, 1, 1, 4, 1)])
        self.assertFalse(flag)
        self.assertTrue(f.dependencies(tree("=IF(A2,C2,D2)"), A)[2])
        self.assertEqual(f.dependencies(tree("=IF(A2,SUM(B2:C3),0)"), A)[1], [(A.uid, 1, 1, 2, 2)])
        self.assertEqual(f.dependencies(tree("=SUM(B2:C3)+SUM(B2:C3)"), A)[1], [(A.uid, 1, 1, 2, 2)])

    def test_cycles(self):
        for graph in (
            {(A.uid, (1, 1)): tree("=B2")},
            {(A.uid, (1, 1)): tree("=SUM(B2:B4)")},
            {(A.uid, (1, 1)): tree("=Summary::Main::B2"), (B.uid, (1, 1)): tree("=Logs::Runs::B2", B)},
        ):
            with self.assertRaises(FormatError):
                f.validate_graph(graph)

    def test_whole_axis(self):
        for expr in [
            "=SUM(B)",
            "=SUM($B)",
            "=SUM(B:C)",
            "=SUM($B:$C)",
            "=SUM(Logs::Runs::2)",
            "=SUM(Logs::Runs::$2)",
            "=SUM([[Units]])",
            "=SUM(Logs::Runs::B:C)",
            "=SUM(B)+SUM(B)",
        ]:
            n = tree(expr)
            for pos in [(1, 6), (32, 1), (3, 3)]:
                r = f.decode(f.encode(n, A, pos), A, pos, S)
                self.assertTrue(r["canonical"], expr)
                self.assertEqual(r["expression"], "=" + n.display(A))
        self.assertEqual(tree("=SUM([[Units]])").display(A), "SUM($B)")
        coords = list(tree("=SUM(B)").coordinates())
        self.assertEqual((len(coords), coords[0][1], coords[-1][1]), (118, (1, 1), (118, 1)))
        self.assertEqual(len(list(tree("=SUM(Runs::2)").coordinates())), 59)
        with self.assertRaisesRegex(FormatError, "circular"):
            f.validate_graph({(A.uid, (1, 1)): tree("=SUM(B)")})
        self.assertEqual(f.validate_graph({(A.uid, (119, 1)): tree("=SUM(B)")}), 118)

    def test_spanning_guards(self):
        for expr in [
            "=SUM(B:$C)",
            "=SUM(C:B)",
            "=SUM(B:B)",
            "=INDEX(B,1)",
            "=SUM([[Missing]])",
            "=SUM(Runs::2:4)",
            "=SUM(Runs::121)",
            "=B",
            "=IF(C2,B,C)",
            "=SUM(DXX)",
            "=ROWS(B)",
        ]:
            with self.subTest(expr=expr), self.assertRaises(FormatError):
                tree(expr)

    def test_compositions(self):
        for expr in (
            "=SUM(FILTER(B2:B5,C2:C5>0,0))",
            '=TEXTJOIN("/",TRUE,UNIQUE(A2:A5))',
            "=SUM(SEQUENCE(2,4,1,1))",
            "=SUM(TRANSPOSE(B2:C5))",
            "=ARRAYTOTEXT(SORT(B2:B4),1)",
            "=SUM(MMULT(C2:D3,E2:E3))",
            "=SUBTOTAL(9,B2:B4)",
            "=PHI(0)",
            '=REGEX.EXTRACT("m15","[0-9]+")',
        ):
            n = tree(expr)
            self.assertTrue(f.decode(f.encode(n, A, (7, 7)), A, (7, 7), S)["canonical"])

    def test_no_spill_extensions(self):
        for expr in (
            "=UNIQUE(B2:B3)",
            "=FILTER(B2:B5,C2:C5>0,0)",
            "=ABS(FILTER(B2:B5,C2:C5>0,0))",
            "=SUM(FILTER(B2:B5,C2:C3=1))",
            "=SUM(FILTER(B2:B5,C2:C5=E2:E5))",
            "=SUM(TRANSPOSE(SEQUENCE(4)))",
            '=TEXTJOIN(UNIQUE(A2:A5),TRUE,"x")',
            "=SUM(SEQUENCE(B2))",
            "=SUM(SEQUENCE(1000))",
            "=SUM(SEQUENCE(256,128))",
            "=SUM(MUNIT(20))",
            "=SUM(MMULT(C2:D4,E2:F4))",
            "=SUM(MINVERSE(A2:C3))",
            '=REGEX.EXTRACT("x","[a-z]",0)',
            "=REGEX.EXTRACT(A2,B2)",
            '=REGEX("bad")',
            "=SUBTOTAL(33,B2:B5)",
            "=SUM(TAKE(B2:B4,0))",
            "=SUM(DROP(B2:B5,4))",
            "=SUM(CHOOSECOLS(A2:B5,4))",
            "=SUM(SORT(B2:B5,2))",
            "=SUM(EXPAND(A2:A8,4,2,0))",
        ):
            with self.subTest(expr=expr), self.assertRaises(FormatError):
                tree(expr)

    def test_scalar_extensions(self):
        for expr in (
            '=XLOOKUP("K",A2:A5,B2:B5)',
            '=TEXTJOIN(" ",TRUE,A2:A4)',
            "=IFS(C2=2,7,C2=3,8,TRUE,9)",
            "=PI()",
            "=XMATCH(A2,B2:B6)",
            '=HLOOKUP("K",A1:C4,2,FALSE)',
            "=INDEX(B2:B5,XMATCH(A2,A2:A5))",
        ):
            n = tree(expr)
            self.assertTrue(f.decode(f.encode(n, A, (4, 4)), A, (4, 4), S)["canonical"])

    def test_lookup_guards(self):
        for expr in (
            "=XLOOKUP(A2,A2:B5,C2:D5)",
            "=XLOOKUP(A2,A2:A3,C2:C5)",
            "=LOOKUP(A2,B2:B6,C2)",
            "=XMATCH(A2,B2:C3)",
            '=VLOOKUP("K",A2:C4,4,FALSE)',
            '=HLOOKUP("K",A1:C4,0,FALSE)',
            "=ROW(C2:C4)",
            '=TEXTJOIN(" ",B2:B3,B3:B6)',
            "=IFS(TRUE,3,4)",
            "=IFS(1)",
            '=REPT("x",100000)',
            '=REPT("x",C2)',
            '=MINIFS(A2:A4,B2:C6,"A")',
            '=MAXIFS(A2:A4,B2,"A")',
            "=PI(1)",
            "=SUM()",
            "=MDETERM(B2:C4)",
        ):
            with self.subTest(expr=expr), self.assertRaises(FormatError):
                tree(expr)

    def test_deep_graph_in_either_order(self):
        t = f.Context(A.uid, "Control", "Daily", 4096, 2)
        specs = {(t.uid, (i, 1)): f.parse("=B" + str(i + 2), t, [t]) for i in range(4095)}
        self.assertEqual(4095, f.validate_graph(specs))
        self.assertEqual(4095, f.validate_graph(dict(reversed(list(specs.items())))))
        specs[t.uid, (4095, 1)] = f.parse("=B1", t, [t])
        with self.assertRaisesRegex(FormatError, "circular"):
            f.validate_graph(specs)
        with self.assertRaisesRegex(FormatError, "circular"):
            f.validate_graph(dict(reversed(list(specs.items()))))

    def test_cross_table_chain(self):
        self.assertEqual(
            2,
            f.validate_graph(
                {(A.uid, (1, 1)): tree("=Summary::Main::B2"), (B.uid, (1, 1)): tree("=Logs::Runs::C2", B)}
            ),
        )
