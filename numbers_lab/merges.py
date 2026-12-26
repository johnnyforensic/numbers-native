"""Fresh table merges are owner formulas with range edges, never a destructive combine."""

from . import calculation, cells
from .cell_formats import rectangle
from .formulas import cf_uuid, from_cf, from_pair
from .util import require
from .wire import Message as M
from .wire import field as f
from .wire import ref


def absolute_range(uid, first, last):
    def span(a, b):
        return ref(a) + (f(2, b) if a != b else b"")

    box = f(3, span(first[1], last[1])) + f(4, span(first[0], last[0])) + f(5, 1)
    return ref(67) + f(28, f(1, cf_uuid(uid))) + f(33, b"".join(f(i, 1) for i in range(1, 5))) + f(40, box)


def install(tx, contexts, specs, models, programs, owners):
    edges = []
    covered = set()
    for t in contexts:
        spec = specs[t.uid]
        if "merges" not in spec:
            continue
        labels = spec["merges"]
        require(type(labels) is list and 0 < len(labels) <= 128, "use one to 128 merge rectangles")
        model = tx.body(models[t.uid], 6001)
        owner_uid = from_cf(model.sub(47, 1))
        root = calculation.one(
            (
                r.oid
                for r in tx.d.of_kind(4008)
                if r.body.get(3) == 5 and from_pair(r.body.sub(1)) == owner_uid
            ),
            "merge owner",
        )
        target = tx.body(owners[t.uid])
        source = tx.body(root)
        require(
            source.get(12) == target.get(1) and not source.sub(4).raw and not model.sub(47, 2).all(3),
            "unexpected merge owner",
        )
        rules = []
        nodes = []
        ranges = []
        links = []
        points = []
        seen = set()
        active = set()
        for k in ("formats", "styles", "controls", "highlights"):
            active.update(cells.expand(spec.get(k, {}), (t.rows, t.cols)))
        for seq, label in enumerate(labels):
            locs = rectangle(label, (t.rows, t.cols))
            first, last = locs[0], locs[-1]
            require(len(locs) > 1 and not seen.intersection(locs), "overlapping or single-cell merge")
            require(
                first[0] >= t.hr and first[1] >= t.hc and last[0] < t.rows - t.fr,
                "merge within the table body",
            )
            require(
                type(spec["rows"][first[0]][first[1]]) is str or spec["rows"][first[0]][first[1]] is None,
                "use a text or blank top-left cell",
            )
            require(
                all(spec["rows"][i][j] is None and (i, j) not in active for i, j in locs[1:]),
                "merge would hide data, styles or settings",
            )
            seen.update(locs)
            covered.update((t.uid, pos) for pos in locs[1:])
            tokens = f(1, absolute_range(t.uid, first, last)) + f(1, ref(16) + f(2, 168) + f(3, 1))
            rules.append(ref(seq) + f(2, f(1, tokens)))
            nodes.append(ref(seq) + f(2, 0) + f(6, b""))
            x, y = calculation.range_record(0, seq, target.get(2), (*first, *last))
            ranges.append(x)
            links.append(y)
            points.append((0, seq))
        tx.update(models[t.uid], model.within((47, 2), lambda m: m.put(2, len(rules)).replace(3, rules)))
        mapping = f(1, f(1, target.get(1)) + f(2, calculation.coord_set(points)))
        calculation.set_nodes(tx, root, nodes, ranges, {target.get(2): links}, M(mapping))
        edges.append((t.uid, source.get(2), points))
    if covered:
        for group in programs.values():
            for tree in group.values():
                require(
                    all(p not in covered for p in tree.coordinates()),
                    "a formula refers to a covered merge cell",
                )
    return edges
