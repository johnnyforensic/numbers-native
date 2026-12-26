"""Measured v5 256-row storage units. Materialize only populated row blocks."""

from __future__ import annotations

from . import graph
from .util import require
from .wire import Message as M
from .wire import field as f
from .wire import ref

STRIDE = 256


def directory(tx, mid):
    """Return the exact native tile order for an ordinary, unsegmented table."""
    model = tx.body(mid, 6001)
    store = model.sub(4, 3)
    count = (model.get(6) + STRIDE - 1) // STRIDE
    entries = {}
    require(
        store.get(2) == STRIDE and [x.n for x in store.fields] == [1] * len(store.all(1)) + [2],
        "unrecognized tile directory or storage stride",
    )
    for raw in store.all(1):
        entry = M(raw)
        i = entry.get(1)
        oid = entry.rid(2)
        require(
            type(i) is int and 0 <= i < count and i not in entries and raw == ref(i) + f(2, ref(oid)),
            "unexpected tile entry",
        )
        body = tx.body(oid, 6002)
        require(
            all(body.get(k) == 0 for k in (1, 2, 3))
            and body.get(6) == 5
            and body.get(7) == 1
            and not body.get(8)
            and body.get(4) == len(body.all(5))
            and not tx.refs(oid)
            and all(x.n in range(1, 9) for x in body.fields),
            "unrecognized v5 tile layout",
        )
        entries[i] = oid
    ids = list(entries.values())
    require(
        0 in entries
        and list(entries) == sorted(entries)
        and len(ids) == len(set(ids))
        and tx.refs(mid)[: len(ids)] == ids
        and not set(tx.refs(mid)[len(ids) :]).intersection(ids),
        "unsupported tile order or model references",
    )
    return entries


def allocate(tx, origin, rows):
    """Create an independent IWA component with its own top-level 6002 ID."""
    proto = tx.get(origin)
    part = tx.parts.get(origin)
    require(
        part is not None
        and part.string(2) == "Tables/Tile"
        and [x.n for x in part.fields] in ([1, 2, 4, 5, 10, 12], [1, 2, 3, 4, 5, 10, 12])
        and part.get(10) == 0
        and not proto.infos[0].packed(6)
        and len(proto.payloads) == 1
        and proto.kind == 6002,
        "unsupported tile component",
    )
    generation = tx.meta.get(8)
    require(type(generation) is int and part.get(12) <= generation, "unknown package generation")
    oid = tx.alloc()
    location = f"Tables/Tile-{oid}"
    name = "Index/" + location + ".iwa"
    require(
        oid not in tx.parts and oid not in tx.location and name not in tx.d.source and name not in tx.new,
        "duplicate tile identity or path",
    )
    body = M(
        ref(0) + f(2, 0) + f(3, 0) + f(4, len(rows)) + b"".join(f(5, r) for r in rows) + f(6, 5) + f(7, 1)
    )
    tx.parts[oid] = M(
        ref(oid)
        + f(2, "Tables/Tile")
        + f(3, location)
        + f(4, part.get(4))
        + f(5, part.get(5))
        + f(10, 0)
        + f(12, generation)
    )
    tx.location[oid] = name
    tx.new[name].append(oid)
    tx.changed[oid] = graph.changed(proto, body, refs=[], data=[], oid=oid)
    return oid


def publish(tx, mid, groups):
    """Replace the affected groups, keeping untouched tiles byte-exact."""
    directory_before = directory(tx, mid)
    ids = directory_before.copy()
    model = tx.body(mid, 6001)
    nr = model.get(6)
    for i, rows in sorted(groups.items()):
        offsets = [row.get(1) for row in rows]
        require(
            0 <= i * STRIDE < nr
            and offsets == sorted(set(offsets))
            and all(0 <= n < STRIDE and n + i * STRIDE < nr for n in offsets),
            "invalid row in output tile",
        )
        if i in ids:
            oid = ids[i]
            tx.update(oid, tx.body(oid, 6002).put(4, len(rows)).replace(5, rows))
        else:
            require(rows, "skip unused blocks between populated tiles")
            ids[i] = allocate(tx, ids[0], rows)
    if ids != directory_before:
        ids = dict(sorted(ids.items()))
        entries = [ref(i) + f(2, ref(oid)) for i, oid in ids.items()]
        refs = list(ids.values()) + tx.refs(mid)[len(directory_before) :]
        tx.update(mid, model.within((4, 3), lambda d: d.replace(1, entries)), refs=refs)
        require(directory(tx, mid) == ids, "tile registration changed")
    return ids
