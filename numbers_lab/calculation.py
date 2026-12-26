"""Native dependency graph and invalidation, separate from the expression bytes."""

from __future__ import annotations

from collections import defaultdict

from .formulas import cf_uuid, dependencies, from_pair
from .grid import coordinates, index_all, members
from .util import require
from .wire import Message as M
from .wire import field as f
from .wire import ref


def one(values, name):
    items = list(values)
    require(len(items) == 1, "expected one " + name)
    return items[0]


def anchor(d):
    return one(d.of_kind(4000), "calculation engine").oid


def roots(d):
    result = {}
    for r in d.of_kind(4008):
        m = r.body
        if m.get(3) == 1 and m.rid(11):
            uid = from_pair(m.sub(1))
            require(uid not in result, "duplicate owner identity")
            result[uid] = r.oid
    return result


def intervals(integers):
    values = sorted(set(integers))
    i = 0
    while i < len(values):
        start = end = values[i]
        i += 1
        while i < len(values) and values[i] == end + 1:
            end = values[i]
            i += 1
        yield ref(start) + (f(2, end) if end != start else b"")


def coord_set(points):
    cols = defaultdict(set)
    for row, col in points:
        cols[col].add(row)
    return M().replace(
        1, [ref(c) + f(2, M().replace(1, intervals(rows))) for c, rows in sorted(cols.items())]
    )


def owner_set(mapping):
    return M().replace(
        1, [ref(n) + f(2, coord_set(values)) for n, values in sorted(mapping.items()) if values]
    )


def pending_points(m, known):
    """Only accept our canonical cell set. An extra flag or range needs native handling."""
    if not m.raw:
        return {}
    prior = defaultdict(set)
    remaining = sum(map(len, known.values()))
    for owner in map(M, m.sub(2).all(1)):
        index = owner.get(1)
        require(index in known, "unknown pending owner")
        for col in map(M, owner.sub(2).all(1)):
            for span in map(M, col.sub(2).all(1)):
                start = span.get(1)
                end = span.get(2, start)
                require(
                    type(start) is type(end) is int
                    and 0 <= start <= end < 1_000_000
                    and end - start < remaining,
                    "unknown pending range",
                )
                remaining -= end - start + 1
                prior[index].update((r, col.get(1)) for r in range(start, end + 1))
        require(prior[index] <= known[index], "unrecognized pending formula cells")
    require(m.raw == M().put(2, owner_set(prior)).raw, "unrecognized calculation state. Use Numbers first")
    return prior


def invalidate(tx, by_owner, *, reset=False):
    """Ask the app to recompute all targeted formulas, dropping only proven obsolete coordinates."""
    oid = tx.body(anchor(tx.d)).rid(15)
    m = tx.body(oid, 4011)
    if m.raw:
        known = {}
        for owner in roots(tx.d).values():
            original = tx.d.body(owner, 4008)
            known[original.get(2)] = {(v.get(2), v.get(1)) for v in map(M, original.sub(4).all(1))}
        prior = pending_points(m, known)
    else:
        prior = {}
    target = defaultdict(set)
    if not reset:
        target.update(prior)
    for key, points in by_owner.items():
        target[key].update(points)
    tx.update(oid, M().put(2, owner_set(target)) if any(target.values()) else M())


def range_record(row, col, owner, rect):
    a, b, i, j = rect
    flags = ref(owner) + f(2, ref(b) + f(2, a) + f(3, j) + f(4, i))
    spec = ref(row) + f(2, col) + f(4, flags)
    region = f(1, f(2, b) + f(3, a))
    extent = (ref(j - b + 1) if j > b else b"") + (f(2, i - a + 1) if i > a else b"")
    link = f(1, f(2, col) + f(3, row)) + f(2, region + f(2, extent))
    return spec, link


def bucketed(nodes):
    groups = defaultdict(list)
    for raw in nodes:
        node = M(raw)
        groups[(node.get(1) // 32 * 32, node.get(2) // 128 * 128)].append(raw)
    return groups


def set_nodes(tx, oid, nodes, specs=(), links=None, uuidmap=None):
    """Synchronize expanded and tiled maps, keeping compatible empty buckets."""
    root = tx.body(oid, 4008)
    owner = root.get(2)
    groups = bucketed(nodes)
    old = root.sub(13).refs(1)
    buckets = []
    require(set(tx.refs(oid)) == set(old + root.sub(15).refs(1)), "unknown calculation children")
    for i in old:
        body = tx.body(i, 4009)
        require(body.get(1) == owner and not tx.refs(i), "unknown cell bucket")
        key = body.get(2), body.get(3)
        tx.update(i, body.replace(4, groups.pop(key, [])))
        buckets.append(i)
    for (col, row), values in sorted(groups.items()):
        m = M(ref(owner) + f(2, col) + f(3, row)).replace(4, values)
        buckets.append(tx.insert(4009, m, oid))
    prior = root.sub(15).refs(1)
    if links is None:
        links = {}
    rids = []
    for i in prior:
        body = tx.body(i, 4010)
        require(not tx.refs(i), "unknown range map children")
        tid = body.get(1)
        tx.update(i, body.replace(2, links.pop(tid, [])))
        rids.append(i)
    for target, values in sorted(links.items()):
        rids.append(tx.insert(4010, M(ref(target)).replace(2, values), oid))
    root = root.put(4, M().replace(1, nodes)).put(5, M().replace(2, specs))
    root = root.put(13, M().replace(1, map(ref, buckets))).put(15, M().replace(1, map(ref, rids)))
    if uuidmap is not None:
        root = root.put(14, uuidmap)
    tx.update(oid, root, refs=buckets + rids)


def headers(tx, contexts, grids, models, owners):
    """Rebuild header identities, normalized name fragments and fixed header links."""
    engine = tx.body(anchor(tx.d))
    mid = engine.rid(14)
    mgr = tx.body(mid, 6366)
    labels = one(mgr.refs(4), "name fragment table")
    tid = tx.body(engine.rid(3), 4003).rid(1)
    store = tx.body(tid, 4004)
    dep = one(
        (r.oid for r in tx.d.of_kind(4008) if r.body.get(3) == 7 and r.body.get(1) == mgr.get(2)),
        "named reference owner",
    )
    by_uid = {from_pair(m.sub(1)): m for m in map(M, mgr.all(3))}
    require(len(by_uid) == len(contexts), "hidden table in name index")
    names = []
    entries = []
    links = []
    nodes = []
    for t in contexts:
        m = tx.body(models[t.uid], 6001)
        root = tx.body(owners[t.uid], 4008)
        axis = tx.body(m.rid(46), 6267)
        row_ids, col_ids = members(axis, t.hr, t.hc)
        x = by_uid[t.uid].replace(5, row_ids).replace(6, col_ids)
        names.append(x)
        entries.append((axis, x, grids[t.uid], t.hc, t.hr))
        for row, col in coordinates(t.rows, t.cols, t.hc, t.hr):
            seq = len(links)
            token = (
                ref(36)
                + f(26, ref(2 * col) + f(2, 1))
                + f(27, ref(2 * row) + f(2, 1))
                + f(28, f(1, cf_uuid(t.uid)))
            )
            links.append(f(1, f(1, token)) + f(2, seq))
            nodes.append(ref(seq) + f(2, 0) + f(6, f(3, row) + f(4, col) + f(5, root.get(2))))
    lookup = index_all(entries)
    if lookup is None:
        tx.drop.add(labels)
        mgr = mgr.replace(4, [])
        extra = []
    else:
        tx.update(labels, lookup)
        extra = [labels]
    tx.update(mid, mgr.replace(3, names), refs=extra)
    tx.update(tid, store.replace(3, links))
    set_nodes(tx, dep, nodes)


def spanning(tree):
    for node in tree.walk():
        if node.tag not in ("row", "column"):
            continue
        t, a, _, b, _ = node.v
        i = int(node.tag == "column")
        yield 8 - i, t.uid, a[i], b[i]


def set_spans(tx, oid, trees, ids):
    m = tx.body(oid, 4008)
    for tag in (7, 8):
        links = []
        for (row, col), tree in sorted(trees.items(), reverse=True):
            groups = defaultdict(set)
            for axis, uid, a, b in spanning(tree):
                if axis == tag:
                    groups[ids[uid]].add((a, b))
            if not groups:
                continue
            item = M(f(1, f(2, col) + f(3, row)))
            for owner, extents in sorted(groups.items()):
                ranges = []
                for a, b in sorted(extents):
                    if not ranges or a > ranges[-1][1] + 1:
                        ranges.append([a, b])
                    else:
                        ranges[-1][1] = max(ranges[-1][1], b)
                encoded = [ref(a) + (f(2, b) if a != b else b"") for a, b in ranges]
                context = M(ref(owner) + f(2, 0)).replace(3, encoded)
                item = item.replace(2, [*item.all(2), context])
            links.append(item)
        if links or m.sub(tag).all(1):
            m = m.within((tag,), lambda x: x.replace(1, links))
    tx.update(oid, m)


def structures(t, trees, owner_ids, pairs):
    local = []
    specs = []
    links = defaultdict(list)
    external = defaultdict(set)
    for (r, c), tree in sorted(trees.items()):
        points, rects, conditional = dependencies(tree, t)
        own = [(row, col) for uid, row, col in points if uid == t.uid]
        others = sorted(
            [(owner_ids[uid], row, col) for uid, row, col in points if uid != t.uid],
            key=lambda x: (x[0], x[2], x[1]),
        )
        edges = M().replace(1, [row for row, col in own]).replace(2, [col for row, col in own])
        for tag, axis in ((3, 1), (4, 2), (5, 0)):
            edges = edges.replace(tag, [p[axis] for p in others])
        local.append(ref(c) + f(2, r) + (f(5, 1) if conditional else b"") + f(6, edges))
        for uid, *rect in rects:
            target = owner_ids[uid]
            a, b = range_record(r, c, target, rect)
            specs.append(a)
            links[target].append(b)
        for _, uid, *_ in spanning(tree):
            if uid != t.uid:
                external[uid].add((r, c))
        for uid, *_ in points + rects:
            if uid != t.uid:
                external[uid].add((r, c))
    uuidmap = M().replace(
        1, [f(1, pairs[k]) + f(2, coord_set(points)) for k, points in sorted(external.items())]
    )
    return local, specs, links, uuidmap, external


def install(tx, contexts, programs, owner_map, *, reset=False, extra=None):
    eid = anchor(tx.d)
    engine = tx.body(eid)
    ids = {u: tx.body(oid).get(2) for u, oid in owner_map.items()}
    pairs = {u: tx.body(oid).get(1) for u, oid in owner_map.items()}
    require(not engine.sub(7).raw or reset, "unexpected cross-table edges in seed")
    referents = defaultdict(dict)
    if extra:
        for uid, oid, points in extra:
            referents[uid][oid] = points
    pending = {}
    for t in contexts:
        trees = programs.get(t.uid, {})
        oid = owner_map[t.uid]
        if not trees and not reset:
            continue
        local, specs, links, uidmap, external = structures(t, trees, ids, pairs)
        set_nodes(tx, oid, local, specs, links, uidmap)
        set_spans(tx, oid, trees, ids)
        for k, points in external.items():
            referents[k][ids[t.uid]] = points
        pending[ids[t.uid]] = list(trees)
    global_refs = M().replace(
        1, [f(1, pairs[k]) + f(3, owner_set(points)) for k, points in sorted(referents.items())]
    )
    engine = engine.put(7, global_refs)
    count = sum(len(tx.body(i, 4008).sub(4).all(1)) for i in engine.sub(2).refs(6))
    tx.update(eid, engine.within((2,), lambda x: x.put(5, count)))
    invalidate(tx, pending, reset=reset)
