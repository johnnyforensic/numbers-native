"""Read Numbers graph-linked TSCH drawing labels, numeric caches and source identities."""

from hashlib import sha256

from . import grid
from .formulas import address, from_cf, from_pair
from .util import require
from .wire import Message as M
from .wire import scalar

TYPES = {
    i + 1: n
    for i, n in enumerate(
        (
            "column",
            "bar",
            "line",
            "area",
            "pie",
            "stacked column",
            "stacked bar",
            "stacked area",
            "scatter",
            "mixed",
            "2-axis",
            "3D column",
            "3D bar",
            "3D line",
            "3D area",
            "3D pie",
            "3D stacked column",
            "3D stacked bar",
            "3D stacked area",
            "interactive column",
            "interactive bar",
            "bubble",
            "interactive scatter",
            "interactive bubble",
            "donut",
            "3D donut",
            "radar",
        )
    )
}


def axis_pos(value):
    if value is None:
        return None
    raw = M(value)
    require(raw.get(2) == 0, "unmodeled coordinate base")
    v = raw.get(1)
    return (v >> 1) ^ -(v & 1)


def source_digest(programs):
    """Include each series, category and title in order. A count alone misses shifted endpoints."""
    digest = sha256()
    for field in (1, 3, 4):
        for entry in programs.all(field):
            digest.update(bytes([field]))
            digest.update(len(entry).to_bytes(8, "big"))
            digest.update(entry)
    return digest.hexdigest()


def chart(d, body):
    m = body.sub(10000)
    data = m.sub(7)
    kind = m.get(1)
    result = dict(
        chart_type_code=kind,
        chart_type=TYPES.get(kind, "unmodeled"),
        row_labels=[x.decode("utf8") for x in data.all(1)],
        column_labels=[x.decode("utf8") for x in data.all(2)],
        cached_grid=[],
        data_sources=[],
        cached_values_only=True,
    )
    for row in map(M, data.all(3)):
        values = []
        for point in map(M, row.all(1)):
            if point.get(1) is not None:
                values.append(scalar(point.get(1)))
            elif not point.fields:
                values.append(None)
            else:
                values.append({"unmodeled": True})
        result["cached_grid"].append(values)
    mediator = m.rid(8)
    if not mediator or mediator not in d.objects or d.objects[mediator].kind != 12006:
        return result
    info = d.body(mediator, 12006)
    f = info.sub(3)
    result["mediator_id"] = mediator
    result["owner_uuid"] = info.string(2)
    result["source_program_sha256"] = source_digest(f)
    result["source_program_counts"] = {
        label: len(f.all(k)) for k, label in [(1, "values"), (3, "row_names"), (4, "column_names")]
    }
    by_uid = {r.body.string(1): r.body for r in d.of_kind(6001)}
    for raw in map(M, f.all(1)):
        tokens = list(map(M, raw.sub(1).all(1)))
        entry = {"table_uids": sorted({from_cf(t.sub(28, 1)) for t in tokens if t.get(28)})}
        try:
            require(
                len(tokens) == 2
                and tokens[0].get(1) == 36
                and tokens[1].get(1) == 16
                and tokens[1].get(2) == 175
                and tokens[1].get(3) == 1
                and len(entry["table_uids"]) == 1,
                "complex source",
            )
            model = by_uid[entry["table_uids"][0]]
            col = axis_pos(tokens[0].get(26))
            row = axis_pos(tokens[0].get(27))
            if row is None and col is not None and 0 <= col < model.get(7):
                entry.update(table=model.string(8), whole_column=address(0, col)[:-1])
            elif col is None and row is not None and 0 <= row < model.get(6):
                entry.update(table=model.string(8), whole_row=row + 1)
            else:
                entry["unmodeled"] = True
        except (KeyError, TypeError, ValueError, IndexError):
            entry["unmodeled"] = True
        result["data_sources"].append(entry)
    return result


def map_pivots(d, book, detail):
    tables = {t["uid"]: t for sh in book["sheets"] for t in sh["tables"]}
    for t in tables.values():
        p = t.get("pivot")
        if not p:
            continue
        p["physical_rows_only"] = True
        p["note"] = (
            "Physical order and stored aggregates can differ from the displayed pivot. Verify grand totals and filters in Numbers."
        )
        u = p.get("source_uuid")
        if u not in tables:
            continue
        source = tables[u]
        model = d.body(source["model_id"])
        try:
            cols = {from_pair(M(key)): i for i, key in enumerate(grid.axis(d.body(model.rid(46), 6267), 1))}
        except (TypeError, KeyError, IndexError, ValueError):
            continue
        values = {c["address"]: c for c in source.get("cells", ())}
        for label in ("row_fields", "column_fields", "values"):
            for element in p[label]:
                j = cols.get(element.get("column_uuid"))
                if j is None:
                    continue
                element["column"] = address(0, j)[:-1]
                if source["header_rows"] and detail:
                    coord = address(source["header_rows"] - 1, j)
                    if coord in values:
                        element["header"] = values[coord].get("value")
