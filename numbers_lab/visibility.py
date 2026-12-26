"""Visible axes, independent manual hiding and one constrained Quick Filter per table."""

from __future__ import annotations

import re
from struct import pack, unpack

from . import calculation as ca
from . import formulas as fm
from . import grid
from .util import fields, num, require
from .wire import Message as M
from .wire import field as f
from .wire import ref


def column(text):
    require(isinstance(text, str) and re.fullmatch(r"[A-Z]{1,3}", text), "use an uppercase column letter")
    return fm.parse_address(text + "1")[1]


def cell_number(n):
    a, b = unpack("<QQ", fm.num_bytes(n))
    return f(1, n, 1) + f(2, a) + f(3, b), ref(17) + f(4, n, 1) + f(42, a) + f(43, b)


def fn(code, arity=1):
    return ref(16) + f(2, code) + f(3, arity)


def rule_programs(uid, pair, j, hide):
    # The hidden-state calculation rule starts in column 1 with relative
    # offsets. The compatibility formula and current list must both survive.
    offset = j - 1
    cur = ref(36) + f(26, ref((offset << 1) ^ (offset >> 63)) + f(2, 0))
    table = f(28, f(1, fm.cf_uuid(uid)))
    legacy_source = cur + f(27, ref(0) + f(2, 0)) + table

    def make(parts):
        return f(1, b"".join(f(1, v) for v in parts))

    explicit = make([cur + table, fn(168)])
    forward = f(2, offset & fm.MASK) + f(3, pair) + f(4, 0) + f(5, 0) + f(6, 1) + f(7, 0)
    left = ref(4) + f(4, forward) + f(8, 0) + f(9, 0)
    earlier = []
    values = []
    for value in hide:
        if type(value) is int:
            body, token = cell_number(value)
            tokens = [legacy_source, token, ref(12)]
            code, mode, position = 6, 1, 0
        else:
            body = f(4, value)
            txt = ref(19) + f(6, value)
            one = cell_number(1)[1]
            truth = ref(18) + f(5, 1)
            compare = [txt, legacy_source, fn(296, 2)]
            tokens = [
                txt,
                fn(77),
                legacy_source,
                fn(77),
                ref(12),
                ref(34),
                truth,
                ref(35),
                ref(34),
                *compare,
                fn(70),
                ref(34),
                truth,
                ref(35),
                ref(34),
                *compare,
                one,
                ref(12),
                ref(35),
                fn(62, 3),
                ref(35),
                fn(62, 3),
            ]
            code, mode, position = 37, 0, 2
        old = (
            f(1, make(tokens)) + f(2, code) + f(3, 0) + f(4, 0) + f(5, mode) + f(6, fm.MASK) + f(7, position)
        )
        earlier.append(f(1, old) + f(2, 0))
        values.append(f(10, body))
    right = ref(11) + b"".join(values)
    rule = ref(54) + f(2, 0) + f(3, 0) + f(4, left) + f(5, right) + f(6, ref(0)) + f(7, explicit) + f(8, 0)
    compat = M(ref(0) + f(2, 1)).replace(3, earlier).put(4, 0).replace(5, range(len(hide) + 1))
    modern = M(ref(0) + f(2, 1) + f(4, 0) + f(5, 0) + f(5, 1) + f(7, f(1, rule)))
    return compat, modern


def quick(t, spec):
    opt = spec["quick_filter"]
    fields(opt, {"column", "hide"}, {"column", "hide"})
    j = column(opt["column"])
    hide = opt["hide"]
    require(
        t.hr == 1 and j < t.cols and type(hide) is list and 1 <= len(hide) <= 32,
        "use one header row and a list of 1–32 hidden values",
    )
    vals = [r[j] for r in spec["rows"][t.hr : t.rows - t.fr]]
    text = type(hide[0]) is str
    normalize = fm.norm if text else lambda n: n
    for value in vals + hide:
        if text:
            require(
                isinstance(value, str)
                and re.fullmatch(r"[A-Za-z][ A-Za-z0-9_-]{0,59}", value)
                and value.strip() == value,
                "use simple text literals in the filtered column",
            )
        else:
            num(value, -1000000000, 1000000000, integer=True)
    targets = set(map(normalize, hide))
    require(
        len(targets) == len(hide) and targets < set(map(normalize, vals)),
        "list distinct present values and leave at least one visible",
    )
    require(
        not text or len(set(vals)) == len(set(map(normalize, vals))),
        "mixed-case lookalikes in filtered column",
    )
    indices = [r for r, v in enumerate(vals, t.hr) if normalize(v) in targets]
    return j, sorted(hide, key=normalize), indices


def manual(t, spec):
    rows = spec.get("hidden_rows", [])
    cols = spec.get("hidden_columns", [])
    require(type(rows) is list and type(cols) is list, "use arrays for hidden rows and columns")
    rs = [num(i, t.hr + 1, t.rows - t.fr, integer=True) - 1 for i in rows]
    cs = [column(c) for c in cols]
    require(
        len(rs) == len(set(rs)) < t.rows - t.hr - t.fr
        and len(cs) == len(set(cs)) < t.cols - t.hc
        and all(t.hc <= j < t.cols for j in cs),
        "hide distinct body indices only and leave visible content",
    )
    return sorted(rs), sorted(cs)


def install(tx, contexts, specs, models, owners):
    extra = []
    for t in contexts:
        spec = specs[t.uid]
        if not {"hidden_rows", "hidden_columns", "quick_filter"} & spec.keys():
            continue
        rs, cs = manual(t, spec)
        require(not spec.get("merges"), "do not hide or filter merged cells")
        m = tx.body(models[t.uid], 6001)
        require(len(m.sub(70).all(2)) == 1, "unexpected hidden-state index")
        state = m.sub(70, 2)
        axis = tx.body(m.rid(46), 6267)
        filtered = []
        if "quick_filter" in spec:
            require(
                not rs and not cs and not spec.get("controls"),
                "use a separate table for manual hiding or controls",
            )
            j, hide, filtered = quick(t, spec)
            target = tx.body(owners[t.uid], 4008)
            before, active = rule_programs(t.uid, target.get(1), j, hide)
            if m.rid(38) is None:
                # Later Blank sheets can omit the compatibility set until a rule exists.
                proto = tx.get(state.sub(3).rid(8))
                compat = tx.insert(6220, M(), models[t.uid], proto=proto, assign_uuid=True)
                m = m.put(38, ref(compat))
                tx.update(models[t.uid], m, refs=[*tx.refs(models[t.uid]), compat])
            for obj, body in ((m.rid(38), before), (state.sub(3).rid(8), active)):
                old = tx.body(obj, 6220)
                require(not tx.refs(obj) and not old.all(3) and not old.all(7), "existing filter set")
                tx.update(obj, body)
            owner = ca.one(
                (
                    r.oid
                    for r in tx.d.of_kind(4008)
                    if r.body.get(3) == 4
                    and r.body.get(1) == state.sub(3).get(1)
                    and r.body.get(12) == target.get(1)
                ),
                "row filter owner",
            )
            coords = [(r, 1) for r in range(t.rows)]
            nodes = [ref(1) + f(2, r) + f(6, b"") for r, c in coords]
            mapping = M(f(1, f(1, target.get(1)) + f(2, ca.coord_set(coords))))
            ca.set_nodes(tx, owner, nodes, uuidmap=mapping)
            spans = [
                f(1, f(2, 1) + f(3, r)) + f(2, ref(target.get(2)) + f(2, 0) + f(3, ref(j))) for r, c in coords
            ]
            tx.update(owner, tx.body(owner).within((7,), lambda h: h.replace(1, spans)))
            extra.append((t.uid, tx.body(owner).get(2), coords))
        for tag, axiskey, manual_indices, hidden_indices in ((2, 1, cs, []), (3, 4, rs, filtered)):
            extent = state.sub(tag)
            require(not extent.all(2) and not extent.all(12), "preexisting visibility state")
            values = grid.axis(axis, axiskey)
            entries = [
                f(1, values[i]) + f(reason, 1)
                for reason, group in ((2, manual_indices), (3, hidden_indices))
                for i in reversed(group)
            ]
            state = state.put(tag, extent.replace(2, entries))
        tx.update(models[t.uid], m.within((70,), lambda x: x.put(2, state)))
    return extra


def describe_rule(rule, model):
    item = rule.sub(1)
    result = dict(predicate_code=item.get(1))
    if item.get(1) != 54 or item.sub(5).get(1) != 11:
        return result
    try:
        left = item.sub(4, 4)
        j = 1 + fm.signed(left.get(2))
        require(
            fm.from_pair(left.sub(3)) == model.string(1) and 0 <= j < model.get(7), "unknown relative filter"
        )
        terms = []
        for arg in map(M, item.sub(5).all(10)):
            if arg.get(4) is not None:
                terms.append(arg.string(4))
            elif arg.get(2) is not None and arg.get(3) is not None:
                value = fm.decimal_value(pack("<QQ", arg.get(2), arg.get(3)))
                require(value == value.to_integral() and abs(value) <= 10**15, "unsupported filter number")
                terms.append(int(value))
            else:
                raise ValueError("unknown criterion")
        result.update(kind="quick_filter", column=fm.address(0, j)[:-1], hide=terms)
    except (ValueError, TypeError, IndexError, KeyError, ArithmeticError):
        result["unmodeled"] = True
    return result


def inspect(d, model, out, *, detail):
    """Field 40 alone can read zero while three rows are filtered. Follow UUIDs."""
    if model.rid(38):
        legacy = d.body(model.rid(38))
        if legacy.get(2) or legacy.all(3) or legacy.all(7):
            out["filter"] = dict(
                enabled=bool(legacy.get(2)),
                match="any" if legacy.get(1) else "all",
                legacy_rule_count=len(legacy.all(3)),
                rule_count=len(legacy.all(7)),
                rule_enabled=[bool(v) for v in legacy.packed(6)],
            )
    states = model.sub(70).all(2)
    if not states:
        return
    if len(states) != 1:
        out["multiple_visibility_states"] = len(states)
    axis = d.body(model.rid(46)) if model.rid(46) else M()
    for tag, axiskey, key in ((2, 1, "columns"), (3, 4, "rows")):
        extent = M(states[0]).sub(tag)
        if extent.rid(8):
            active = d.body(extent.rid(8))
            if active.get(2) or active.all(3) or active.all(7):
                target = "filter" if tag == 3 else "column_filter"
                item = out.setdefault(target, {})
                item.update(
                    enabled=bool(active.get(2)),
                    match="any" if active.get(1) else "all",
                    rule_count=len(active.all(7)),
                    rule_enabled=[bool(v) for v in active.packed(6)],
                )
                if detail:
                    item["rules"] = [describe_rule(M(v), model) for v in active.all(7)]
        entries = list(map(M, extent.all(2)))
        if not entries:
            continue
        try:
            index = {value: i for i, value in enumerate(grid.axis(axis, axiskey))}
        except (TypeError, KeyError, IndexError, ValueError):
            index = {}
        for code, reason in ((2, "hidden_"), (3, "filtered_"), (4, "pivot_hidden_")):
            ids = [x.get(1) for x in entries if x.get(code)]
            if not ids:
                continue
            target = reason + key
            out[target] = max(len(ids), out.get(target, 0))
            if detail:
                ordered = sorted(index[x] for x in ids if x in index)
                out[target + "_indices"] = [n + 1 if tag == 3 else fm.address(0, n)[:-1] for n in ordered]
                if len(ordered) != len(ids):
                    out["unresolved_visibility"] = True
        if extent.all(12) or extent.all(9) or extent.all(10) or extent.all(7):
            out["group_visibility"] = True


def verify(t, spec, table, check):
    if "hidden_rows" in spec or "hidden_columns" in spec:
        rs, cs = manual(t, spec)
        check(table.get("hidden_rows_indices", []) == [r + 1 for r in rs], "hidden rows")
        check(
            table.get("hidden_columns_indices", []) == [fm.address(0, c)[:-1] for c in cs], "hidden columns"
        )
    if "quick_filter" in spec:
        j, vals, indices = quick(t, spec)
        info = table.get("filter", {})
        check(
            info.get("enabled") and info.get("rule_count") == 1 and info.get("match") == "all", "quick filter"
        )
        rule = ca.one(info.get("rules", []), "quick filter rule")
        check(
            rule.get("column") == fm.address(0, j)[:-1]
            and rule.get("kind") == "quick_filter"
            and set(rule.get("hide", [])) == set(vals),
            "quick filter values",
        )
        check(table.get("filtered_rows_indices") == [i + 1 for i in indices], "filtered row identities")
