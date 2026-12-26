"""Build one source and one empty, configured pivot from a local synthetic shell.

Never use an arbitrary or populated workbook as the seed. Both visible data and
the invisible source, row IDs, header index, group statistics, range limits and
field UUIDs are initialized together. Only Numbers may populate pivot results.
"""

from __future__ import annotations

from dataclasses import replace
from pathlib import Path
import re
from tempfile import TemporaryDirectory

from . import calculation as ca
from . import cells, check, create, formulas, graph, grid, pivots, read, seed_setup, snapshot
from .archive import Document
from .packing import _publish_folder
from .util import dump, fields, load, require
from .wire import Message as M

ROOT = Path(__file__).resolve().parents[1]
DIR = ROOT / "private" / "pivot"
NAME = "blank.numbers"
SEED_VALUES = [
    ["Group", "Units", "Value"],
    ["Blue", 2, 27],
    ["Amber", 1, 13],
    ["Blue", 3, 20],
    ["Gold", 4, 49],
    ["Amber", 5, 35],
]
EXTRA = {4010, 6369, 6370, 6374, 6382}
TOKEN = re.compile(r"[A-Za-z]+(?: [A-Za-z]+)*")
MARKER = bytes.fromhex("f09fa4a0")


def control(root=None):
    root = DIR if root is None else Path(root)
    manifest = load(root / "manifest.json")
    path = root / NAME
    require(
        not root.is_symlink() and manifest == {NAME: snapshot.digest_file(path)},
        "missing or changed pivot control",
    )
    return Document(path)


def shadow_check(d, book, rows, kinds):
    """Check all hidden records of the source grid by cell, including intentional blanks."""
    source, target = (s["tables"][0] for s in book["sheets"])
    model = d.body(target["pivot"]["model_id"], 6001)
    src = d.body(source["model_id"], 6001)
    require(
        (model.get(6), model.get(7)) == (len(rows), len(rows[0]))
        and model.all(90) == kinds
        and model.string(8) == source["name"] + " as Pivot Source Table"
        and model.get(9) == 1
        and not model.get(10),
        "unexpected pivot shadow layout",
    )
    require(
        all(d.body(src.rid(k)).raw == d.body(model.rid(k)).raw for k in (46, 49)),
        "source and shadow axes disagree",
    )
    cs = read.contexts(d)
    t = replace(cs[0], uid=model.string(1), name=model.string(8), hc=0)
    lookup = cells.tables(d, model.sub(4))
    visible = read.values_by_address(source)
    seen = set()
    for _, i, raw, data in cells.tile_rows(d, model):
        require(
            raw.get(8) == 1 and raw.get(3) == raw.get(4) == MARKER and len(raw.get(7)) == 2 * len(rows[0]),
            "unexpected shadow encoding",
        )
        for j, b in data.items():
            c = cells.read_one(b, lookup, t, (i, j), cs, d)
            expect = visible.get(formulas.address(i, j), {"kind": "blank"})
            require(
                c["kind"] == expect["kind"] and "formula" not in c and read.match_value(c, rows[i][j]),
                "inconsistent hidden pivot value",
            )
            seen.add((i, j))
    require(
        all((i, j) in seen for i, row in enumerate(rows) for j, v in enumerate(row) if v is not None),
        "missing shadow cells",
    )


def validate(d):
    require(
        not d.opaque
        and not d.lzfse
        and len(d.of_kind(6001)) == 3
        and all(r.kind in seed_setup.KINDS | EXTRA for r in d.objects.values())
        and all(n in seed_setup.AUX or n in d.components and n.startswith("Index/") for n in d.source),
        "use the clean synthetic Records pivot with no other content",
    )
    st = check.structural(d)
    require(
        st["sheets"] == st["tables"] == 2
        and st["stored_cells"] == 21
        and not any(
            st[k] for k in ("stored_errors", "stored_formulas", "pending_recalculation", "opaque_cells")
        ),
        "unexpected pivot fixture",
    )
    book = read.project(d)
    require(
        book["locale"] == "en_US"
        and not book["media"]
        and not book["custom_formats"]
        and [s["name"] for s in book["sheets"]] == ["Source", "Records Pivot"]
        and all(not s["objects"] and not s["hidden"] and len(s["tables"]) == 1 for s in book["sheets"]),
        "expected two unmodified, visible Records sheets",
    )
    source, target = (s["tables"][0] for s in book["sheets"])
    require(
        source["name"] == "Records"
        and target["name"] == "Records Pivot"
        and all(
            not any(
                t.get(k)
                for k in (
                    "locked",
                    "categories",
                    "sort_rules",
                    "hidden_rows",
                    "hidden_columns",
                    "filtered_rows",
                    "comment_entries",
                    "control_specs",
                    "highlight_specs",
                    "merge_ranges",
                )
            )
            for t in (source, target)
        ),
        "use only the unmodified synthetic Records example",
    )
    src_spec = dict(name="Records", rows=SEED_VALUES, row_height=28, column_widths=[150, 112, 112])
    read.verify_plan(
        dict(book, sheets=book["sheets"][:1]),
        dict(sheets=[dict(name="Source", tables=[src_spec])]),
        strict=True,
    )
    want = {"B1": "Columns", "A2": "Rows", "B2": "Values"}
    old = read.values_by_address(target)
    require(
        (target["rows"], target["columns"]) == (10, 5)
        and old.keys() == want.keys()
        and all(read.match_value(old[k], v) for k, v in want.items()),
        "requires the unedited pivot placeholder",
    )
    pivot = target["pivot"]
    owner = ca.one(d.of_kind(6370), "blank pivot owner").body
    require(
        pivot["empty"]
        and not pivot["needs_initial_refresh"]
        and pivot["source_uuid"] == source["uid"]
        and pivot["source_table"] == "Records"
        and [x.n for x in owner.fields] == pivots.OWNER_FIELDS
        and all(owner.get(k) == b"" for k in (3, 4, 5))
        and owner.get(6) == owner.get(7) == 1
        and owner.get(17) == pivots.whole_source(source["uid"])
        and not d.body(owner.rid(10), 6374).raw,
        "requires the original blank pivot of the full Records table",
    )
    shadow_check(d, book, SEED_VALUES, [3, 2, 2])
    lists = [
        tuple(M(x).string(3) for x in r.body.all(3))
        for r in d.of_kind(6005)
        if r.body.get(1) == 1 and r.body.all(3)
    ]
    require(
        sorted(lists)
        == sorted(
            [("Group", "Units", "Value", "Blue", "Amber", "Gold")] * 2 + [("Columns", "Rows", "Values")]
        ),
        "unrecognized contents in pivot control",
    )
    return book


def register(source, *, check_only=False, destination=None):
    source = Path(source)
    dest = DIR if destination is None else Path(destination)
    require(
        source.is_file() and not source.is_symlink() and source.stat().st_size <= 5_000_000,
        "expected one local single-file synthetic control",
    )
    if not check_only:
        require(
            not dest.exists() and not dest.is_symlink() and not dest.parent.is_symlink(),
            "pivot control already exists or linked. Use --check-only to validate",
        )
        dest.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    with TemporaryDirectory(prefix="pivot-trial-", dir=None if check_only else dest.parent) as folder:
        root = Path(folder) / "control"
        root.mkdir(mode=0o700)
        sample = root / NAME
        snapshot.copy_file(source, sample)
        digest = snapshot.digest_file(sample)
        require(digest == snapshot.digest_file(source), "control changed during copy")
        sample.chmod(0o400)
        (root / "manifest.json").write_bytes(dump({NAME: digest}))
        (root / "manifest.json").chmod(0o400)
        for label, row, measure in (("Shifts", "Team", "Cost"), ("Runs", "Vendor", "Cash")):
            plan = load(ROOT / "examples/pivots" / (label + ".json"))
            build(plan, Path(folder) / (label + ".numbers"), row, measure, _root=root)
        if not check_only:
            _publish_folder(root, dest)
    return dict(
        ok=True,
        installed=not check_only,
        control_sha256=digest,
        trial_builds=2,
        native_verification="Refresh and recheck the two synthetic pivots before using a new local control.",
    )


def profile(plan, grouped, selected):
    require(create.validate(plan) == 1, "one pivot source sheet and table required")
    sh = plan["sheets"][0]
    fields(sh, {"name", "tables"})
    t = sh["tables"][0]
    fields(
        t,
        {
            "name",
            "rows",
            "column_widths",
            "row_height",
            "row_heights",
            "header_columns",
            "header_rows",
            "footer_rows",
            "formats",
            "styles",
        },
    )
    title = t["name"] + " Pivot"
    require(
        len(title) <= 80 and formulas.norm(title) != formulas.norm(sh["name"]),
        "ambiguous or too long pivot sheet name",
    )
    rows = t["rows"]
    nr, nc = len(rows), len(rows[0])
    require(
        3 <= nr <= 128 and 2 <= nc <= 8 and grid.settings(t, nr, nc)[:3] == (1, 1, 0),
        "use 3–128 rows, 2–8 columns, single header bands and no footer",
    )
    names = rows[0]
    require(
        all(type(n) is str and len(n) <= 48 and TOKEN.fullmatch(n) for n in names)
        and len(set(map(formulas.norm, names))) == nc,
        "use unique, short English letter headings",
    )
    require(
        grouped == names[0] and selected in names[1:],
        "specify the exact label column followed by one numeric heading",
    )
    labels = [r[0] for r in rows[1:]]
    require(
        all(type(v) is str and len(v) <= 48 and TOKEN.fullmatch(v) for v in labels),
        "short nonempty group labels with ASCII letters and single spaces only",
    )
    require(
        2 <= len(set(labels)) == len(set(map(formulas.norm, labels))),
        "need two or more distinct, unambiguous group labels",
    )
    fmt = cells.expand(t.get("formats", {}), (nr, nc))
    require(all(i and j for i, j in fmt), "apply data formats only to body measures")
    kinds = [3]
    for j in range(1, nc):
        values = [r[j] for r in rows[1:] if r[j] is not None]
        require(
            values
            and (
                all(type(v) is str and v and len(v) <= 240 for v in values)
                or all(type(v) in (int, float) for v in values)
            ),
            "each remaining column needs text only or numeric literals, with optional blanks",
        )
        first = fmt.get((1, j))
        require(
            all(fmt.get((i, j)) == first for i in range(1, nr)),
            "use one consistent format for the whole body column",
        )
        if type(values[0]) is str:
            require(first is None, "plain text only")
            kinds.append(3)
        elif first is None:
            kinds.append(2)
        else:
            fields(first, {"kind", "currency", "decimals", "thousands"})
            require(
                first.get("kind") == "currency"
                and first.get("currency") == "USD"
                and first.get("decimals") == 2,
                "use plain numbers or two-decimal USD amounts",
            )
            kinds.append(10)
    require(kinds[names.index(selected)] in (2, 10), "select a numeric field to sum")
    return kinds


def build(plan, dest, grouped, selected, *, _root=None):
    kinds = profile(plan, grouped, selected)
    with control(_root) as d:
        return construct(d, plan, dest, grouped, selected, kinds)


def shadow_grid(tx, mid, source, t, values, spec, kinds):
    shadow = tx.body(mid, 6001)
    sm = tx.body(source, 6001)
    nr, nc = t.rows, t.cols
    shadow = shadow.put(6, nr).put(7, nc).put(8, t.name + " as Pivot Source Table").replace(90, kinds)
    tx.update(mid, shadow)
    tx.update(shadow.rid(46), tx.body(sm.rid(46), 6267))
    tx.update(shadow.rid(49), tx.body(sm.rid(49), 6305))
    ctx = replace(t, uid=shadow.string(1), name=shadow.string(8), hc=0)
    owner = ca.one(
        [
            r.oid
            for r in tx.d.of_kind(4008)
            if r.body.get(3) == 100 and formulas.from_pair(r.body.sub(1)) == ctx.uid
        ],
        "shadow owner",
    )
    tx.update(owner, grid.set_bounds(tx.body(owner), nr, nc, 1, 0, 0))
    # Hidden sources store unstyled cells with compact four-byte offsets.
    # A formatted blank in the visible source is absent from this hidden grid.
    fmtmap = cells.expand(spec.get("formats", {}), (nr, nc))
    shadow_spec = dict(
        _heights=[0] * nr,
        _widths=[0] * nc,
        formats={formulas.address(i, j): v for (i, j), v in fmtmap.items() if values[i][j] is not None},
    )
    ti = shadow.sub(4, 3, 1).rid(2)
    original = tx.body(ti, 6002)
    proto = M(original.all(5)[0])
    require(proto.get(8) == 1 and proto.get(3) == proto.get(4) == MARKER, "shadow slot")
    cells.write_grid(tx, mid, shadow, ctx, values, {}, shadow_spec)
    compact = []
    for raw in tx.body(ti).all(5):
        r = M(raw)
        new = cells.packed_row(r.get(1), dict(cells.chunks(r, nc)), proto.put(7, b"\0\0" * nc))
        compact.append(new.put(3, proto.get(3)).put(4, proto.get(4)))
    tx.update(ti, tx.body(ti).replace(5, compact))
    idx = tx.body(owner).get(2)
    axes = tx.body(sm.rid(46))
    # The grouping source has duplicated bounds and a summary for the label column.
    rids = grid.axis(axes, 4)
    aid = ca.one([r.oid for r in tx.d.of_kind(6373) if r.body.get(14) == 205], "shadow grouping")
    a = tx.body(aid)
    grp = a.sub(3)
    summary = a.sub(4)
    require(
        grp.raw == tx.body(a.rid(18), 6383).raw and summary.raw == tx.body(a.rid(17), 6382).raw,
        "group copies",
    )
    for k in (8, 9):
        grp = grp.within((k, 1), lambda m: m.put(2, nr - 1))
    labels = sorted(set(r[0] for r in values[1:]), key=str.lower)
    detail = summary.sub(2, 2).put(5, nr - 1)
    for k, value in ((6, labels[0]), (7, labels[-1])):
        detail = detail.within((k, 5), lambda m: m.put(1, value))
    summary = summary.within((2,), lambda m: m.put(2, detail))
    tx.update(a.rid(17), summary)
    tx.update(a.rid(18), grp)
    tx.update(aid, a.put(3, grp).put(4, summary).put(15, M().replace(1, rids)))
    stats = ca.one(
        [r.body for r in tx.d.of_kind(4008) if r.body.get(3) == 205 and r.body.get(1) == a.get(1)],
        "group owner",
    )
    # Follow the hidden owner. The range and indexed row dependencies must agree.
    link = ca.one(stats.sub(15).refs(1), "group link")
    bucket = ca.one(stats.sub(13).refs(1), "group bucket")
    tx.update(link, tx.body(link, 4010).within((2, 2, 2), lambda m: m.put(2, nr - 1)))
    cb = tx.body(bucket, 4009)
    nodes = cb.all(4)
    n = M(nodes[-1])
    require(n.get(1) == 8 and n.get(2) == 0, "summary node")
    require(
        n.sub(6).all(3) == list(range(1, 6)) and n.sub(6).all(4) == [0] * 5 and n.sub(6).all(5) == [idx] * 5,
        "unexpected grouping dependencies",
    )
    n = n.put(6, n.sub(6).replace(3, range(1, nr)).replace(4, [0] * (nr - 1)).replace(5, [idx] * (nr - 1)))
    tx.update(bucket, cb.replace(4, [*nodes[:-1], n]))
    return axes


def construct(d, plan, dest, grouped, selected, kinds):
    tx = graph.Transaction(d, created=True)
    book = validate(d)
    s, p = d.body(1).refs(1)
    b = book["sheets"][1]["tables"][0]
    pivot = b["pivot"]
    oid = pivot["owner_id"]
    owner = tx.body(oid, 6370)
    tx.drop_view()
    cs, specs, grids, models, spots, programs, owners = create.plan_tables(plan, d)
    t = cs[0]
    u = t.uid
    sp = specs[u]
    src = models[u]
    vals = grids[u]
    title = t.name + " Pivot"
    pctx = replace(read.contexts(d)[1], sheet=title, name=title)
    tx.update(s, tx.body(s, 2).put(1, t.sheet))
    tx.update(p, tx.body(p, 2).put(1, title))
    tx.update(b["model_id"], tx.body(b["model_id"]).put(8, title))
    create.write_table(tx, tx.body(s).rid(2), t, sp, spots[u], src, owners[u], vals, {})
    axes = shadow_grid(tx, pivot["model_id"], src, t, vals, sp, kinds)
    owner = owner.put(12, t.name)
    axis = grid.axis(axes, 1)
    j = vals[0].index(selected)
    owner = pivots.configuration(owner, axis[0], axis[j])
    tx.update(oid, owner)
    pg = [[None] * 5 for _ in range(10)]
    pg[0][1] = "Columns"
    pg[1][0] = "Rows"
    pg[1][1] = "Values"
    grids[pctx.uid] = pg
    models[pctx.uid] = b["model_id"]
    ca.headers(tx, [t, pctx], grids, models, owners)
    eid = ca.anchor(d)
    count = sum(
        len(tx.body(i, 4009).all(4))
        for oid2 in tx.body(eid).sub(2).refs(6)
        for i in tx.body(oid2).sub(13).refs(1)
    )
    tx.update(eid, tx.body(eid).within((2,), lambda m: m.put(5, count)))

    def verify(candidate):
        st = check.structural(candidate)
        require(
            st["unpopulated_pivots"] == 1
            and not any(
                st[k] for k in ("pending_recalculation", "stored_formulas", "stored_errors", "opaque_cells")
            ),
            "invalid initial pivot state",
        )
        actual = read.project(candidate)
        source, target = (sh["tables"][0] for sh in actual["sheets"])
        left = dict(actual, sheets=actual["sheets"][:1])
        read.verify_plan(left, plan, strict=True)
        shadow_check(candidate, actual, vals, kinds)
        now = target["pivot"]
        require(
            actual["sheets"][1]["name"] == title == target["name"]
            and now["empty"]
            and now["needs_initial_refresh"]
            and now["source_table"] == t.name
            and now["source_uuid"] == t.uid
            and now["refresh_uuid"] == pivot["refresh_uuid"]
            and not now["column_fields"]
            and len(now["row_fields"]) == len(now["values"]) == 1
            and now["row_fields"][0]["header"] == grouped
            and now["row_fields"][0]["grouping_code"] == 0
            and now["values"][0]["header"] == selected
            and now["values"][0]["aggregate_code"] == 2
            and pivots.resolve(source, {"row": grouped, "sum": selected}) == j,
            "incorrect pivot fields",
        )

    report = tx.save(dest, verify)
    return dict(
        report,
        created=True,
        sheets=2,
        tables=2,
        source_table=t.name,
        pivot_table=title,
        assigned_row=grouped,
        assigned_sum=selected,
        requires_manual_refresh=True,
        native_verified=False,
        next_check="Open a staged copy. Select the pivot and choose Organize > Pivot Options > Refresh. Check each group and the grand total, then save, close and reopen in Numbers.",
    )
