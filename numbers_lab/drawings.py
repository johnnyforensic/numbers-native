"""Drawing placement and sheet outline links shared by synthetic native objects."""

from . import calculation, graph
from .util import num, require
from .wire import Message as M
from .wire import field as f
from .wire import ref


def point(x, y):
    return f(1, x, 5) + f(2, y, 5)


def box(value, minimum=(10, 10)):
    require(type(value) is list and len(value) == 4, "use [left, top, width, height] in points")
    x, y, w, h = [num(n, 0, 100000) for n in value]
    require(
        w >= minimum[0] and h >= minimum[1] and x + w <= 100000 and y + h <= 100000,
        "invalid drawing dimensions",
    )
    return x, y, w, h


def reserve(used, coords, margin=(0, 0, 0, 0)):
    x, y, w, h = coords
    x1, y1, x2, y2 = x - margin[0], y - margin[1], x + w + margin[2], y + h + margin[3]
    require(x1 >= 0 and y1 >= 0, "leave room at top and left for drawing labels")
    require(
        all(x1 >= right or y1 >= bottom or x2 <= left or y2 <= top for left, top, right, bottom in used),
        "overlap between sheet objects",
    )
    used.append((x1, y1, x2, y2))


def table_frames(sheet, contexts, specs, spots):
    used = []
    for ctx in contexts:
        if ctx.sheet != sheet:
            continue
        t = specs[ctx.uid]
        left, top = spots[ctx.uid]
        used.append(
            (
                left,
                top,
                left + sum(t["_widths"]),
                top + sum(t["_heights"]) + (29 if t.get("show_title", True) else 0),
            )
        )
    return used


def geometry(tx, donor, draw, parent, coords, component, mapping):
    x, y, w, h = coords
    draw = draw.within((1,), lambda b: b.put(1, point(x, y)).put(2, point(w, h))).put(2, ref(parent))
    for k in (10, 11):
        old = draw.rid(k)
        r = donor.objects[old]
        require(r.kind == 3097 and not r.body.fields and old not in mapping, "unexpected drawing metadata")
        mapping[old] = tx.insert(3097, M(), component, proto=r, assign_uuid=True)
        draw = draw.put(k, ref(mapping[old]))
    return draw


def references(tx, donor, proto, mapping):
    known = []
    for old in proto.infos[0].packed(5):
        if old in mapping:
            known.append(mapping[old])
        else:
            require(
                old in tx.d.objects
                and old in donor.objects
                and tx.d.objects[old].kind == donor.objects[old].kind,
                "style reference does not match this local seed",
            )
            known.append(old)
    return known


def attach(tx, sid, oid):
    """Give the sheet and its sidebar node matching children. Do not touch view state."""
    require(tx.created, "attach objects only to a new workbook")
    tree = tx.body(1).rid(5)
    branch = calculation.one(
        (b for b in tx.body(tree, 205).refs(2) if tx.body(b, 205).rid(3) == sid), "outline branch"
    )
    item = tx.body(branch, 205)
    proto = tx.get(item.refs(2)[0])
    require(proto.kind == 205, "unrecognized sidebar item")
    child = tx.insert(205, M(f(3, ref(oid))), 1, proto=proto, refs=[oid])
    tx.update(branch, graph.add(item, 2, ref(child)), refs=[*item.refs(2), child, sid])
    parent = tx.body(sid, 2)
    tx.update(sid, graph.add(parent, 2, ref(oid)), refs=[*tx.refs(sid), oid])


def object_container(tx, donor):
    """Install a local, empty ObjectContainer before adding override style records."""
    path = "Index/ObjectContainer.iwa"
    if 61 in tx.location:
        require(
            61 in tx.changed and tx.location[61] == path and tx.get(61).kind == 11008, "unexpected container"
        )
        return
    part = calculation.one(
        (s for s in map(M, donor.body(2, 11006).all(3)) if s.get(1) == 61), "control container"
    )
    require(
        tx.created
        and path not in tx.d.components
        and 61 not in tx.parts
        and not part.all(6)
        and donor.location[61] == path
        and not donor.objects[61].infos[0].packed(5),
        "unsupported container",
    )
    tx.parts[61] = part.replace(11, [])
    tx.location[61] = path
    tx.changed[61] = graph.changed(donor.objects[61], donor.body(61, 11008).replace(2, []), refs=[])
    tx.new[path].append(61)
