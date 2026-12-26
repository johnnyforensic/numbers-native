"""Generate the long-table verification example. Emits only an explicit JSON plan."""

from __future__ import annotations

import argparse
import json


def sample(initial=3, last=9, gap=None):
    # Predict each expression using the known inputs of this single fixture.
    def result(formula, predicted):
        return {"formula": "=" + formula, "expected": predicted}

    items = {2: initial, 256: 2, 257: 4, 1024: 5, 1025: 6, 2048: 7, 2049: 8, 4095: last}
    units = [items.get(row, 1) for row in range(2, 4096)]
    total = sum(units)
    derived = [value * 2 + initial for value in units]
    values = [["Group", "Units", "Doubled", "Plus first"]]
    for i, n in enumerate(units, 2):
        values.append(
            [
                "Marker" if i in items else "Line",
                n,
                result(f"B{i}*2", 2 * n),
                result(f"C{i}+$B$2", derived[i - 2]),
            ]
        )
    values.append(
        [
            "Totals",
            result("SUM(B2:B4095)", total),
            result("SUM(C2:C4095)", 2 * total),
            result("SUM(D2:D4095)", sum(derived)),
        ]
    )
    sparse = [["Label", "Units"]] + [[None, None] for _ in range(1024)]
    sparse[1] = ["Start", 4]
    sparse[1023] = ["Left", 17]
    sparse[1024] = ["Right", 31]
    if gap is not None:
        sparse[512][1] = gap
    checks = [
        ["Measure", "Expected live"],
        ["First input", result("Ledger::Events::B2", initial)],
        ["Last input", result("Ledger::Events::$B$4095", last)],
        ["Units", result("Ledger::Events::B4096", total)],
        ["Doubled", result("Ledger::Events::C4096", 2 * total)],
        ["Plus first", result("Ledger::Events::D4096", sum(derived))],
        ["Last result", result("Ledger::Events::D4095", derived[-1])],
        ["Rows 256 and 257", result("SUM(Ledger::Events::D256:D257)", sum(derived[254:256]))],
        ["Rows 1024 and 1025", result("SUM(Ledger::Events::D1024:D1025)", sum(derived[1022:1024]))],
        ["Rows 2048 and 2049", result("SUM(Ledger::Events::D2048:D2049)", sum(derived[2046:2048]))],
        ["Whole column", result("SUM(Ledger::Events::B)", total)],
        ["Sparse sum", result("SUM(Sparse::Marks::B2:B1025)", 52 + (gap or 0))],
        ["Sparse midpoint", result("IF(ISBLANK(Sparse::Marks::B513),0,Sparse::Marks::B513)", gap or 0)],
        ["Difference", result("B4-B11", 0)],
    ]
    heading = dict(fill="#12384A", color="#FFFFFF", bold=True, size=12)
    return dict(
        sheets=[
            dict(
                name="Review",
                tables=[
                    dict(
                        name="Checks",
                        rows=checks,
                        row_height=30,
                        column_widths=[209, 144],
                        styles={"A1:B1": heading, "B4:B6": dict(fill="#E3F4F2", color="#075953", bold=True)},
                    )
                ],
            ),
            dict(
                name="Ledger",
                tables=[
                    dict(
                        name="Events",
                        rows=values,
                        footer_rows=1,
                        row_height=22,
                        column_widths=[96, 94, 101, 103],
                        styles={"A1:D1": heading, "B2": dict(fill="#FFEEBD", bold=True)},
                    )
                ],
            ),
            dict(
                name="Sparse",
                tables=[dict(name="Marks", rows=sparse, row_height=24, column_widths=[135, 110])],
            ),
        ]
    )


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--initial", type=int, default=3)
    cli.add_argument("--last", type=int, default=9)
    cli.add_argument("--gap", type=int)
    print(json.dumps(sample(**vars(cli.parse_args())), separators=(",", ":")))
