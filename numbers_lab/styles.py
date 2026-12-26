"""Sparse table style overrides. Shared parent objects remain untouched."""

from .graph import add
from .util import enum, fields, flag, num, paint, require
from .wire import Message as M
from .wire import field as f
from .wire import ref, scalar

CHAR = {"bold": 1, "italic": 2, "underline": 11, "strike": 12}
ALIGN = ("left", "right", "center", "justify", "natural")
VERT = ("top", "middle", "bottom")


def rgb(m):
    if m.get(1) != 1:
        return None
    try:
        return "#" + "".join(f"{round(255 * scalar(m.get(i))):02X}" for i in (3, 4, 5))
    except (ValueError, TypeError, ArithmeticError):
        return None


def style_body(s, bit, parent, sheet):
    fields(s, {"fill", "wrap", "vertical", "inset", "size", "color", "align", *CHAR})
    require(bool(s), "empty style")
    head = f(3, ref(parent)) + f(4, 1) + f(5, ref(sheet))
    props = {}
    para = {}
    if bit == 5:
        if "fill" in s:
            props[1] = f(1, paint(s["fill"]))
        if "wrap" in s:
            props[3] = int(flag(s["wrap"]))
        if "vertical" in s:
            props[8] = VERT.index(enum(s["vertical"], VERT))
        if "inset" in s:
            props[9] = b"".join(f(i, num(s["inset"], 0, 36), 5) for i in range(1, 5))
    else:
        for name, k in CHAR.items():
            if name in s:
                props[k] = int(flag(s[name]))
        if "size" in s:
            props[3] = num(s["size"], 6, 96)
        if "color" in s:
            props[7] = paint(s["color"])
            props[46] = f(1, props[7])
        if "align" in s:
            para[1] = ALIGN.index(enum(s["align"], ALIGN))
    n = len(props) + len(para) - int(46 in props)
    if not n:
        return None
    body = (
        f(1, head)
        + f(10, n)
        + f(11, b"".join(f(k, v, 5 if bit == 6 and k == 3 else None) for k, v in sorted(props.items())))
    )
    if bit == 6:
        body += f(12, b"".join(f(k, v) for k, v in para.items()))
    return M(body)


def add_style(tx, parent, kind, body):
    sheet = tx.body(1).rid(4)
    proto = tx.get(parent)
    require(proto.kind == kind and proto.body.sub(1).rid(5) == sheet, "unrecognized style parent")
    from .wire import Record

    plain = Record(proto.header.replace(2, [proto.infos[0].replace(4, [])]), (proto.payloads[0],))
    oid = tx.insert(kind, body, sheet, proto=plain, refs=[parent], assign_uuid=True)
    m = tx.body(sheet, 401)
    groups = []
    found = False
    for child in map(M, m.all(5)):
        if child.rid(1) == parent:
            child = add(child, 2, ref(oid))
            found = True
        groups.append(child)
    if not found:
        groups.append(f(1, ref(parent)) + f(2, ref(oid)))
    tx.update(sheet, add(m, 1, ref(oid)).replace(5, groups))
    return oid


def style_slots(tx, model, pos, s, pool, used):
    i, j = pos
    role = (
        1
        if i < model.get(9, 0)
        else 3
        if i >= model.get(6) - model.get(11, 0)
        else 2
        if j < model.get(10, 0)
        else 0
    )
    slots = {}
    for bit, tag, kind in ((5, 18, 6004), (6, 24, 2022)):
        parent = model.rid(tag + role)
        m = style_body(s, bit, parent, tx.body(1).rid(4))
        if m is None:
            continue
        if m.raw not in used:
            used[m.raw] = add_style(tx, parent, kind, m)
        slots[bit] = pool.intern(ref(used[m.raw]))
    return slots


def describe(d, ids):
    result = {}
    for oid in ids:
        if oid not in d.objects:
            continue
        r = d.objects[oid]
        m = r.body
        props = m.sub(11)
        if r.kind == 6004:
            if props.get(1):
                result["fill"] = rgb(props.sub(1, 1))
            if props.get(3) is not None:
                result["wrap"] = bool(props.get(3))
            if props.get(8) in range(3):
                result["vertical"] = VERT[props.get(8)]
            if props.get(9):
                result["inset"] = scalar(props.sub(9).get(1))
        elif r.kind == 2022:
            for name, k in CHAR.items():
                if props.get(k) is not None:
                    result[name] = bool(props.get(k))
            if props.get(3) is not None:
                result["size"] = scalar(props.get(3))
            if props.get(7):
                result["color"] = rgb(props.sub(7))
            if m.sub(12).get(1) in range(5):
                result["align"] = ALIGN[m.sub(12).get(1)]
    return result


def inherited(d, ids):
    """Resolve same-class style parents in order. Keep sparse overrides separately."""
    ancestors = []
    for oid in ids:
        if oid not in d.objects:
            continue
        seen = {oid}
        chain = []
        kind = d.objects[oid].kind
        if kind not in (6004, 2022):
            continue
        while True:
            parent = d.body(oid).sub(1).rid(3)
            if parent is None:
                break
            if (
                parent in seen
                or len(chain) >= 40
                or parent not in d.objects
                or d.objects[parent].kind != kind
            ):
                return {}
            seen.add(parent)
            chain.append(parent)
            oid = parent
        ancestors.extend(reversed(chain))
    return describe(d, ancestors)
