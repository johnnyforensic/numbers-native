"""Author native Numbers workbooks from typed, closed-schema plans and local controls."""

from __future__ import annotations

from collections import defaultdict
from copy import deepcopy
from pathlib import Path
from uuid import UUID

from . import calculation, cells, formulas, grid, styles
from .archive import Document
from .formulas import Context, address, norm, parse
from .graph import Transaction
from .snapshot import digest_file
from .util import fields, flag, load, num, paint, require, string
from .wire import Message as M
from .wire import field as f
from .wire import ref

SEED_DIR = Path(__file__).resolve().parents[1] / "private" / "seeds"
MAX_TABLES = 10
TABLE_KEYS = {
    "name",
    "rows",
    "header_rows",
    "header_columns",
    "footer_rows",
    "repeat_headers",
    "freeze_rows",
    "freeze_columns",
    "show_title",
    "position",
    "row_height",
    "row_heights",
    "column_widths",
    "formats",
    "styles",
    "controls",
    "highlights",
    "merges",
    "hidden_rows",
    "hidden_columns",
    "quick_filter",
}
SHEET_KEYS = {"name", "tables", "background", "tab_color", "landscape", "print_scale", "charts", "objects"}


def seed(count, root=None):
    root = SEED_DIR if root is None else Path(root)
    require(1 <= count <= MAX_TABLES, "use 1 to 10 tables across the workbook")
    manifest = load(root / "manifest.json")
    name = f"tables-{count:02d}.numbers"
    p = root / name
    require(name in manifest and digest_file(p) == manifest[name], "missing or changed local Numbers control")
    return Document(p)


def valid_name(s):
    s = string(s, limit=100)
    require(
        s == s.strip() and not any(c in s for c in (":", "\t", "\n")),
        "use a trimmed name without colon or tab",
    )
    return s


def validate(plan):
    fields(plan, {"sheets"}, {"sheets"})
    sheets = plan["sheets"]
    require(isinstance(sheets, list) and 1 <= len(sheets) <= MAX_TABLES, "use 1 to 10 sheets")
    sheetnames = set()
    total = positions = 0
    for sh in sheets:
        fields(sh, SHEET_KEYS, {"name", "tables"})
        name = norm(valid_name(sh["name"]))
        require(name not in sheetnames, "duplicate sheet name")
        sheetnames.add(name)
        require(type(sh["tables"]) is list and sh["tables"], "each sheet needs a table")
        require(
            type(sh.get("charts", [])) is list and len(sh.get("charts", [])) <= 8,
            "use up to eight charts per sheet",
        )
        from . import canvas

        require(
            type(sh.get("objects", [])) is list and len(sh.get("objects", [])) <= 32,
            "use at most 32 objects on a sheet",
        )
        for spec in sh.get("objects", []):
            canvas.validate(spec)
        names = set()
        for t in sh["tables"]:
            total += 1
            require(total <= MAX_TABLES, "use at most ten tables")
            fields(t, TABLE_KEYS, {"name", "rows"})
            label = norm(valid_name(t["name"]))
            require(label not in names, "duplicate table name on the same sheet")
            names.add(label)
            rs = t["rows"]
            require(
                type(rs) is list
                and 1 <= len(rs) <= grid.LIMIT[0]
                and type(rs[0]) is list
                and 1 <= len(rs[0]) <= grid.LIMIT[1]
                and all(type(r) is list and len(r) == len(rs[0]) for r in rs),
                "provide a rectangular array with 1–4096 rows and 1–128 columns",
            )
            nr, nc = len(rs), len(rs[0])
            positions += nr * nc
            require(positions <= grid.MAX_POSITIONS, "workbook exceeds 524,288 planned positions")
            if nr > 256:
                require(
                    not (
                        {"controls", "highlights", "quick_filter", "merges", "hidden_rows", "hidden_columns"}
                        & t.keys()
                    ),
                    "use plain tables for more than 256 rows",
                )
            hr, hc, fr, _ = grid.settings(t, nr, nc)
            for i, j, x in grid.header_keys(rs, hc, hr):
                require(
                    x is None or type(x) is str and x and x.strip() == x and "\t" not in x and "\n" not in x,
                    f"header {address(i, j)} requires plain, trimmed text or a blank",
                )
            for k in ("freeze_rows", "freeze_columns", "show_title"):
                if k in t:
                    flag(t[k])
            require(
                not (t.get("freeze_rows") and not hr or t.get("freeze_columns") and not hc),
                "freeze only existing header bands",
            )
            require(not ("row_height" in t and "row_heights" in t), "provide a single row height or a list")
            heights = t.get("row_heights", [t.get("row_height", 27)] * nr)
            widths = t.get("column_widths", [110] * nc)
            require(
                type(heights) is list and len(heights) == nr and type(widths) is list and len(widths) == nc,
                "size vectors must match the grid",
            )
            for v in widths:
                num(v, 22, 2048)
            for v in heights:
                num(v, 16, 1024)
            require(sum(widths) <= 100000 and sum(heights) <= 100000, "table too large")
            if "position" in t:
                require(
                    type(t["position"]) is list and len(t["position"]) == 2,
                    "position is [left,top] in points",
                )
                for n in t["position"]:
                    num(n, 0, 100000)
    return total


def arrange(tx, sheets):
    """Reparent complete table slots. Remove redundant sheet-only records and reset native view caches."""
    tx.drop_view()
    doc = tx.body(1, 1)
    old = doc.refs(1)
    new = old[: len(sheets)]
    draws = [calculation.one(tx.body(sheet, 2).refs(2), "seed table") for sheet in old]
    tree = doc.rid(5)
    top = tx.body(tree, 205)
    branches = top.refs(2)
    require([tx.body(b, 205).rid(3) for b in branches] == old, "unexpected sheet order")
    leaves = [calculation.one(tx.body(b, 205).refs(2), "sidebar child") for b in branches]
    require([tx.body(x, 205).rid(3) for x in leaves] == draws, "unexpected sidebar graph")
    tx.update(tree, top.replace(2, map(ref, branches[: len(new)])), refs=branches[: len(new)])
    pos = 0
    for sid, branch, spec in zip(new, branches, sheets):
        n = len(spec["tables"])
        batch = draws[pos : pos + n]
        kids = leaves[pos : pos + n]
        pos += n
        sh = tx.body(sid, 2)
        old_draw = sh.refs(2)
        refs = batch + [i for i in tx.refs(sid) if i not in old_draw]
        sh = (
            sh.put(1, spec["name"])
            .replace(2, map(ref, batch))
            .put(3, int(not flag(spec.get("landscape", False))))
        )
        if "print_scale" in spec:
            sh = sh.put(6, 0).put(7, num(spec["print_scale"], 0.1, 4), 5)
        else:
            sh = sh.put(6, 1).put(7, -1.0, 5)
        if "background" in spec or "tab_color" in spec:
            parent = sh.rid(22)
            sheet = tx.body(1).rid(4)
            props = b"".join(
                f(tag, f(1, paint(spec[k]))) for tag, k in ((1, "background"), (2, "tab_color")) if k in spec
            )
            base = f(3, ref(parent)) + f(4, 1) + f(5, ref(sheet))
            oid = styles.add_style(
                tx, parent, 12050, M(f(1, base) + f(2, len(M(props).fields)) + f(3, props))
            )
            sh = sh.put(22, ref(oid))
            refs = [oid if q == parent else q for q in refs]
        tx.update(sid, sh, refs=refs)
        tx.update(branch, tx.body(branch).replace(2, map(ref, kids)), refs=[*kids, sid])
        for draw in batch:
            tx.update(draw, tx.body(draw, 6000).within((1,), lambda x: x.put(2, ref(sid))))
    require(pos == len(old), "table slot count mismatch")
    for sid, branch in zip(old[len(new) :], branches[len(new) :]):
        sh = tx.body(sid, 2)
        tx.drop.update([sid, branch, sh.rid(17)])
        for story in sh.refs(18) + sh.refs(19):
            tx.drop.add(story)
            for dep in tx.refs(story):
                if tx.get(dep).kind == 2043:
                    tx.drop.add(dep)
    # The calculation component has one weak parent edge per sheet, including
    # folded slots. Every remaining table was rebound above to a retained sheet.
    eid = calculation.anchor(tx.d)
    part = tx.parts[eid]
    retired = set(old[len(new) :])
    weak = [x for x in part.all(6) if M(x).get(2) in retired]
    require(all(M(x).get(1) == 1 and M(x).get(3) == 1 for x in weak), "unexpected strong reference to sheet")
    tx.parts[eid] = part.replace(6, [x for x in part.all(6) if x not in weak])
    tx.update(1, doc.replace(1, map(ref, new)), refs=[i for i in tx.refs(1) if i not in tx.drop])
    return draws


def plan_tables(plan, d):
    contexts = []
    grids = {}
    models = {}
    specs = {}
    spots = {}
    roots = calculation.roots(d)
    slots = iter(d.body(1).refs(1))
    for sh in plan["sheets"]:
        y = 0
        boxes = []
        for table in sh["tables"]:
            t = deepcopy(table)
            draw = calculation.one(d.body(next(slots), 2).refs(2), "seed drawing")
            mid = d.body(draw, 6000).rid(2)
            model = d.body(mid, 6001)
            uid = model.string(1)
            r = t["rows"]
            nr, nc = len(r), len(r[0])
            hr, hc, fr, _ = grid.settings(t, nr, nc)
            ctx = Context(uid, sh["name"], t["name"], nr, nc, hr, hc, fr, tuple(r[hr - 1]) if hr else ())
            require(uid in roots and d.body(roots[uid]).rid(11) == draw, "missing table owner")
            contexts.append(ctx)
            models[uid] = mid
            specs[uid] = t
            t["_heights"] = t.get("row_heights", [t.get("row_height", 27)] * nr)
            t["_widths"] = t.get("column_widths", [110] * nc)
            left, top = t.get("position", [0, y])
            right = left + sum(t["_widths"])
            bottom = top + sum(t["_heights"]) + (29 if t.get("show_title", True) else 0)
            require(
                all(left >= rx or top >= by or right <= lx or bottom <= ty for lx, ty, rx, by in boxes),
                "overlapping table frames on " + sh["name"],
            )
            boxes.append((left, top, right, bottom))
            spots[uid] = (left, top)
            y = max(y, bottom + 32)
    trees = {}
    programs = defaultdict(dict)
    for t in contexts:
        grid_values = deepcopy(specs[t.uid]["rows"])
        for i, row in enumerate(grid_values):
            for j, v in enumerate(row):
                if isinstance(v, dict) and "formula" in v:
                    fields(v, {"formula", "expected"}, {"formula", "expected"})
                    require(
                        v["expected"] is not None,
                        "supply an independent predicted result, then check the live app",
                    )
                    require(i >= t.hr and j >= t.hc, "header formulas are read only")
                    node = parse(v["formula"], t, contexts)
                    require(
                        node.tag != "ref" or node.v[3] is None, "a raw range can spill. Use a scalar formula"
                    )
                    formulas.dependencies(node, t)
                    trees[t.uid, (i, j)] = programs[t.uid][i, j] = node
                    v = row[j] = v["expected"]
                cells.literal(v)
        grids[t.uid] = grid_values
    formulas.validate_graph(trees)
    return contexts, specs, grids, models, spots, programs, roots


def write_table(tx, draw, t, spec, spots, mid, owner, values, programs):
    model = tx.body(mid, 6001)
    nr, nc = t.rows, t.cols
    hr, hc, fr, repeat = grid.settings(spec, nr, nc)
    ns = UUID(t.uid)
    aid = model.rid(46)
    axes = tx.body(aid, 6267)
    tx.update(aid, grid.resize_axis(grid.resize_axis(axes, 1, nc, ns), 4, nr, ns))
    rid = model.rid(49)
    tx.update(rid, tx.body(rid, 6305).put(2, nc).put(3, nr))
    tx.update(owner, grid.set_bounds(tx.body(owner, 4008), nr, nc, hr, hc, fr))
    model = model.put(6, nr).put(7, nc).put(8, t.name).replace(52, [])
    for n, v in (
        (9, hr),
        (10, hc),
        (11, fr),
        (12, int(spec.get("freeze_rows", bool(hr)))),
        (13, int(spec.get("freeze_columns", bool(hc)))),
        (22, int(spec.get("show_title", True))),
        (29, int(repeat and hr > 0)),
        (32, int(repeat and hc > 0)),
    ):
        model = model.replace(n, [v] if v else [])
    tx.update(mid, model)
    cells.write_grid(tx, mid, model, t, values, programs, spec)
    left, top = spots
    pos = f(1, left, 5) + f(2, top, 5)
    rect = f(1, sum(spec["_widths"]), 5) + f(2, sum(spec["_heights"]), 5)
    body = tx.body(draw, 6000).within((1, 1), lambda m: m.put(1, pos).put(2, rect))
    tx.update(draw, body.replace(14, []))


def create(plan, dest, *, assets=None, _seed_root=None, _chart_root=None):
    count = validate(plan)
    with seed(count, _seed_root) as d:
        contexts, specs, grids, models, spots, programs, owners = plan_tables(plan, d)
        tx = Transaction(d, created=True)
        draws = arrange(tx, plan["sheets"])
        for draw, t in zip(draws, contexts, strict=True):
            u = t.uid
            write_table(tx, draw, t, specs[u], spots[u], models[u], owners[u], grids[u], programs[u])
        calculation.headers(tx, contexts, grids, models, owners)
        from .merges import install as merge_install

        merges = merge_install(tx, contexts, specs, models, programs, owners)
        from . import visibility

        hidden = visibility.install(tx, contexts, specs, models, owners)
        calculation.install(tx, contexts, programs, owners, extra=merges + hidden)
        from . import linked

        chart_count = linked.install(tx, plan["sheets"], contexts, specs, spots, grids, owners, _chart_root)
        from . import canvas

        objects = canvas.install(tx, plan["sheets"], contexts, specs, spots, assets or {})

        def check(candidate):
            from .read import project, verify_plan

            result = project(candidate)
            verify_plan(result, plan, strict=True)

        info = tx.save(dest, check)
    pending = sum(map(len, programs.values()))
    return dict(
        info,
        created=True,
        sheets=len(plan["sheets"]),
        tables=count,
        formulas=pending,
        charts=chart_count,
        objects=objects,
        native_recalculation_required=bool(pending),
        native_verified=False,
    )
