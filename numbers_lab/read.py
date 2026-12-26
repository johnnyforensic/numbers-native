"""Read the live sheet graph, physical cells and calculation programs without opening Numbers."""

from __future__ import annotations

from collections import Counter
from datetime import timedelta
from decimal import Decimal
from hashlib import sha256

from . import calculation, cells, charts, custom_formats, grid, styles
from . import cell_formats as fmt
from .formulas import Context, address, encode, from_pair, parse
from .util import require
from .wire import Message as M
from .wire import scalar

KINDS = {
    6000: "table",
    2011: "shape_or_text",
    3005: "image",
    3006: "mask",
    3007: "movie_or_audio",
    3008: "group",
    5021: "chart",
    3004: "line",
}


def contexts(d):
    result = []
    for sid in d.body(1, 1).refs(1):
        sheet = d.body(sid)
        if d.objects[sid].kind != 2:
            continue
        for oid in sheet.refs(2):
            if d.objects[oid].kind != 6000:
                continue
            model = d.body(d.body(oid).rid(2), 6001)
            result.append(
                Context(
                    model.string(1),
                    sheet.string(1),
                    model.string(8),
                    model.get(6),
                    model.get(7),
                    model.get(9, 0),
                    model.get(10, 0),
                    model.get(11, 0),
                )
            )
    require(len({t.uid for t in result}) == len(result), "duplicate table identity")
    return result


def axes(d, store, model, tag):
    ids = store.sub(1).refs(2) if tag == 1 else store.refs(2)
    result = {}
    for oid in ids:
        for m in map(M, d.body(oid, 6006).all(2)):
            idx = m.get(1)
            result[idx] = dict(size=scalar(m.get(2)), cells=m.get(4), hidden=m.get(3, 0))
    default = scalar(model.get(15 + tag))
    return dict(
        default=default, overrides={str(k + 1): v for k, v in result.items() if v["size"] or v["hidden"]}
    )


def pivot(d, drawable, model):
    if not (drawable.get(16) or model.rid(85)):
        return None
    result = {"model_id": drawable.rid(15), "owner_id": model.rid(85)}
    if model.rid(85):
        p = d.body(model.rid(85), 6370)

        def group(k):
            return [
                {
                    "column_uuid": from_pair(m.sub(1)) if m.get(1) else None,
                    "aggregate_code" if k == 5 else "grouping_code": m.get(3 if k == 5 else 2),
                }
                for m in map(M, p.sub(k).all(1))
            ]

        result.update(
            empty=bool(p.get(7)),
            needs_initial_refresh=bool(p.get(7) and any(p.sub(n).all(1) for n in (3, 4, 5))),
            source_table=p.string(12),
            source_uuid=from_pair(p.sub(8)) if p.get(8) else None,
            row_fields=group(3),
            column_fields=group(4),
            values=group(5),
            refresh_seconds_since_2001=scalar(p.get(9)),
            refresh_required_after_source_edit=True,
        )
        if p.get(18):
            result["refresh_uuid"] = from_pair(p.sub(18))
    return result


def merge_ranges(m):
    result = []
    for x in map(M, m.sub(47, 2).all(3)):
        try:
            token = M(x.sub(2, 1).all(1)[0])
            box = token.sub(40)
            require(token.get(1) == 67 and box.get(3) and box.get(4), "merge range")
            c = box.sub(3)
            r = box.sub(4)
            result.append(address(r.get(1), c.get(1)) + ":" + address(r.get(2, r.get(1)), c.get(2, c.get(1))))
        except (ValueError, IndexError, TypeError):
            result.append({"unmodeled": True})
    return result


def point(m):
    return [scalar(m.get(1)), scalar(m.get(2))]


def shape_info(d, oid):
    r = d.objects[oid]
    body = r.body
    kind = r.kind
    result = {"id": oid, "type": kind, "kind": KINDS.get(kind, "unmodeled")}
    if kind == 2011:
        sid = body.rid(2) or body.rid(4)
        if sid in d.objects and d.objects[sid].kind in (2001, 2005):
            result.update(text=b"".join(d.body(sid).all(3)).decode("utf8"), story=sid)
    if kind in (3005, 3007):
        result["media_ids"] = r.infos[0].packed(6)
    if kind == 5021:
        result.update(charts.chart(d, body))
    if kind in (3005, 3007, 3008, 2011, 5021):
        drawable = body.sub(1, 1) if kind == 2011 else body.sub(1)
        from . import canvas

        canvas.describe(d, r, drawable, result)
        result.update(
            position=point(drawable.sub(1, 1)), size=point(drawable.sub(1, 2)), locked=bool(drawable.get(5))
        )
    return result


def table_info(d, oid, by, cs, *, hashes=False, detail=True):
    drawable = d.body(oid, 6000)
    mid = drawable.rid(2)
    model = d.body(mid, 6001)
    store = model.sub(4)
    t = by[model.string(1)]
    result = dict(
        id=oid,
        model_id=mid,
        uid=t.uid,
        name=t.name,
        rows=t.rows,
        columns=t.cols,
        header_rows=t.hr,
        header_columns=t.hc,
        footer_rows=t.fr,
        show_title=bool(model.get(22)),
        freeze_rows=bool(model.get(12)),
        freeze_columns=bool(model.get(13)),
        repeat_headers=bool(model.get(29)),
        locked=bool(drawable.sub(1).get(5)),
        position=point(drawable.sub(1, 1, 1)),
        hidden_rows=model.get(14, 0),
        hidden_columns=model.get(15, 0),
        filtered_rows=model.get(40, 0),
        merge_ranges=merge_ranges(model),
        tiles=len(store.sub(3).all(1)),
    )
    p = pivot(d, drawable, model)
    if p:
        result["pivot"] = p
    if model.rid(86):
        rules = d.body(model.rid(86), 6372).refs(1)
        active = [k for k in rules if d.body(k, 6373).get(6)]
        if active:
            result["categories"] = []
            index = {}
            try:
                index = {
                    from_pair(M(key)): j for j, key in enumerate(grid.axis(d.body(model.rid(46), 6267), 1))
                }
            except (TypeError, KeyError, IndexError, ValueError):
                pass
            for rule in active:
                m = d.body(rule, 6373)
                item = dict(rule_id=rule, group_nodes=len(m.sub(3).all(3)), fields=[])
                for g in map(M, m.all(2)):
                    uid = from_pair(g.sub(1)) if g.get(1) else None
                    field = dict(column_uuid=uid, grouping=g.get(2))
                    if uid in index:
                        field["column"] = address(0, index[uid])[:-1]
                    item["fields"].append(field)
                result["categories"].append(item)
    sort = model.sub(44)
    if sort.all(2):
        result["sort_rules"] = [
            dict(index=v.get(1), direction={0: "ascending", 1: "descending"}.get(v.get(2), "unknown"))
            for v in map(M, sort.all(2))
        ]
    from . import visibility

    visibility.inspect(d, model, result, detail=detail)
    if model.sub(44).get(1):
        result["sort_order_code"] = model.sub(44).get(1)
    look = cells.tables(d, store)
    result.update(
        formula_programs=len(look.get(6, {})),
        comment_entries=len(look.get(19, {})),
        control_specs=len(look.get(21, {})),
        highlight_specs=len(look.get(18, {})),
    )
    if not detail:
        return result
    result.update(row_sizes=axes(d, store, model, 1), column_sizes=axes(d, store, model, 2))
    from . import highlights

    look["highlights"] = highlights.lookup(d, model)
    look["custom"] = custom_formats.registry(d)
    items = []
    for _, i, _, row in cells.tile_rows(d, model):
        require(len(items) + len(row) <= 1_000_000, "cell read budget exceeded")
        for j, raw in row.items():
            items.append(cells.read_one(raw, look, t, (i, j), cs, d, include_hash=hashes))
    if any(c["kind"] == "error" for c in items):
        errors = error_details(d, t.uid)
        for cell in items:
            if cell["kind"] == "error" and cell["address"] in errors:
                cell["error"] = errors[cell["address"]]
    result["cells"] = items
    return result


def error_details(d, uid):
    owners = calculation.roots(d)
    if uid not in owners:
        return {}
    by_id = {d.body(i).get(2): u for u, i in owners.items()}
    out = {}
    for item in map(M, d.body(owners[uid]).sub(10).all(2)):
        try:
            xy = item.sub(1)
            a = address(xy.get(3), xy.get(2))
            code = item.sub(2).get(1)
            detail = dict(
                code=code,
                meaning={4: "invalid_reference", 5: "division_by_zero", 13: "propagated"}.get(
                    code, "unmodeled"
                ),
            )
            if item.get(3):
                point = item.sub(3, 1)
                detail.update(
                    source_table_uid=by_id.get(item.sub(3).get(2)),
                    source_cell=address(point.get(3), point.get(2)),
                )
            if type(code) is int:
                out[a] = detail
        except (TypeError, ValueError, IndexError):
            continue
    return out


def project(d, *, detail=True, hashes=False):
    cs = contexts(d)
    by = {t.uid: t for t in cs}
    engine = d.body(calculation.anchor(d), 4000)
    pending = engine.rid(15)
    out = dict(
        locale=engine.string(16) or engine.string(5) or d.body(1).sub(8, 1).string(4),
        timezone=engine.string(10),
        pending_recalculation=bool(pending and d.body(pending, 4011).raw),
        calculation_nodes=engine.sub(2).get(5, 0),
        cached_values_only=True,
        sheets=[],
    )
    for sid in d.body(1).refs(1):
        sh = d.body(sid)
        if d.objects[sid].kind != 2:
            out["sheets"].append({"id": sid, "kind": "unsupported_sheet", "tables": [], "objects": []})
            continue
        item = dict(
            id=sid,
            name=sh.string(1),
            hidden=bool(sh.get(25)),
            landscape=not bool(sh.get(3, 1)),
            print_scale=scalar(sh.get(7)),
            autofit=bool(sh.get(6)),
            tables=[],
            objects=[],
        )
        if sh.rid(22):
            props = d.body(sh.rid(22)).sub(3)
            for k, label in ((1, "background"), (2, "tab_color")):
                if props.sub(k).get(1):
                    item[label] = styles.rgb(props.sub(k, 1))
        for oid in sh.refs(2):
            if d.objects[oid].kind == 6000:
                item["tables"].append(table_info(d, oid, by, cs, hashes=hashes, detail=detail))
            else:
                item["objects"].append(shape_info(d, oid))
        out["sheets"].append(item)
    charts.map_pivots(d, out, detail)
    out["custom_formats"] = custom_formats.report(d)
    out["media"] = [item for item in d.media().values() if item["available"]]
    out["record_inventory"] = {
        str(k): v for k, v in sorted(Counter(r.kind for r in d.objects.values()).items())
    }
    out["hyperlinks"] = (
        [{"id": r.oid, "url": r.body.string(2)} for r in d.of_kind(2032)] if detail else len(d.of_kind(2032))
    )
    return out


def values_by_address(t):
    return {c["address"]: c for c in t["cells"]}


def match_value(cell, v):
    if v == "" and "formula" not in cell:
        return False
    typ, x = cells.literal(v, formula_result="formula" in cell)
    kind = cell["kind"]
    if typ == 0:
        return kind == "blank"
    if typ == 2:
        return kind in ("currency", "number") and Decimal(cell["value"]) == x
    if typ == 5:
        return kind == "date" and (fmt.EPOCH + timedelta(seconds=x)).isoformat() == cell["value"]
    return {3: "text", 6: "boolean", 7: "duration"}.get(typ) == kind and cell.get("value") == x


def match_result(cell, v):
    """Numbers can save a text formula result as rich text. Never relax literal or edit guards."""
    if (
        cell.get("kind") == "rich_text"
        and isinstance(v, str)
        and cell.get("formula", {}).get("canonical") is True
    ):
        return cell.get("value") == v
    return match_value(cell, v)


def find_table(book, sheet, table):
    sh = calculation.one((s for s in book["sheets"] if s.get("name") == sheet), "matching sheet")
    return calculation.one((t for t in sh["tables"] if t["name"] == table), "matching table")


def verify_plan(book, plan, *, strict=False):
    from .create import validate

    validate(plan)
    sheets = book["sheets"]
    require(len(sheets) == len(plan["sheets"]), "sheet count differs")
    cs = []
    for sh, source in zip(sheets, plan["sheets"], strict=True):
        require(
            sh.get("name") == source["name"] and len(sh["tables"]) == len(source["tables"]),
            "sheet or table count changed",
        )
        for table, spec in zip(sh["tables"], source["tables"], strict=True):
            rs = spec["rows"]
            nr, nc = len(rs), len(rs[0])
            hr, hc, fr, _ = grid.settings(spec, nr, nc)
            require(
                (
                    table["name"],
                    table["rows"],
                    table["columns"],
                    table["header_rows"],
                    table["header_columns"],
                    table["footer_rows"],
                )
                == (spec["name"], nr, nc, hr, hc, fr),
                "table name, shape or headers differ for " + spec["name"],
            )
            cs.append(
                Context(
                    table["uid"],
                    sh["name"],
                    table["name"],
                    nr,
                    nc,
                    hr,
                    hc,
                    fr,
                    tuple(rs[hr - 1]) if hr else (),
                )
            )
    from . import linked

    index = 0
    count = 0
    programs = 0
    settings = 0
    for sh, source in zip(sheets, plan["sheets"], strict=True):
        from . import canvas

        settings += linked.verify(sh, source, cs, plan) + canvas.verify(sh, source)
        for table, spec in zip(sh["tables"], source["tables"], strict=True):
            ctx = cs[index]
            index += 1
            items = values_by_address(table)
            settings += verify_table(sh, source, table, spec, ctx, items, strict)
            for i, row in enumerate(spec["rows"]):
                for j, v in enumerate(row):
                    a = address(i, j)
                    item = items.get(a, {"kind": "blank"})
                    label = sh["name"] + "::" + table["name"] + "::" + a
                    if isinstance(v, dict) and "formula" in v:
                        node = parse(v["formula"], ctx, cs)
                        source_formula = item.get("formula", {})
                        if strict:
                            require(
                                sha256(encode(node, ctx, (i, j))).hexdigest()
                                == source_formula.get("program_sha256"),
                                "changed formula bytes " + label,
                            )
                        require(
                            "=" + node.display(ctx) == source_formula.get("expression"),
                            "changed formula " + label,
                        )
                        v = cells.prediction(v)
                        programs += 1
                    else:
                        require("formula" not in item, "unexpected formula " + label)
                    require(
                        match_result(item, v),
                        "value differs at " + label + " (found " + str(item.get("value", item["kind"])) + ")",
                    )
                    count += 1
    return {
        "verified_cells": count,
        "verified_formulas": programs,
        "verified_settings": settings,
        "pending_recalculation": book["pending_recalculation"],
        "native_recalculation_proven": False,
    }


def verify_table(sh, source, table, spec, ctx, items, strict):
    """Compare explicit plan options. Native saves can consolidate redundant inherited style properties."""
    from math import isclose

    from . import controls, highlights

    count = 0

    def verify(condition, name):
        nonlocal count
        require(condition, "setting mismatch in " + ctx.sheet + "::" + ctx.name + " " + name)
        count += 1

    from . import visibility

    visibility.verify(ctx, spec, table, verify)
    shape = (ctx.rows, ctx.cols)
    if "merges" in spec or strict:
        verify(set(spec.get("merges", [])) == set(table["merge_ranges"]), "merges")
    for key, option in cells.expand(spec.get("controls", {}), shape).items():
        a = address(*key)
        current = items[a].get("control", {})
        name, opts = controls.validate(option, spec["rows"][key[0]][key[1]])
        verify(current.get("name") == name, a + " control")
        for k, v in opts.items():
            if k != "kind":
                verify(current.get(k) == v, a + " control " + k)
    for key, option in cells.expand(spec.get("highlights", {}), shape).items():
        a = address(*key)
        current = items[a].get("highlighting", {})
        verify(
            current.get("rules") == highlights.validate(option) and current.get("cache_consistent"),
            a + " highlighting",
        )
    if not strict:
        return count
    for k in ("background", "tab_color"):
        if k in source:
            verify(sh.get(k) == source[k].upper(), k)
    verify(sh["landscape"] == source.get("landscape", False), "orientation")
    if "print_scale" in source:
        verify(isclose(source["print_scale"], sh["print_scale"], abs_tol=1e-5), "scale")
    for k, default in [("show_title", True), ("freeze_rows", bool(ctx.hr)), ("freeze_columns", bool(ctx.hc))]:
        verify(table[k] == spec.get(k, default), k)
    verify(table["repeat_headers"] == bool(ctx.hr and spec.get("repeat_headers", True)), "repeat headers")
    if "position" in spec:
        verify(
            all(isclose(x, y, abs_tol=1e-3) for x, y in zip(spec["position"], table["position"])), "position"
        )
    for what, sizes in [
        ("column", spec.get("column_widths", [110] * ctx.cols)),
        ("row", spec.get("row_heights", [spec.get("row_height", 27)] * ctx.rows)),
    ]:
        axis = table[what + "_sizes"]
        for i, v in enumerate(sizes, 1):
            actual = axis["overrides"].get(str(i), {}).get("size", axis["default"])
            verify(isclose(actual, v, abs_tol=1e-3), what + " " + str(i) + " size")
    for key, option in cells.expand(spec.get("styles", {}), shape).items():
        a = address(*key)
        cell = items.get(a, {})
        current = {**cell.get("inherited_style", {}), **cell.get("style", {})}
        for k, v in option.items():
            if k in ("color", "fill"):
                v = v.upper()
            x = current.get(k)
            verify(
                (x is not None and isclose(x, v, abs_tol=1e-4)) if k in ("size", "inset") else x == v,
                a + " style " + k,
            )
    for key, option in cells.expand(spec.get("formats", {}), shape).items():
        a = address(*key)
        current = items.get(a, {})
        v = spec["rows"][key[0]][key[1]]
        is_formula = type(v) is dict and "formula" in v
        if is_formula:
            v = cells.prediction(v)
        num = cells.literal(v, formula_result=is_formula)[1]
        expected = option if custom_formats.recognized(option) else fmt.decode(fmt.encode(option, num))
        verify(
            current.get("data_format") == expected
            if v is not None
            else expected in current.get("blank_formats", []),
            a + " format",
        )
    return count
