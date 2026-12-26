"""Generate a fictional, editable time series and its independent predicted results."""

from __future__ import annotations

import argparse
import json


def validate(days, first, last):
    if type(days) is not int or not 2 <= days <= 366:
        raise ValueError("choose 2 to 366 days")
    if any(type(v) is not int or not 0 <= v <= 99 for v in (first, last)):
        raise ValueError("use integer readings from 0 through 99")


def sample(days=70, first=11, last=14):
    validate(days, first, last)

    def formula(source, expected):
        return {"formula": "=" + source, "expected": expected}

    def table(name, rows, widths, **options):
        return dict(name=name, rows=rows, column_widths=widths, **options)

    # Four summary formulas plus two per day. A 70-day run exercises 144 formulas.
    limit = 20
    points = [first, *(4 + i * 3 % 5 for i in range(2, days)), last]
    labels = [f"D{i:03d}" for i in range(1, days + 1)]
    values = [["Day", "Volume"]]
    readings = [["Day", "Reading"]]
    flags = [["Day", "Alert"]]
    for r, (label, value) in enumerate(zip(labels, points, strict=True), 2):
        if r == 2:
            source = "Overview::Inputs::B2"
        elif r == days + 1:
            source = "Overview::Inputs::B3"
        else:
            source = f"Source::Readings::B{r}"
        readings.append([label, value if 2 < r < days + 1 else None])
        values.append([label, formula(source, value)])
        flags.append([
            label,
            formula(f'IF(Daily::B{r}>=Overview::Inputs::$B$4,"High","")', "High" if value >= limit else ""),
        ])

    inputs = table(
        "Inputs",
        [["Reading", "Units"], ["First day", first], ["Last day", last], ["Fixed limit", limit]],
        [120, 86],
        row_height=28,
        styles={"B2:B3": {"fill": "#DBEDF9", "color": "#123F62", "bold": True}},
    )
    check = table(
        "Checkpoints",
        [
            ["Measure", "Result"],
            ["First", formula("Log::Daily::B2", first)],
            ["Last", formula(f"Log::Daily::B{days + 1}", last)],
            ["Total", formula(f"SUM(Log::Daily::B2:B{days + 1})", sum(points))],
            ["High days", formula(f'COUNTIF(Log::Alerts::B2:B{days + 1},"High")', sum(v >= limit for v in points))],
        ],
        [120, 86],
        row_height=28,
        highlights={"B2:B3": [dict(when="ge", value=limit, fill="#105B52", color="#FFFFFF", bold=True)]},
    )
    legend = table(
        "Guide",
        [["Color", "Meaning"], ["Blue", "Inputs"], ["Green", "20 or more"]],
        [82, 124],
        row_height=26,
        styles={"A2": {"fill": "#DBEDF9", "color": "#123F62"}, "A3": {"fill": "#105B52", "color": "#FFFFFF"}},
    )
    chart = dict(type="line", source_sheet="Log", table="Daily", box=[252, 64, 565, 325])
    snapshot = dict(name="Overview", tables=[inputs, check, legend], charts=[chart], landscape=True, print_scale=0.78)
    daily = table("Daily", values, [92, 106], row_height=22, freeze_rows=True)
    alerts = table("Alerts", flags, [92, 106], position=[232, 0], row_height=22, freeze_rows=True)
    raw = table("Readings", readings, [92, 106], row_height=22, freeze_rows=True)
    note = table(
        "Where to edit",
        [["Position", "Source"], ["First and last", "Overview → Inputs"], ["Other days", "Readings → Reading"]],
        [134, 185],
        position=[230, 0],
    )
    return {"sheets": [snapshot, dict(name="Log", tables=[daily, alerts]), dict(name="Source", tables=[raw, note])]}


def expectations(days=70, first=11, last=14):
    """Build typed checks from the inputs without reading the generated workbook."""
    validate(days, first, last)
    # The interior sequence repeats every five days and is always below the limit.
    middle = [5, 8, 6, 4, 7] * ((days + 2) // 5)
    values = [first, *middle[: days - 2], last]
    checks = []

    def cell(sheet, table, row, value, *, formula=True, **options):
        checks.append(dict(sheet=sheet, table=table, cell=f"B{row}", value=value, formula=formula, **options))

    for input_row, day_row, value in [(2, 2, first), (3, days + 1, last)]:
        cell("Overview", "Inputs", input_row, value, formula=False)
        cell("Overview", "Checkpoints", input_row, value, applied_rule=1 if value >= 20 else None)
        cell("Log", "Daily", day_row, value)
        cell("Log", "Alerts", day_row, "High" if value >= 20 else "")
    cell("Overview", "Checkpoints", 4, sum(values))
    cell("Overview", "Checkpoints", 5, int(first >= 20) + int(last >= 20))
    chart = dict(
        sheet="Overview",
        source_sheet="Log",
        source_table="Daily",
        column="B",
        type="line",
        labels=[f"D{i:03d}" for i in range(1, days + 1)],
        values=values,
    )
    return dict(no_errors=True, pending_recalculation=False, cells=checks, charts=[chart])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--days", type=int, default=70)
    parser.add_argument("--first", type=int, default=11)
    parser.add_argument("--last", type=int, default=14)
    parser.add_argument("--expect", action="store_true", help="Output saved-state assertions for check or replay")
    args = vars(parser.parse_args())
    build = expectations if args.pop("expect") else sample
    try:
        print(json.dumps(build(**args), ensure_ascii=False, indent=2))
    except ValueError as exc:
        parser.error(str(exc))
