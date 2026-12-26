"""Native Numbers charts backed by TST tables and TSCE dependency owners.

The cached grid helps draw a workbook immediately. Live updates use the mediator's
whole-column programs and its separate range, title and category dependencies.
Only the locally registered chart styles can enter a synthetic document.
"""

from pathlib import Path
from uuid import UUID

from . import calculation as ca
from . import cells, charts, drawings, graph, snapshot
from . import formulas as fm
from .archive import Document
from .util import enum, fields, load, require, string
from .wire import Message as M
from .wire import field as f
from .wire import ref

DIR = Path(__file__).resolve().parents[1] / "private" / "charts"
CODES = {kind: code for code, kind in charts.TYPES.items() if code in (*range(1, 26), 27)}
XY = {"scatter": 2, "bubble": 3, "interactive scatter": 3, "interactive bubble": 3}
ONE = {"pie", "donut", "3D pie"}
# One full leap year of observations. Larger series require a separate native trial.
MAX_POINTS = 366
KEYS = {"type", "table", "source_sheet", "box"}


def control(kind, root=None):
    folder = DIR if root is None else Path(root)
    require((folder / "manifest.json").is_file(), "register local chart controls first")
    pins = load(folder / "manifest.json")
    name = enum(kind, CODES) + ".numbers"
    path = folder / name
    require(
        name in pins and pins[name] == snapshot.digest_file(path), "local chart control missing or changed"
    )
    return Document(path)


def config(spec, sheet, contexts):
    fields(spec, KEYS, {"type", "table", "box"})
    kind = enum(spec["type"], CODES)
    source = string(spec.get("source_sheet", sheet))
    name = string(spec["table"])
    t = ca.one((t for t in contexts if t.sheet == source and t.name == name), "chart source table")
    require(
        t.hr == 1 and t.fr == 0 and t.hc == int(kind not in XY),
        "chart needs one header row, no footer and the matching category column",
    )
    cols = list(range(t.hc, t.cols))
    require(1 <= len(cols) <= 6, "use 1–6 numeric columns in a linked chart")
    points = t.rows - t.hr
    require(
        2 <= points <= MAX_POINTS,
        f"chart source {t.name} has {points} body rows. Use 2–{MAX_POINTS} without gaps. No rows are truncated",
    )
    if kind in XY:
        require(
            t.cols == XY[kind], "use X and Y, plus a second Y for interactive scatter or Size for bubbles"
        )
    if kind in ("mixed", "2-axis"):
        require(len(cols) == 2, "use two series for mixed or dual axes")
    if kind == "radar":
        require(t.rows >= 4, "use at least three categories for radar")
    if kind in ONE:
        require(len(cols) == 1, "use a single series for this chart")
    coords = drawings.box(spec["box"], (240, 160))
    if kind in ONE:
        require(coords[2] == coords[3], "use a square bounding box for this chart")
    return kind, t, cols, coords


def data(t, kind, cols, rows):
    require(len(rows) == t.rows and all(len(r) == t.cols for r in rows), "incomplete chart source grid")
    labels = [string(rows[0][i], limit=60) for i in cols]
    categories = (
        [string(r[0], limit=60) for r in rows[1:]]
        if t.hc
        else ["Untitled " + str(i) for i in range(1, len(rows))]
    )
    for names in (labels, categories):
        require(len(set(map(fm.norm, names))) == len(names), "use unique nonempty series and category names")
    grid = []
    for j in cols:
        values = []
        for r in rows[1:]:
            typ, x = cells.literal(r[j])
            require(
                typ == 2 and abs(x) <= 10**15 and (not x or abs(x) >= 1e-15),
                "chart series require finite numbers without gaps",
            )
            if kind in ONE:
                require(x >= 0, "no negative pie slices")
            if kind.endswith("bubble") and j == 2:
                require(x > 0, "bubble sizes must be positive")
            values.append(float(x))
        if kind in ONE:
            require(any(values), "empty pie series")
        grid.append(values)
    if kind in ONE:
        return categories, labels, [[n] for n in grid[0]]
    return labels, categories, grid


def cache(labels, categories, values):
    series = [M().replace(1, (f(1, v, 1) for v in row)) for row in values]

    def ids(group):
        return [f(1, graph.uid()) + f(2, i) for i in range(len(group))]

    keys = M().replace(1, ids(labels)).replace(2, ids(categories))
    return M().replace(1, labels).replace(2, categories).replace(3, series).put(4, keys)


def program(uid, c, r=None):
    token = ref(36)
    if c is not None:
        token += f(26, ref(c * 2) + f(2, 0))
    if r is not None:
        token += f(27, ref(r * 2) + f(2, 0))
    token += f(28, f(1, fm.cf_uuid(uid)))
    return f(1, f(1, token) + f(1, ref(16) + f(2, 175) + f(3, 1)))


def mediator(t, cols, identity, by_row=False):
    programs = M().replace(
        1,
        [program(t.uid, None, r) for r in range(1, t.rows)] if by_row else [program(t.uid, c) for c in cols],
    )
    if t.hc:
        programs = programs.replace(3, [program(t.uid, 0, r) for r in range(1, t.rows)])
    programs = programs.replace(4, [program(t.uid, c, 0) for c in cols]).put(5, 1 if by_row else 2).put(10, 0)
    return M(f(1, f(2, 4294967295) + f(3, len(programs.all(1)))) + f(2, identity) + f(3, programs))


def dependencies(tx, donor, t, cols, owner, chart, identity, by_row=False):
    """Rebuild a distinct calculation owner, including column spans and label edges."""
    proto = ca.one((r for r in donor.of_kind(4008) if r.body.get(3) == 2), "native chart owner")
    base = tx.body(owner, 4008)
    baseid = base.get(2)
    special = {r.body.get(3): r.body for r in tx.d.of_kind(4008) if r.body.get(12) == base.get(1)}
    require({4, 11, 8, 35} <= special.keys(), "incomplete chart source owners")
    anchor = ca.anchor(tx.d)
    eng = tx.body(anchor, 4000)
    tracker = eng.sub(2)
    internal = 1 + max(M(x).get(1) for x in tracker.sub(3).all(1))
    pair = graph.uuid_pair(UUID(identity).bytes)

    def span(col, row, a, b):
        whole = ref(a) + (f(2, b) if a != b else b"")
        return f(1, f(2, col) + f(3, row)) + f(2, ref(baseid) + f(2, 0) + f(3, whole))

    values = list(range(1, t.rows)) if by_row else cols
    spans = [span(0, 0, values[0], values[-1])]
    spans += [span(1, j, values[j], values[j]) for j in reversed(range(len(values)))]
    edges = {(0, 0): b""}
    for j in range(len(values)):
        edges[(j, 1)] = b""
    for j, col in enumerate(cols):
        edges[(j, 3)] = f(3, 0) + f(4, col) + f(5, baseid)
    if t.hc:
        for i in range(t.rows - 1):
            edges[(i, 2)] = f(3, i + 1) + f(4, 0) + f(5, baseid)
    nodes = [ref(c) + f(2, r) + f(6, v) for (r, c), v in sorted(edges.items())]
    sequence = sorted((c, r) for r, c in edges if c)
    links = M().replace(1, [r for c, r in sequence]).replace(2, [c for c, r in sequence])
    links = (
        links.replace(3, [0] * 4)
        .replace(4, [1, 4, 5, 11])
        .replace(5, [special[8].get(2)] * 3 + [special[35].get(2)])
    )
    final = ref(255) + f(2, 0) + f(6, links)
    # Category edges (and pie series) cross a dependency bucket each 128 points.
    # Use the engine's 32-column by 128-row tiles, including the special (255, 0) node.
    # The bucket directory is row-major. Column-first order made Numbers duplicate
    # the chart sentinel on the first save of a 366-point series.
    groups = ca.bucketed([*nodes, final])
    buckets = [
        tx.insert(4009, M(ref(internal) + f(2, col) + f(3, row)).replace(4, items), anchor)
        for (col, row), items in sorted(groups.items(), key=lambda item: item[0][::-1])
    ]
    ranges = []
    for kind, extent in ((4, 1000000), (11, 1000)):
        limits = f(1, f(2, 255) + f(3, 0)) + f(2, f(1, f(2, 0) + f(3, 0)) + f(2, f(2, extent)))
        ranges.append(tx.insert(4010, M(ref(special[kind].get(2)) + f(2, limits)), anchor))
    label = ca.coord_set([(0, 255)])
    extra = f(1, special[8].get(1))
    refs = M().replace(1, [extra + f(2, label), f(1, base.get(1)) + f(2, ca.coord_set(edges))])
    refs = refs.put(2, extra + f(2, f(1, ref(1) + f(2, 0)) + f(2, label)))
    root = (
        proto.body.put(1, pair)
        .put(2, internal)
        .put(11, ref(chart))
        .within((8 if by_row else 7,), lambda m: m.replace(1, spans))
    )
    root = (
        root.put(13, M().replace(1, map(ref, buckets)))
        .put(14, refs)
        .put(15, M().replace(1, map(ref, ranges)))
    )
    oid = tx.insert(4008, root, anchor, proto=proto, refs=buckets + ranges)
    tracker = tracker.within((3,), lambda m: graph.add(m, 1, ref(internal) + f(2, fm.cf_uuid(identity))))
    tracker = graph.add(tracker, 6, ref(oid)).put(5, tracker.get(5) + len(nodes) + 1)
    # Merge with existing cross-table formula dependencies, including other charts.
    registry = eng.sub(7)
    existing = [M(x) for x in registry.all(1)]
    others = [item for item in existing if item.get(1) != base.get(1)]
    target = next((item for item in existing if item.get(1) == base.get(1)), M(f(1, base.get(1))))
    target = (
        target.within((3,), lambda m: graph.add(m, 1, ref(internal) + f(2, ca.coord_set(edges))))
        if target.get(3) is not None
        else target.put(3, ca.owner_set({internal: edges}))
    )
    eng = eng.put(7, registry.replace(1, [*others, target])).put(2, tracker)
    tx.update(anchor, eng, refs=[*tx.refs(anchor), oid])


def author(tx, donor, sid, t, cols, coords, kind, owner, values):
    proto = ca.one(donor.of_kind(5021), "chart control")
    q = proto.body.sub(10000)
    require(q.get(1) == CODES[kind] and q.get(5) == 1, "unexpected native chart type or orientation")
    component = ca.anchor(tx.d)
    oid = tx.alloc()
    mapping = {}
    drawings.object_container(tx, donor)
    draw = drawings.geometry(tx, donor, proto.body.sub(1), sid, coords, component, mapping)
    for old in donor.body(61).refs(2):
        r = donor.objects[old]
        require(
            r.kind in (5023, 5025, 5027, 5029) and not r.infos[0].packed(5) and not r.infos[0].packed(6),
            "unexpected chart override",
        )
        mapping[old] = tx.insert(r.kind, r.body, 61, proto=r, assign_uuid=True)
        tx.update(61, graph.add(tx.body(61), 2, ref(mapping[old])))
    for n in (10, 12, 14, 16):
        q = q.replace(n, [ref(mapping[i]) for i in q.refs(n)])
    for n in (18, 19):
        overrides = q.sub(n)
        q = q.put(
            n, overrides.replace(2, [v.put(2, ref(mapping[v.rid(2)])) for v in map(M, overrides.all(2))])
        )
    identity = graph.uid()
    old = q.rid(8)
    mapping[old] = tx.insert(
        12006, mediator(t, cols, identity, kind in ONE), component, proto=donor.objects[old]
    )
    refs = drawings.references(tx, donor, proto, mapping)
    x, y, w, h = coords
    legend = q.sub(3).put(1, drawings.point(-w / 2, -h / 2 - 36)).put(2, drawings.point(w, 11.72))
    q = q.put(3, legend).put(7, cache(*values)).put(8, ref(mapping[old]))
    styles = q.sub(10030)
    count = 2 if kind == "interactive scatter" else 1 if kind in XY else len(cols)
    if kind not in ONE:
        require(styles.all(2), "missing chart series format")
        q = q.put(10030, styles.replace(2, [M(styles.all(2)[0]).put(1, i) for i in range(count)]))
    tx.insert(
        5021,
        proto.body.put(1, draw).put(10000, q),
        component,
        proto=proto,
        refs=refs,
        oid=oid,
        assign_uuid=True,
    )
    dependencies(tx, donor, t, cols, owner, oid, identity, kind in ONE)
    drawings.attach(tx, sid, oid)


def install(tx, sheets, contexts, specs, spots, grids, owners, root=None):
    total = 0
    for sid, sh in zip(tx.body(1).refs(1), sheets, strict=True):
        frames = drawings.table_frames(sh["name"], contexts, specs, spots)
        for spec in sh.get("charts", []):
            kind, t, cols, coords = config(spec, sh["name"], contexts)
            require(
                not any(
                    specs[t.uid].get(k)
                    for k in ("merges", "controls", "hidden_rows", "hidden_columns", "quick_filter")
                ),
                "use a simple chart source table",
            )
            drawings.reserve(frames, coords, (32, 52, 16, 75 if kind.startswith("interactive") else 40))
            vals = data(t, kind, cols, grids[t.uid])
            with control(kind, root) as donor:
                author(tx, donor, sid, t, cols, coords, kind, owners[t.uid], vals)
            total += 1
    return total


def verify(sheet, source, contexts, plan):
    if "charts" not in source:
        return 0
    found = [obj for obj in sheet["objects"] if obj["kind"] == "chart"]
    require(len(found) == len(source["charts"]), "incorrect chart count")
    for spec, actual in zip(source["charts"], found, strict=True):
        kind, t, cols, coords = config(spec, sheet["name"], contexts)
        table = ca.one(
            (
                s
                for sh in plan["sheets"]
                if sh["name"] == t.sheet
                for s in sh["tables"]
                if s["name"] == t.name
            ),
            "source chart spec",
        )
        values = [
            [cells.prediction(v) if type(v) is dict and "formula" in v else v for v in r]
            for r in table["rows"]
        ]
        labels, categories, grid = data(t, kind, cols, values)
        require(
            actual["chart_type"] == kind
            and actual["row_labels"] == labels
            and actual["column_labels"] == categories
            and actual["cached_grid"] == grid,
            "chart grid or type differs from plan",
        )
        targets = (
            [{"table_uids": [t.uid], "table": t.name, "whole_row": i + 1} for i in range(1, t.rows)]
            if kind in ONE
            else [
                {"table_uids": [t.uid], "table": t.name, "whole_column": fm.address(0, j)[:-1]} for j in cols
            ]
        )
        expected = mediator(t, cols, "", kind in ONE).sub(3)
        require(
            actual.get("source_program_sha256") == charts.source_digest(expected),
            "chart series, category or title program differs from the declared source",
        )
        require(actual["data_sources"] == targets, "chart source programs differ from the declared table")
        require(
            actual.get("source_program_counts")
            == dict(values=len(targets), row_names=t.rows - 1 if t.hc else 0, column_names=len(cols)),
            "chart title program count differs",
        )
    return len(found)
