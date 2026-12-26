"""Emit a plan for three tables with the same name and opposite dependency directions."""

from __future__ import annotations

import argparse
import json


def sample(start=7):
    def formula(expression, expected):
        return {"formula": "=" + expression, "expected": expected}

    heading = dict(fill="#19394C", color="#FFFFFF", bold=True, size=12)
    report = [
        ["Scope check", "Result"],
        ["Forward end", formula("Forward::Series::B1025", start + 1023)],
        ["Reverse end", formula("Reverse::Series::B2", start + 2046)],
        ["Local source", formula("Series::B2", start)],
        ["Equal origins", formula("Forward::Series::B2-Reverse::Series::$B$1025", 0)],
        ["Forward sum", formula("SUM(Forward::Series::B)", 1024 * start + 523776)],
        ["Reverse sum", formula("SUM(Reverse::Series::B)", 1024 * start + 1047552)],
        ["Two chains", formula('IF(B2+B3=2*B4+3069,"MATCH","CHECK")', "MATCH")],
        ["Difference", formula("B7-B6", 523776)],
        ["Last pair", formula("SUM(Reverse::Series::$B$1024:$B$1025)", 2 * start + 2)],
    ]
    summaries = dict(
        name="Checks",
        rows=report,
        row_height=30,
        column_widths=[180, 122],
        styles={"A1:B1": heading, "B8": dict(fill="#D6F1EB", color="#075953", bold=True)},
    )
    source = dict(
        name="Series",
        rows=[["Parameter", "Input"], ["Starting number", start]],
        row_height=32,
        column_widths=[180, 122],
        styles={"A1:B1": heading, "B2": dict(fill="#FFF1C5")},
    )
    sheets = [dict(name="Review", tables=[summaries, source])]
    for direction in ("Forward", "Reverse"):
        rows = [["Position", "Reading"]]
        for n in range(1024):
            if direction == "Forward":
                ref = "Review::Series::$B$2" if n == 0 else f"B{n + 1}+1"
                expected = start + n
            else:
                ref = "Review::Series::$B$2" if n == 1023 else f"B{n + 3}+2"
                expected = start + 2 * (1023 - n)
            rows.append([f"Step {n + 1}", formula(ref, expected)])
        table = dict(
            name="Series", rows=rows, row_height=24, column_widths=[145, 123], styles={"A1:B1": heading}
        )
        sheets.append(dict(name=direction, tables=[table]))
    return dict(sheets=sheets)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--start", type=int, default=7)
    print(json.dumps(sample(parser.parse_args().start), separators=(",", ":")))
