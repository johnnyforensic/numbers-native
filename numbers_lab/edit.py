"""Conservative edit transactions. Every operation has an explicit source and cell precondition."""

from __future__ import annotations

import struct
from collections import Counter, defaultdict
from dataclasses import replace

from . import calculation, cells, formulas, grid, read, styles, tiles
from . import cell_formats as fmt
from .archive import Document
from .check import structural
from .formulas import address, encode, parse, parse_address
from .graph import Transaction
from .snapshot import fingerprint
from .util import fields, require, string
from .wire import Message as M
from .wire import field as f
from .wire import ref


def split(v):
    if isinstance(v, dict) and "formula" in v:
        prediction = cells.prediction(v)
        return string(v["formula"], limit=1500), prediction
    cells.literal(v)
    return None, v


def matches(cell, value, ctx, cs, pos):
    expression, expected = split(value)
    require(
        read.match_value(cell, expected),
        "old or resulting value mismatch at " + ctx.name + "::" + address(*pos),
    )
    if expression is None:
        require("formula" not in cell, "expected a literal, found a formula")
    else:
        node = parse(expression, ctx, cs)
        require(
            cell.get("formula", {}).get("canonical")
            and cell["formula"].get("expression") == "=" + node.display(ctx),
            "formula precondition or result mismatch at " + address(*pos),
        )


def ordinary(tx, t, *, allow_long=False, allow_rule_inputs=False):
    m = tx.body(t["model_id"], 6001)
    require(
        not t["locked"]
        and not t.get("pivot")
        and not t.get("categories")
        and not t["merge_ranges"]
        and not m.sub(47, 2).all(3)
        and not t["filtered_rows"]
        and not t.get("sort_order_code")
        and not t.get("sort_rules")
        and not t["hidden_columns"]
        and not t["hidden_rows"],
        "locked, pivot, grouped, merged, hidden, sorted or filtered table",
    )
    require(
        not any(
            t.get(k)
            for k in (
                "filter",
                "column_filter",
                "filtered_columns",
                "unresolved_visibility",
                "multiple_visibility_states",
                "pivot_hidden_rows",
                "pivot_hidden_columns",
                "group_visibility",
            )
        ),
        "filter or hidden-state rule present. Use the app",
    )
    if m.rid(38):
        filters = tx.body(m.rid(38))
        require(
            not filters.get(1) and not filters.get(2) and not filters.all(3) and not filters.all(7),
            "filter rule present. Use the app",
        )
    if t["highlight_specs"]:
        # A literal input can change without replacing any conditional owner or predicate.
        # Rebuilding a formula graph or touching the styled cells themselves remains out of scope.
        ruled = [c for c in t["cells"] if "highlight_rule_id" in c]
        require(
            allow_rule_inputs
            and len({c["highlight_rule_id"] for c in ruled}) == t["highlight_specs"]
            and all(c.get("highlighting", {}).get("cache_consistent") is True for c in ruled)
            and any("formula" in c for c in ruled),
            "use Numbers to edit a table with unknown, stale or non-formula highlighting",
        )
    if allow_long and t["rows"] > tiles.STRIDE:
        require(
            t["rows"] <= grid.LIMIT[0]
            and t["columns"] <= grid.LIMIT[1]
            and not t["control_specs"]
            and not t["comment_entries"]
            and len(m.sub(4, 1).refs(2)) == 1
            and len(m.sub(4).refs(2)) == 1,
            "use a plain table up to 4096 × 128 with unsegmented headers",
        )
        tiles.directory(tx, t["model_id"])
    else:
        require(
            t["tiles"] == 1 and t["rows"] <= tiles.STRIDE and t["columns"] <= grid.LIMIT[1],
            "this operation needs one v5 tile up to 256 × 128",
        )
    require(not any(c["kind"] == "opaque" for c in t["cells"]), "unrecognized cells in edited table")
    return m


def editable_programs(tx, cs, tabs, owners):
    """Rebuild only the strictly recognizable subset of ordinary dependency maps."""
    require(
        len(tx.d.of_kind(6001)) == len(cs) == len(owners) and not tx.d.of_kind(5021),
        "use the app to rewrite formulas with charts, hidden models or pivots",
    )
    engine = tx.body(calculation.anchor(tx.d))
    require(all(x.n == 1 for x in engine.sub(7).fields), "external formula references")
    programs = defaultdict(dict)
    for t in cs:
        table = tabs[t.uid]
        ordinary(tx, table)
        owner = tx.body(owners[t.uid], 4008)
        require(
            owner.get(4) is not None
            and owner.get(5) is not None
            and not owner.sub(10).raw
            and not owner.sub(16).raw
            and not owner.sub(7).all(1)
            and not owner.sub(8).all(1)
            and not owner.sub(14).all(2),
            "unsupported spill, error, history or reference graph",
        )
        for cell in table["cells"]:
            if "formula" not in cell:
                continue
            form = cell["formula"]
            require(form["canonical"], "existing formula is beyond the supported compiler")
            pos = parse_address(cell["address"])
            require(pos[0] >= t.hr and pos[1] >= t.hc, "header formula")
            programs[t.uid][pos] = parse(form["expression"], t, cs)
        known = {(x.get(2), x.get(1)) for x in map(M, owner.sub(4).all(1))}
        tiled = {
            (x.get(2), x.get(1)) for oid in owner.sub(13).refs(1) for x in map(M, tx.body(oid, 4009).all(4))
        }
        require(known == tiled == programs[t.uid].keys(), "unrecognized formula graph")
    return programs


class Existing(cells.Pool):
    def __init__(self, tx, oid, typ, tag, used):
        super().__init__(tx, oid, typ, tag, fresh=False)
        require(0 < self.next < 2**32, "invalid dictionary counter")
        self.counts.update({key: m.get(2, 0) for key, m in self.old.items()})
        require(
            self.counts == used and all(self.counts.values()),
            "dictionary reference count differs from stored cells",
        )
        require(
            all(all(f.n in (1, 2, tag) for f in m.fields) for m in self.old.values()),
            "extended data list is read-only",
        )

    def discard(self, key):
        require(self.counts[key] > 0, "invalid data-list usage")
        self.counts[key] -= 1


POOL = {4: (1, 3, (3,)), 5: (4, 4, (5, 6)), 6: (3, 5, (9,)), 22: (2, 6, (13, 14, 15, 16, 17, 18))}


class Editor:
    def __init__(self, tx, t, table):
        self.tx = tx
        self.ctx = t
        self.table = table
        self.model = ordinary(tx, table, allow_long=True, allow_rule_inputs=True)
        self.store = self.model.sub(4)
        self.large = t.rows > tiles.STRIDE
        self.tid = tiles.directory(tx, table["model_id"])[0] if self.large else self.store.sub(3, 1).rid(2)
        self.tile = tx.body(self.tid, 6002)
        require(
            (self.large or self.store.sub(3, 1).get(1) == 0)
            and self.tile.get(6) == 5
            and self.tile.get(1, 0) == self.tile.get(2, 0) == self.tile.get(3, 0) == 0,
            "unsupported tile encoding",
        )
        self.rows = {i: (row, data) for _, i, row, data in cells.tile_rows(tx.d, self.model)}
        self.original = {i: dict(data) for i, (row, data) in self.rows.items()}
        self.pools = {}
        self.created_styles = {}
        self.changed = set()

    def pool(self, tag):
        if tag not in self.pools:
            typ, key, bits = POOL[tag]
            used = Counter()
            for row in self.original.values():
                for raw in row.values():
                    slots = fmt.unpack(raw)
                    for n in bits:
                        if n in slots:
                            used[fmt.get_slot(slots, n)] += 1
            self.pools[tag] = Existing(self.tx, self.store.rid(tag), typ, key, used)
        return self.pools[tag]

    def drop(self, bits, n):
        if n in bits:
            tag = next(t for t, (_, _, ns) in POOL.items() if n in ns)
            self.pool(tag).discard(fmt.get_slot(bits, n))
            del bits[n]

    def paint(self, bits, pos, options):
        i, j = pos
        t = self.ctx
        role = 1 if i < t.hr else 3 if i >= t.rows - t.fr else 2 if j < t.hc else 0
        for bit, tag, kind in ((5, 18, 6004), (6, 24, 2022)):
            parent = self.model.rid(tag + role)
            if bit in bits:
                parent = M(self.pool(5).values[fmt.get_slot(bits, bit)]).get(1)
            m = styles.style_body(options, bit, parent, self.tx.body(1).rid(4))
            if m is None:
                continue
            if m.raw not in self.created_styles:
                self.created_styles[m.raw] = styles.add_style(self.tx, parent, kind, m)
            self.drop(bits, bit)
            fmt.put_slot(bits, bit, self.pool(5).intern(ref(self.created_styles[m.raw])))

    def set(self, pos, op, tree):
        i, j = pos
        t = self.ctx
        require(i >= t.hr and j >= t.hc, "edit a body or footer cell. Use the app for headers")
        row, data = self.rows.setdefault(i, (None, {}))
        old = data.get(j)
        h = bytearray(old[:8] if old else b"\x05" + b"\0" * 7)
        bits = fmt.unpack(old) if old else {}
        require(
            h[4] == 0
            and h[1] in (0, 2, 3, 5, 6, 7, 10)
            and not set(bits) - {0, 1, 2, 3, 5, 6, 9, 12, 13, 14, 15, 16, 17, 18, 19},
            "unsupported type, control, formula error or cell extension",
        )
        if self.table["highlight_specs"]:
            require(
                "set" in op and "style" not in op and "format" not in op and 9 not in bits and tree is None,
                "edit only a plain literal input on a table with formula highlighting",
            )
        typ = h[1]
        if "set" in op or "format" in op:
            expression, value = split(op.get("set", op["expect"]))
            new, x = cells.literal(value, formula_result=expression is not None)
            if "set" in op:
                self.drop(bits, 9)
                if expression:
                    require(tree is not None, "program missing")
                    fmt.put_slot(bits, 9, self.pool(6).intern(encode(tree, t, pos)))
            if 3 in bits:
                self.drop(bits, 3)
            for bit in (0, 1, 2, 12):
                bits.pop(bit, None)
            if not new:
                require("format" not in op, "format a nonempty value")
                h[1] = 0
            else:
                explicit = "format" in op
                if not explicit:
                    require(
                        typ in (0, new) or typ == 10 and new == 2,
                        "preserve the scalar kind or provide an explicit format",
                    )
                    if new == 2 and (typ == 10 or typ == 0 and 14 in bits):
                        new = 10
                    if not typ and set(bits) & fmt.BIT_NAMES.keys():
                        require(fmt.SLOT[new][0] in bits, "incompatible blank format")
                if explicit or fmt.SLOT[new][0] not in bits:
                    if explicit:
                        require(op["format"] is not None and new != 6, "choose a compatible explicit type")
                        for n in fmt.BIT_NAMES:
                            self.drop(bits, n)
                    fresh = cells.encode_cell(
                        value,
                        self.pool(4),
                        self.pool(22),
                        op.get("format"),
                        formula_key=fmt.get_slot(bits, 9) if expression else None,
                    )
                    h[1] = fresh[1]
                    h[6:8] = fresh[6:8]
                    bits.update(fmt.unpack(fresh))
                else:
                    h[1] = new
                    fmt.put_slot(bits, 12, fmt.SLOT[new][3])
                    if new in (2, 10):
                        bits[0] = formulas.num_bytes(x)
                    elif new in (6, 7):
                        bits[1] = struct.pack("<d", float(x))
                    elif new == 5:
                        bits[2] = struct.pack("<d", x)
                    elif new == 3:
                        fmt.put_slot(bits, 3, self.pool(4).intern(x.encode("utf8")))
        if "style" in op:
            self.paint(bits, pos, op["style"])
        raw = fmt.pack_cell(h, bits) if bits else None
        require(raw != old, "operation made no change at " + address(i, j))
        if raw is None:
            data.pop(j, None)
        else:
            data[j] = raw
        self.changed.add(i)

    def flush(self):
        for tag, pool in self.pools.items():
            refs = None
            if tag == 5:
                refs = [M(v).get(1) for k, v in pool.values.items() if pool.counts[k] > 0]
            pool.write(refs=refs)
        groups = {i // tiles.STRIDE: [] for i in self.changed}
        diff = [Counter(), Counter()]
        for i, (row, data) in sorted(self.rows.items()):
            group, offset = divmod(i, tiles.STRIDE)
            if group not in groups:
                continue
            output = groups[group]
            if i not in self.changed:
                output.append(row)
                continue
            old = self.original.get(i, {})
            if old.keys() == data.keys() and all(len(old[j]) == len(data[j]) for j in data):
                output.append(row.put(6, b"".join(data[j] for j in sorted(data))))
                continue
            if row:
                require(
                    row.get(3) == (b"\x04" + b"\0" * 11) * len(old)
                    and row.get(4) == cells.packed_row(offset, old, row).get(4),
                    "nonempty legacy storage cannot be resized",
                )
            else:
                require(not self.tile.get(8), "new row in a wide tile")
            if data:
                output.append(cells.packed_row(offset, data, row))
            diff[0][i] = len(data) - len(old)
            for j in set(data) ^ set(old):
                diff[1][j] += 1 if j in data else -1
        if self.large:
            tiles.publish(self.tx, self.table["model_id"], groups)
        else:
            output = groups[0]
            self.tx.update(self.tid, self.tile.put(4, len(output)).replace(5, output))
        for delta, ids in zip(diff, (self.store.sub(1).refs(2), self.store.refs(2))):
            if not any(delta.values()):
                continue
            oid = calculation.one(ids, "unsegmented header bucket")
            m = self.tx.body(oid, 6006)
            rows = {v.get(1): v for v in map(M, m.all(2))}
            for k, v in delta.items():
                if not v:
                    continue
                x = rows.get(k, M(ref(k) + f(2, 0, 5) + f(3, 0) + f(4, 0)))
                n = x.get(4, 0) + v
                require(n >= 0, "negative sparse cell count")
                rows[k] = x.put(4, n)
            self.tx.update(oid, m.replace(2, [rows[k] for k in sorted(rows)]))


def patch(source, plan, dest):
    fields(plan, {"source_sha256", "edits"}, {"source_sha256", "edits"})
    require(type(plan["edits"]) is list and 0 < len(plan["edits"]) <= 4096, "use 1 to 4096 cell edits")
    before = fingerprint(source)
    require(before["sha256"] == plan["source_sha256"], "source fingerprint mismatch. Inspect a new snapshot")
    with Document(source) as d:
        report = structural(d)
        require(not d.opaque and not report["opaque_cells"], "opaque records are read-only")
        tx = Transaction(d)
        require(tx.before == before, "source changed during initial read")
        b = read.project(d, hashes=True)
        tabs = {t["uid"]: t for sh in b["sheets"] for t in sh["tables"]}
        require(not report["stored_errors"], "repair existing formula errors in Numbers before patching")
        require(
            all(
                c["formula"].get("canonical")
                for t in tabs.values()
                if "pivot" not in t
                for c in t["cells"]
                if "formula" in c
            ),
            "existing formula has an unrecognized program or reference history. Use Numbers",
        )
        indexes = {u: read.values_by_address(t) for u, t in tabs.items()}
        cs = []
        for t in read.contexts(d):
            labels = (
                tuple(indexes[t.uid].get(address(t.hr - 1, j), {}).get("value") for j in range(t.cols))
                if t.hr
                else ()
            )
            cs.append(replace(t, labels=labels))
        ctx = {t.uid: t for t in cs}
        owners = calculation.roots(d)
        editors = {}
        operations = {}
        programs = None
        for x in plan["edits"]:
            fields(
                x,
                {"sheet", "table", "cell", "expect", "set", "style", "format"},
                {"sheet", "table", "cell", "expect"},
            )
            require({"set", "style", "format"} & set(x), "specify set, style or format")
            t = read.find_table(b, x["sheet"], x["table"])
            u = t["uid"]
            pos = parse_address(x["cell"])
            c = ctx[u]
            c.bound(pos)
            require((u, pos) not in operations, "duplicate edit address")
            require(u in owners, "missing ordinary table calculation owner")
            old = indexes[u].get(address(*pos), {"kind": "blank"})
            matches(old, x["expect"], c, cs, pos)
            tree = None
            if "set" in x:
                expression, _ = split(x["set"])
                if "formula" in old or expression is not None:
                    if programs is None:
                        programs = editable_programs(tx, cs, tabs, owners)
                    if expression is None:
                        programs[u].pop(pos)
                    else:
                        tree = parse(expression, c, cs)
                        formulas.dependencies(tree, c)
                        require(tree.tag != "ref" or tree.v[3] is None, "raw ranges can spill")
                        programs[u][pos] = tree
            if u not in editors:
                editors[u] = Editor(tx, c, t)
            editors[u].set(pos, x, tree)
            operations[u, pos] = x
        for e in editors.values():
            e.flush()
        if programs is not None:
            formulas.validate_graph({(u, p): tree for u, z in programs.items() for p, tree in z.items()})
            calculation.install(tx, cs, programs, owners, reset=True)
        else:
            pending = {}
            for u, t in tabs.items():
                if "pivot" in t:
                    continue
                coords = [parse_address(k) for k, v in indexes[u].items() if "formula" in v]
                if coords:
                    require(u in owners, "missing formula owner")
                    pending[tx.body(owners[u]).get(2)] = coords
            calculation.invalidate(tx, pending)

        def verify(candidate):
            structural(candidate)
            out = read.project(candidate, hashes=True)
            after = {t["uid"]: read.values_by_address(t) for s in out["sheets"] for t in s["tables"]}
            require(after.keys() == indexes.keys(), "table set changed")
            for u, items in indexes.items():
                for a in items.keys() | after[u].keys():
                    if (u, parse_address(a)) in operations:
                        continue
                    require(items.get(a) == after[u].get(a), "untargeted cell changed at " + a)
            for (u, pos), x in operations.items():
                item = after[u].get(address(*pos), {"kind": "blank"})
                matches(item, x.get("set", x["expect"]), ctx[u], cs, pos)
                if "style" in x:
                    for k, v in x["style"].items():
                        actual = item.get("style", {}).get(k)
                        require(
                            actual == (v.upper() if k in ("color", "fill") else v), "style mismatch for " + k
                        )
                if "format" in x:
                    _, v = split(x.get("set", x["expect"]))
                    require(
                        item.get("data_format")
                        == fmt.decode(fmt.encode(x["format"], cells.literal(v, formula_result="formula" in item)[1])),
                        "format mismatch",
                    )

        info = tx.save(dest, verify)
        pivot = [t["name"] for t in tabs.values() if "pivot" in t]
        return dict(
            info,
            edited_cells=len(operations),
            rewrote_formulas=programs is not None,
            pivots_to_refresh_in_numbers=pivot,
            charts_to_verify_in_numbers=[
                x["id"] for sh in b["sheets"] for x in sh["objects"] if x["kind"] == "chart"
            ],
            native_recalculation_required=True,
            native_verified=False,
        )
