"""Move an ordinary body row or column of a simple Numbers file before native finalization.

Read and relocate physical cell buffers, identifiers and formula references together.
Abort a move that would split a range. Do not interpret the result as a sort.
"""

from __future__ import annotations

from collections import defaultdict
from dataclasses import replace

from . import calculation as ca
from . import cell_formats as fmt
from . import cells, edit, grid, read, seed_setup
from . import formulas as fm
from .archive import Document
from .check import structural
from .graph import Transaction
from .snapshot import fingerprint
from .util import enum, fields, num, require, string
from .wire import Message as M


def permutation(n, start, finish):
    require(0 <= start < n and 0 <= finish < n and start != finish, "invalid or empty move")
    order = list(range(n))
    order.insert(finish, order.pop(start))
    return tuple(order.index(i) for i in range(n))


def relocate(pos, axis, dest):
    point = list(pos)
    point[axis] = dest[point[axis]]
    return tuple(point)


def update_reference(tree, target, axis, dest):
    if tree.tag in ("row", "column", "ref"):
        t, a, p, b, q = tree.v
        if t.uid != target.uid:
            return tree
        if tree.tag != "ref" and int(tree.tag == "column") != axis:
            return tree
        if b is None:
            return replace(tree, v=(t, relocate(a, axis, dest), p, None, None))
        points = dest[a[axis] : b[axis] + 1]
        require(
            len(points) == max(points) - min(points) + 1, "move splits a range. Redesign the range in Numbers"
        )
        if p != q:
            require(
                points[0] == min(points) and points[-1] == max(points),
                "ambiguous multi-axis anchors after move",
            )
        left, right = list(a), list(b)
        left[axis] = min(points)
        right[axis] = max(points)
        return replace(tree, v=(t, tuple(left), p, tuple(right), q))
    if tree.args:
        return replace(tree, args=tuple(update_reference(x, target, axis, dest) for x in tree.args))
    return tree


def configuration(request, contexts, tables):
    keys = {"source_sha256", "sheet", "table", "axis", "from", "to", "label", "destination_label"}
    fields(request, keys, keys)
    t = ca.one(
        (x for x in contexts if x.sheet == request["sheet"] and x.name == request["table"]), "sheet and table"
    )
    axis = ("row", "column").index(enum(request["axis"], ("row", "column")))
    require(t.hr and t.hc, "need both header bands for label verification")
    n = (t.rows, t.cols)[axis]
    low, high = (t.hc, t.cols - 1) if axis else (t.hr, t.rows - t.fr - 1)

    def index(value):
        if axis:
            require(
                type(value) is str and value.isascii() and value.isalpha() and 1 <= len(value) <= 3,
                "use a column letter",
            )
            k = fm.parse_address(value + "1")[1]
        else:
            k = num(value, 1, t.rows, integer=True) - 1
        require(low <= k <= high, "only body positions can move")
        return k

    start = index(request["from"])
    finish = index(request["to"])
    by = read.values_by_address(tables[t.uid])
    for k, name in ((start, "label"), (finish, "destination_label")):
        cell = fm.address(t.hr - 1, k) if axis else fm.address(k, t.hc - 1)
        require(
            read.match_value(by.get(cell, {"kind": "blank"}), string(request[name])),
            "header label mismatch at " + cell,
        )
    return t, axis, permutation(n, start, finish)


def change_axis(tx, model, axis, dest):
    sid = model.rid(46)
    m = tx.body(sid, 6267)
    tag = 1 if axis else 4
    old = grid.axis(m, tag)
    require(len(old) == len(dest), "axis length changed")
    # The UUID list itself is sorted. Only the two permutations change.
    order = [dest[n] for n in m.packed(tag + 1)]
    reverse = [order.index(k) for k in range(len(order))]
    out = m.replace(tag + 1, order, 0).replace(tag + 2, reverse, 0)
    require(all(grid.axis(out, tag)[new] == old[i] for i, new in enumerate(dest)), "UUID movement mismatch")
    tx.update(sid, out)
    h = ca.one(model.sub(4).refs(2) if axis else model.sub(4, 1).refs(2), "axis bucket")
    bucket = tx.body(h, 6006)
    entries = list(map(M, bucket.all(2)))
    require(
        [e.get(1) for e in entries] == list(range(len(dest)))
        and all(not e.get(3) and all(f.n in (1, 2, 3, 4) for f in e.fields) for e in entries),
        "use a fully sized plain axis without hiding or overrides",
    )
    tx.update(h, bucket.replace(2, [entries[dest.index(j)].put(1, j) for j in range(len(dest))]))


def relocate_storage(editor, t, target, axis, dest, programs):
    # Reads the original tile once. A changed formula only gets a new pool index.
    output = []
    pool = None
    for i, (row, old) in sorted(editor.rows.items()):
        require(
            all(f.n in range(1, 9) for f in row.fields) and cells.packed_row(i, old, row).raw == row.raw,
            "extended or legacy rows cannot move",
        )
        moved = i if axis or t.uid != target.uid else dest[i]
        result = {}
        for j, raw in old.items():
            col = j if not axis or t.uid != target.uid else dest[j]
            slots = fmt.unpack(raw)
            require(
                raw[4] == 0
                and raw[1] in (0, 2, 3, 5, 6, 7, 10)
                and not set(slots) - {0, 1, 2, 3, 5, 6, 9, 12, 13, 14, 15, 16, 17, 18},
                "extended cell in movement region",
            )
            if 9 in slots:
                if pool is None:
                    pool = editor.pool(6)
                current = fmt.get_slot(slots, 9)
                wanted = fm.encode(programs[moved, col], t, (moved, col))
                if wanted != pool.values[current]:
                    pool.discard(current)
                    fmt.put_slot(slots, 9, pool.intern(wanted))
                    raw = fmt.pack_cell(raw[:8], slots)
            result[col] = raw
        output.append(cells.packed_row(moved, result, row))
    if pool is not None:
        pool.write()
    editor.tx.update(editor.tid, editor.tile.replace(5, sorted(output, key=lambda v: v.get(1))))


def _plain(cell):
    return {k: v for k, v in cell.items() if k not in ("formula", "address")}


def move(source, request, destination):
    require(type(request) is dict, "expected a movement specification")
    before = fingerprint(source)
    require(before["sha256"] == request.get("source_sha256"), "source fingerprint mismatch")
    with Document(source) as d:
        report = structural(d)
        require(
            not report["stored_errors"]
            and not report["opaque_cells"]
            and not d.body(1).sub(8).rid(5)
            and all(r.kind in seed_setup.KINDS | {4010} for r in d.objects.values()),
            "move only an unfinalized ordinary workbook from this writer. Use Numbers for other files",
        )
        tx = Transaction(d)
        require(before == tx.before, "source changed during opening")
        b = read.project(d)
        tabs = {t["uid"]: t for s in b["sheets"] for t in s["tables"]}
        require(
            not b["media"]
            and not b["custom_formats"]
            and not any(s["objects"] or s["hidden"] for s in b["sheets"])
            and not any(
                t["comment_entries"] or t["control_specs"] or t["highlight_specs"] for t in tabs.values()
            ),
            "requires plain, visible tables only",
        )
        cs = read.contexts(d)
        owners = ca.roots(d)
        t, axis, dest = configuration(request, cs, tabs)
        old = edit.editable_programs(tx, cs, tabs, owners)
        mapping = defaultdict(dict)
        grids = {}
        models = {}
        expected = {}
        changes = []
        for c in cs:
            u = c.uid
            tab = tabs[u]
            models[u] = tab["model_id"]
            grids[u] = [[None] * c.cols for _ in range(c.rows)]
            for cell in tab["cells"]:
                point = fm.parse_address(cell["address"])
                new = relocate(point, axis, dest) if u == t.uid else point
                expected[u, new] = cell
                if new[0] < c.hr or new[1] < c.hc:
                    require(
                        cell["kind"] in ("blank", "text") and "formula" not in cell,
                        "requires literal headers",
                    )
                    grids[u][new[0]][new[1]] = cell.get("value")
                if point in old[u]:
                    tree = update_reference(old[u][point], t, axis, dest)
                    mapping[u][new] = tree
                    if new != point or old[u][point] != tree:
                        changes.append(
                            dict(
                                sheet=c.sheet,
                                table=c.name,
                                old_cell=fm.address(*point),
                                cell=fm.address(*new),
                                old_expression=cell["formula"]["expression"],
                                expression="=" + tree.display(c),
                            )
                        )
        fm.validate_graph({(u, pos): tree for u, group in mapping.items() for pos, tree in group.items()})
        change_axis(tx, tx.body(models[t.uid], 6001), axis, dest)
        for c in cs:
            editor = edit.Editor(tx, c, tabs[c.uid])
            relocate_storage(editor, c, t, axis, dest, mapping[c.uid])
        ca.headers(tx, cs, grids, models, owners)
        ca.install(tx, cs, mapping, owners, reset=True)

        def guard(candidate):
            structural(candidate)
            book = read.project(candidate)
            actual = {
                (tab["uid"], fm.parse_address(cell["address"])): cell
                for s in book["sheets"]
                for tab in s["tables"]
                for cell in tab["cells"]
            }
            require(actual.keys() == expected.keys(), "relocated cell coordinates differ")
            by_uid = {c.uid: c for c in cs}
            for (u, pos), old_cell in expected.items():
                cell = actual[u, pos]
                require(_plain(cell) == _plain(old_cell), "cell data, style or formats changed during move")
                if "formula" in old_cell:
                    formula = cell["formula"]
                    require(
                        formula["canonical"]
                        and formula["expression"] == "=" + mapping[u][pos].display(by_uid[u]),
                        "moved formula differs at " + fm.address(*pos),
                    )

        result = tx.save(destination, guard)
        return dict(
            result,
            axis=request["axis"],
            label=request["label"],
            target=request["to"],
            formulas_affected=changes,
            cached_results_provisional=True,
            native_recalculation_required=any(mapping.values()),
            native_verified=False,
        )
