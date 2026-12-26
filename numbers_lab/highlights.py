"""Numbers conditional formatting adapted from the local Pages controls.

The serialized expression and its older compatibility copy must agree.
A matching cell alone cannot establish that an editable rule is present.
"""

from __future__ import annotations

import operator
from decimal import Decimal, localcontext
from hashlib import sha256
from struct import unpack
from uuid import UUID

from .cell_formats import get_slot, rectangle
from .formulas import num_bytes as decimal_bytes
from .util import enum, fields, flag, num, paint, require, string
from .wire import Message, field, ref, scalar, uvar

# predicate ID, comparison token and evaluator
TESTS = {
    "eq": (5, 11, operator.eq),
    "ne": (6, 12, operator.ne),
    "gt": (7, 7, operator.gt),
    "ge": (8, 8, operator.ge),
    "lt": (9, 9, operator.lt),
    "le": (10, 10, operator.le),
}
NAMES = {v[0]: k for k, v in TESTS.items()}
NAMES[36] = "text_is"
EMPHASIS = {"bold": 1, "italic": 2, "underline": 11, "strike": 12}
NOMATCH = 15


def validate(rules):
    require(isinstance(rules, list) and 1 <= len(rules) <= 10, "provide 1–10 ordered highlighting rules")
    result = []
    for item in rules:
        keys = {"when", "value", "fill", "color"}
        fields(item, keys | EMPHASIS.keys(), keys)
        k = enum(item["when"], NAMES.values())
        v = item["value"]
        if k == "text_is":
            string(v, limit=100)
            require(
                v.isascii() and v.isprintable() and v == v.strip(),
                "use Numbers for non-ASCII or whitespace-sensitive text tests",
            )
        else:
            num(v, -1e12, 1e12)
            require(not v or abs(v) >= 1e-12, "threshold too small")
        for nm in ("fill", "color"):
            paint(item[nm])
        result.append(
            dict(
                when=k,
                value=v,
                fill=item["fill"].upper(),
                color=item["color"].upper(),
                **{f: True for f in EMPHASIS if f in item and flag(item[f])},
            )
        )
    require(len({t["when"] == "text_is" for t in result}) == 1, "use one kind of value for each range")
    return result


def precise(n):
    # The native inspector serializes a binary double AND its decimal128
    # counterpart. Normalizing trailing integral zeros can change the exponent.
    with localcontext() as c:
        c.prec = 34
        return +Decimal.from_float(float(n))


def winner(rules, item):
    k, v = item["kind"], item["value"]
    if k == "rich_text" and item.get("formula", {}).get("canonical") is True and isinstance(v, str):
        # A saved formula can reference a rich string. Only the plain characters participate.
        k = "text"
    if k == "text" and v == "" and item.get("cached"):
        return NOMATCH
    if rules[0]["when"] == "text_is":
        require(k == "text" and v.isascii() and v.isprintable(), "choose plain ASCII text values")
        return next((i for i, r in enumerate(rules) if v.lower() == r["value"].lower()), NOMATCH)
    require(k in ("number", "currency"), "choose numeric cells for numeric rules")
    x = Decimal(v)
    for i, r in enumerate(rules):
        threshold = r["value"]
        if precise(threshold) != Decimal(str(threshold)):
            require(
                abs(x - Decimal(str(threshold)))
                > max(abs(x), abs(precise(threshold)), Decimal("1e-12")) * Decimal("1e-14"),
                "decimal value is too close to an inexact binary threshold. Use Numbers to check rounding",
            )
        if TESTS[r["when"]][2](x, precise(threshold)):
            return i
    return NOMATCH


def _entry(model, item, cid, pid):
    u = UUID(model.string(1)).bytes
    pair = ref(int.from_bytes(u[:8], "little")) + field(2, int.from_bytes(u[8:], "little"))
    words = b"".join(field(i + 2, n) for i, n in enumerate(unpack("<4I", u)))
    cur = ref(63) + field(28, field(1, words))
    t = item["value"]
    if item["when"] == "text_is":
        op = 36
        text = ref(19) + field(6, t)

        def fn(n, count):
            return ref(16) + field(2, n) + field(3, count)

        one = ref(17) + field(4, 1.0, 1) + field(42, 1) + field(43, 3476778912330022912)
        tokens = [
            text,
            fn(77, 1),
            cur,
            fn(77, 1),
            ref(11),
            ref(34),
            text,
            cur,
            fn(296, 2),
            one,
            ref(11),
            ref(35),
            fn(62, 2),
        ]
        right = ref(3) + field(2, field(4, t))
        mode, code = 0, 2
    else:
        op, cmp, _ = TESTS[item["when"]]
        a, b = unpack("<QQ", decimal_bytes(precise(t)))
        tokens = [cur, ref(17) + field(4, t, 1) + field(42, a) + field(43, b), ref(cmp)]
        right = ref(1) + field(2, field(1, t, 1) + field(2, a) + field(3, b))
        mode, code = 1, 0
    expr = field(1, b"".join(field(1, x) for x in tokens))
    styles = field(2, ref(cid)) + field(3, ref(pid))
    left = (
        ref(4)
        + field(4, ref(0) + field(2, 0) + field(3, pair) + b"".join(field(k, 0) for k in range(4, 8)))
        + field(8, 0)
        + field(9, 0)
    )
    old = (
        field(1, expr)
        + field(2, op)
        + field(3, 0)
        + field(4, 0)
        + field(5, mode)
        + field(6, 2**64 - 1)
        + field(7, code)
    )
    modern = (
        ref(op)
        + field(2, 0)
        + field(3, 0)
        + field(4, left)
        + field(5, right)
        + field(6, ref(0))
        + field(7, expr)
        + field(8, 1)
    )
    return field(1, old) + styles, field(1, modern) + styles


def group(model, rules, pairs):
    order = [_entry(model, r, *p) for p, r in zip(pairs, rules, strict=True)]
    return Message(
        ref(len(order))
        + b"".join(field(2, p) for p, q in order)
        + field(3, b"".join(field(1, q) for p, q in order))
    )


def styles(rule, name=b""):
    x = paint(rule["color"])
    y = paint(rule["fill"])
    rules = {n: 1 for k, n in EMPHASIS.items() if rule.get(k)}
    count = 2 + len(rules)
    rules.update({7: x, 29: x, 46: field(1, x)})
    data = b"".join(field(k, v) for k, v in sorted(rules.items()))
    return (
        Message(field(1, b"") + field(10, 1) + field(11, field(1, field(1, y)))),
        Message(field(1, name) + field(10, count) + field(11, data) + field(12, b"")),
    )


def decode(current, model, rid):
    from .styles import rgb

    r = current(rid)
    require(r and r.kind == 6010 and len(r.payloads) == 1, "unknown highlighting record")
    m = r.body
    pairs = []
    rules = []
    for sub in map(Message, m.sub(3).all(1)):
        f = sub.sub(1)
        kind = NAMES[f.get(1)]
        value = f.sub(5, 2).string(4) if kind == "text_is" else scalar(f.sub(5, 2).get(1))
        c, p = current(sub.rid(2)), current(sub.rid(3))
        require(
            c and p and c.kind == 6004 and p.kind == 2022 and len(c.payloads) == len(p.payloads) == 1,
            "unknown highlight style types",
        )
        a, b = c.body, p.body
        ca = rgb(a.sub(11, 1, 1))
        cb = rgb(b.sub(11, 7))
        rule = dict(
            when=kind,
            value=value,
            fill=ca,
            color=cb,
            **{k: True for k, n in EMPHASIS.items() if b.sub(11).get(n) == 1},
        )
        name = b.get(1)
        require(
            name in (b"", field(1, "Custom Style"))
            and tuple(map(bytes, styles(rule, name))) == (bytes(a), bytes(b)),
            "use Numbers for an unfamiliar highlight style",
        )
        pairs.append((c.oid, p.oid))
        rules.append(rule)
    rules = validate(rules)
    require(bytes(group(model, rules, pairs)) == bytes(m), "unrecognized predicate or shadow formula")
    return rules, pairs


def lookup(d, model):
    """An unfamiliar expression stays opaque. Never evaluate file-provided tokens."""
    tab = model.sub(4).rid(18)
    if not tab:
        return {}
    result = {}
    for item in map(Message, d.body(tab, 6005).all(3)):
        rid = item.rid(4)
        try:
            rules, _ = decode(d.objects.get, model, rid)
            result[item.get(1)] = rules
        except (ValueError, TypeError, KeyError, AttributeError, ArithmeticError):
            o = d.objects.get(rid)
            note = {"unmodeled": True, "id": rid}
            if o:
                note["sha256"] = sha256(o.encode()).hexdigest()
                if o.kind == 6010:
                    note["predicate_codes"] = [
                        x.sub(1).get(1)
                        for x in map(Message, o.body.sub(3).all(1))
                        if isinstance(x.sub(1).get(1), int)
                    ]
            result[item.get(1)] = note
    return result


def describe(raw, lookup, item):
    from .cell_formats import unpack as parts

    if len(raw) < 12 or raw[0] != 5 or not (raw[8] & 128 or raw[9] & 1):
        return
    try:
        p = parts(raw)
        entry = lookup[get_slot(p, 7)]
        cached = get_slot(p, 8)
        report = {"rules": entry, "applied_rule": None if cached == NOMATCH else cached + 1}
        item["highlighting"] = report
        if isinstance(entry, list):
            report["cache_consistent"] = winner(entry, item) == cached
    except (TypeError, ValueError, KeyError, ArithmeticError):
        item.setdefault("highlighting", {"unmodeled": True})["verify_in_numbers"] = True


def proto(kind, body, extra=None):
    from .graph import record

    r = record(kind, body, 1)
    if extra is not None:
        r = r.changed(body, info=r.infos[0].put(4, extra))
    return r


def install(tx, t, model, groups, values, programs):
    """Encode the compatibility and modern predicates, style links and formula owner."""
    from . import calculation
    from .cells import literal
    from .formulas import from_cf, from_pair

    require(type(groups) is dict and 1 <= len(groups) <= 30, "use a map of ranges to ordered rules")
    tab = model.sub(4).rid(18)
    m = tx.body(tab, 6005)
    require(m.raw == ref(9) + field(2, 1) and not tx.refs(tab), "existing highlighting catalog")
    refs = []
    entries = []
    flags = {}
    for index, (name, data) in enumerate(groups.items(), 1):
        ordered = validate(data)
        positions = rectangle(name, (t.rows, t.cols))
        require(not flags.keys() & set(positions), "use ordered rules instead of overlapping ranges")
        for i, j in positions:
            require(t.hr <= i < t.rows - t.fr and j >= t.hc, "highlight body cells only")
            is_formula = (i, j) in programs
            typ, x = literal(values[i][j], formula_result=is_formula)
            # Only the provisional style is selected here. The TSCE owner below depends on
            # the cell itself, so Numbers reevaluates its predicate after every recalculation.
            cache = winner(ordered, dict(kind={2: "number", 3: "text"}.get(typ), value=x, cached=is_formula))
            flags[i, j] = (index, cache)
        pairs = []
        for item in ordered:
            cell, paragraph = styles(item)
            cid = tx.insert(6004, cell, tab, proto=proto(6004, cell))
            hdr = field(1, field(1, b"\x0b\x2e")) + field(2, 3) + field(3, 1)
            pid = tx.insert(2022, paragraph, tab, proto=proto(2022, paragraph, hdr))
            pairs.append((cid, pid))
        hdr = (
            field(1, field(1, b"\x03"))
            + field(2, 3)
            + field(3, 0)
            + field(4, b"".join(uvar(k) for pair in pairs for k in pair))
        )
        body = group(model, ordered, pairs)
        rid = tx.insert(
            6010, body, tab, proto=proto(6010, body, hdr), refs=[x for c, p in pairs for x in (p, c)]
        )
        refs.append(rid)
        entries.append(ref(index) + field(2, len(positions)) + field(4, ref(rid)))
    tx.update(tab, m.put(2, len(groups) + 1).replace(3, entries), refs=refs)
    root = calculation.one(
        (
            r.oid
            for r in tx.d.of_kind(4008)
            if r.body.get(3) == 3 and from_pair(r.body.sub(1)) == from_cf(model.sub(39))
        ),
        "conditional style owner",
    )
    target = calculation.roots(tx.d)[t.uid]
    require(
        tx.body(root).get(12) == tx.body(target).get(1) and not tx.body(root).sub(4).raw,
        "unexpected rule owner",
    )
    owner_id = tx.body(target).get(2)
    nodes = [
        ref(j) + field(2, i) + field(6, field(3, i) + field(4, j) + field(5, owner_id))
        for i, j in sorted(flags)
    ]
    calculation.set_nodes(tx, root, nodes)
    return flags
