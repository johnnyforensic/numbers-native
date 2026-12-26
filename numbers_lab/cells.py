"""Version-5 Numbers storage, sparse tile indexing and typed scalar construction."""

from __future__ import annotations

import re
import struct
from collections import Counter
from decimal import Decimal
from hashlib import sha256

from . import cell_formats as fmt
from . import controls, custom_formats, tiles
from .formulas import address, decimal_value, decode, encode, num_bytes
from .util import fields, require, string
from .wire import Message as M
from .wire import field as f
from .wire import ref, scalar


def chunks(row, ncols):
    data = row.get(6)
    offsets = row.get(7)
    require(
        row.get(5) == 5
        and isinstance(data, bytes)
        and isinstance(offsets, bytes)
        and len(offsets) % 2 == 0
        and len(offsets) <= 2 * 4096,
        "malformed v5 cell table",
    )
    scale = 4 if row.get(8) else 1
    cols = [(j, n * scale) for j, (n,) in enumerate(struct.iter_unpack("<H", offsets)) if n != 65535]
    require(
        len(cols) == row.get(2) and (not cols and not data or cols and cols[0][1] == 0),
        "invalid row count/offsets",
    )
    for i, (c, off) in enumerate(cols):
        end = cols[i + 1][1] if i + 1 < len(cols) else len(data)
        require(c < ncols and 0 <= off < end <= len(data), "invalid cell extent")
        yield c, data[off:end]


def tile_rows(d, model):
    nr, nc = model.get(6), model.get(7)
    require(0 < nr <= 1000000 and 0 < nc <= 1024, "unsupported dimensions")
    ts = model.sub(4, 3)
    stride = ts.get(2, 256)
    require(1 <= stride <= 65536, "invalid storage stride")
    seen = set()
    for entry in map(M, ts.all(1)):
        idx = entry.get(1)
        tid = entry.rid(2)
        tile = d.body(tid, 6002)
        require(idx not in seen and isinstance(idx, int) and tile.get(6) == 5, "legacy or duplicate tile")
        seen.add(idx)
        rows = set()
        for row in map(M, tile.all(5)):
            i = row.get(1)
            absolute = idx * stride + i
            require(i < stride and absolute < nr and i not in rows, "invalid table row")
            rows.add(i)
            yield tid, absolute, row, dict(chunks(row, nc))


def packed_row(index, cells, template=None):
    data = bytearray()
    legacy = bytearray()
    width = 255 if template is None else len(template.get(7)) // 2
    wide = bool(template and template.get(8))
    require(0 < width <= 1024, "invalid row offset width")
    lo = [65535] * width
    hi = lo.copy()
    for c, raw in sorted(cells.items()):
        require(
            c < width and len(raw) % 4 == 0 and 0 < len(raw) < 65536, "cell exceeds column or offset limit"
        )
        divisor = 4 if wide else 1
        require(len(data) // divisor < 65535 and len(legacy) // divisor < 65535, "row buffer too large")
        lo[c] = len(legacy) // divisor
        hi[c] = len(data) // divisor
        legacy.extend(b"\x04" + b"\0" * 11)
        data.extend(raw)
    offsets = struct.Struct("<" + str(width) + "H")
    row = template or M()
    return (
        row.put(1, index)
        .put(2, len(cells))
        .put(3, bytes(legacy))
        .put(4, offsets.pack(*lo))
        .put(5, 5)
        .put(6, bytes(data))
        .put(7, offsets.pack(*hi))
    )


def tables(d, store):
    out = {}
    for tag in (4, 5, 6, 12, 16, 17, 18, 19, 20, 21, 22):
        oid = store.rid(tag)
        if oid is None:
            continue
        m = d.body(oid, 6005)
        entries = {}
        lists = [m] + [d.body(i) for i in m.refs(4)]
        for source in lists:
            for x in map(M, source.all(3)):
                key = x.get(1)
                require(type(key) is int and key not in entries, "ambiguous local dictionary key")
                entries[key] = x
        out[tag] = entries
    return out


def read_one(raw, lookups, ctx, pos, contexts, d=None, *, include_hash=False):
    out = {"address": address(*pos)}
    if include_hash:
        out["cell_sha256"] = sha256(raw).hexdigest()
    try:
        slot = fmt.unpack(raw)
        kind = raw[1]
    except (ValueError, TypeError, IndexError):
        out.update(kind="opaque", sha256=sha256(raw).hexdigest())
        return out

    def get(i):
        return fmt.get_slot(slot, i)

    def entry(tag, bit):
        x = lookups.get(tag, {}).get(get(bit))
        require(x is not None, f"missing data list {tag} key {get(bit)} in {ctx.name}::{address(*pos)}")
        return x

    if kind == 0:
        out["kind"] = "blank"
    elif kind == 1:
        out["kind"] = "covered"
    elif kind in (2, 10) and 0 in slot:
        out.update(kind="currency" if kind == 10 else "number", value=str(decimal_value(slot[0])))
    elif kind == 3 and 3 in slot:
        out.update(kind="text", value=entry(4, 3).string(3))
    elif kind == 6 and 1 in slot and scalar(slot[1]) in (0.0, 1.0):
        out.update(kind="boolean", value=bool(scalar(slot[1])))
    elif (kind == 5 and 2 in slot) or (kind == 7 and 1 in slot):
        out.update(fmt.temporal(kind, raw))
    elif kind == 8:
        out["kind"] = "error"
        if 11 in slot:
            out["error_key"] = get(11)
    elif kind == 9 and 4 in slot:
        rid = entry(17, 4).rid(9)
        out.update(kind="rich_text", rich_id=rid)
        if d and rid in d.objects and d.objects[rid].kind == 6218:
            story = d.body(rid).rid(1)
            if story in d.objects and d.objects[story].kind == 2001:
                out["value"] = b"".join(d.body(story).all(3)).decode("utf8")
    else:
        out.update(kind="opaque", cell_type=kind, sha256=sha256(raw).hexdigest())
    if 9 in slot:
        source = entry(6, 9)
        require(source.get(5) is not None, "missing formula program")
        out["formula"] = decode(source.get(5), ctx, pos, contexts)
        out["cached"] = True
    if 10 in slot:
        spec = entry(21, 10).sub(12)
        out["control"] = controls.describe(d, spec, get(10))
    if 19 in slot:
        out["comment_id"] = entry(19, 19).rid(10)
    if 7 in slot:
        from .highlights import describe

        out["highlight_rule_id"] = entry(18, 7).rid(4)
        describe(raw, lookups.get("highlights", {}), out)
    if 5 in slot or 6 in slot:
        out["style_ids"] = [entry(5, k).rid(4) for k in (5, 6) if k in slot]
        if d:
            from .styles import describe, inherited

            cache = lookups.setdefault("style_cache", {})
            key = tuple(out["style_ids"])
            if key not in cache:
                cache[key] = (describe(d, key), inherited(d, key))
            out["style"], defaults = cache[key]
            if defaults:
                out["inherited_style"] = defaults
    formats = {get(i): entry(22, i).get(6) for i in fmt.BIT_NAMES if i in slot}
    out.update(fmt.describe(raw, formats, lookups.get("custom")))
    if kind == 0 and formats:
        out["blank_formats"] = [fmt.decode(x) for x in formats.values()]
    return out


class Pool:
    """Build a new dictionary or append to an existing one without renumbering retained keys."""

    def __init__(self, tx, oid, typ, tag, *, fresh=True):
        self.tx = tx
        self.oid = oid
        self.tag = tag
        self.m = tx.body(oid, 6005)
        require(self.m.get(1) == typ and not self.m.all(4), "unrecognized data list or segmented dictionary")
        self.values = {}
        self.ids = {}
        self.counts = Counter()
        self.old = {}
        self.next = 1 if fresh else self.m.get(2)
        if not fresh:
            for e in map(M, self.m.all(3)):
                key = e.get(1)
                data = e.get(tag)
                require(
                    key not in self.values and 0 < key < self.next and data is not None,
                    "invalid existing list",
                )
                self.old[key] = e
                self.ids.setdefault(data, key)
                self.values[key] = data

    def intern(self, raw):
        if raw not in self.ids:
            self.ids[raw] = self.next
            self.values[self.next] = raw
            self.next += 1
        key = self.ids[raw]
        self.counts[key] += 1
        return key

    def write(self, *, refs=None):
        rows = []
        for key, raw in self.values.items():
            n = self.counts[key]
            if not n:
                continue
            if key in self.old:
                rows.append(self.old[key].put(2, n))
            else:
                rows.append(ref(key) + f(2, n) + f(self.tag, raw))
        self.tx.update(self.oid, self.m.put(2, self.next).replace(3, rows), refs=refs)


def literal(value, *, formula_result=False):
    """An explicit zero-length formula string is a value. A missing prediction is never inferred."""
    if value is None:
        return 0, None
    if type(value) is bool:
        return 6, value
    if type(value) in (int, float, Decimal):
        raw = num_bytes(value)
        return 2, decimal_value(raw)
    if isinstance(value, str):
        return 3, string(value, multiline=True, limit=32000, allow_empty=formula_result)
    fields(value, {"date", "duration", "number"})
    require(len(value) == 1, "one value type per cell")
    if "date" in value:
        return 5, fmt.date_number(value["date"])
    if "duration" in value:
        return 7, fmt.duration_number(value["duration"])
    v = value["number"]
    require(
        type(v) is str and re.fullmatch(r"-?(?:0|[1-9]\d{0,33})(?:\.\d{1,34})?", v),
        "use an exact decimal string",
    )
    return 2, decimal_value(num_bytes(v))


def prediction(spec):
    """Require an explicit typed forecast, preserving the distinction between empty text and null."""
    fields(spec, {"formula", "expected"}, {"formula", "expected"})
    v = spec["expected"]
    require(v is not None, 'supply an explicit expected result. Use "" for computed empty text, never null')
    literal(v, formula_result=True)
    return v


def encode_cell(value, strings, formats, format_spec=None, *, formula_key=None, style=None, control=None):
    typ, x = literal(value, formula_result=bool(formula_key))
    bits = {}
    header = bytearray(8)
    header[0] = 5
    if typ == 0:
        require(not formula_key and control is None, "a formula needs a typed expected result")
        if not style and format_spec is None:
            return None
        if format_spec is not None:
            fmt_raw = fmt.encode(format_spec)
            kind = fmt.decode(fmt_raw)["kind"]
            effective = {"currency": 10, "date": 5, "duration": 7, "text": 3}.get(kind, 2)
            slot, mask, _, category = fmt.SLOT[effective]
            header[6] = mask
            if effective == 10:
                header[7] = 8
            fmt.put_slot(bits, slot, formats.intern(fmt_raw))
    else:
        explicit = format_spec is not None
        if typ == 2:
            bits[0] = num_bytes(x)
            fmt_raw = fmt.encode(format_spec) if explicit else fmt.DEFAULT
            kind = fmt.decode(fmt_raw)["kind"]
            require(fmt.KINDS.get(kind) == "decimal", "numeric value needs a numeric format")
            if kind == "currency":
                typ = 10
        elif typ == 3:
            require(
                not explicit or format_spec in ("text", {"kind": "text"}), "text value needs a text format"
            )
            fmt.put_slot(bits, 3, strings.intern(x.encode("utf8")))
            fmt_raw = ref(260)
        elif typ == 6:
            require(not explicit, "Boolean has an automatic format")
            bits[1] = struct.pack("<d", int(x))
            fmt_raw = ref(1)
        elif typ == 5:
            bits[2] = struct.pack("<d", x)
            fmt_raw = fmt.encode(
                format_spec
                if explicit
                else {
                    "kind": "date",
                    "pattern": "yyyy-MM-dd H:mm:ss" if "T" in value["date"] else "yyyy-MM-dd",
                }
            )
            require(fmt.decode(fmt_raw)["kind"] == "date", "choose a date format")
            explicit = True
        elif typ == 7:
            bits[1] = struct.pack("<d", x)
            fmt_raw = fmt.encode(format_spec if explicit else "duration", x)
            require(fmt.decode(fmt_raw)["kind"] == "duration", "choose a duration format")
            explicit = True
        slot, mask, _, category = fmt.SLOT[typ]
        header[1] = typ
        header[6] = mask if explicit else 0
        if typ == 10:
            header[7] = 8
        fmt.put_slot(bits, 12, category)
        fmt.put_slot(bits, slot, formats.intern(fmt_raw))
        if formula_key:
            fmt.put_slot(bits, 9, formula_key)
    for n, v in (style or {}).items():
        fmt.put_slot(bits, n, v)
    if control is not None:
        fmt.put_slot(bits, 10, control)
    return fmt.pack_cell(header, bits)


def expand(spec, shape):
    require(isinstance(spec, dict), "expected a map of cell ranges")
    out = {}
    for label, value in spec.items():
        require(value is not None, "empty range option")
        for p in fmt.rectangle(label, shape):
            require(p not in out, "overlapping ranges in one option")
            out[p] = value
    return out


def write_grid(tx, mid, model, t, grid, programs, spec):
    store = model.sub(4)
    strings = Pool(tx, store.rid(4), 1, 3)
    formats = Pool(tx, store.rid(22), 2, 6)
    formulas = Pool(tx, store.rid(6), 3, 5)
    styles = Pool(tx, store.rid(5), 4, 4)
    control_pool = Pool(tx, store.rid(21), 12, 12)
    menus = {}
    used = {}
    from .styles import style_slots

    shape = (t.rows, t.cols)
    fmt_map = expand(spec.get("formats", {}), shape)
    style_map = expand(spec.get("styles", {}), shape)
    interactions = expand(spec.get("controls", {}), shape)
    highlights = {}
    if "highlights" in spec:
        from .highlights import install

        highlights = install(tx, t, model, spec["highlights"], grid, programs)
    groups = {0: []}
    row_counts = Counter()
    col_counts = Counter()
    tile_id = store.sub(3, 1).rid(2)
    tile = tx.body(tile_id, 6002)
    require(len(store.sub(3).all(1)) == 1 and tile.get(6) == 5, "expected a single v5 tile")
    for i, values in enumerate(grid):
        cells = {}
        for j, v in enumerate(values):
            p = (i, j)
            key = None
            if p in programs:
                key = formulas.intern(encode(programs[p], t, p))
            st = style_slots(tx, model, p, style_map[p], styles, used) if p in style_map else None
            custom = custom_formats.recognized(fmt_map.get(p))
            raw = encode_cell(
                v, strings, formats, None if custom else fmt_map.get(p), formula_key=key, style=st
            )
            if custom:
                definition = fmt_map[p]
                require(
                    i >= t.hr
                    and j >= t.hc
                    and i < t.rows - t.fr
                    and not key
                    and raw
                    and raw[1] == custom_formats.TYPE[custom_formats.CODES[definition["kind"]]],
                    "custom format needs a matching unmerged body literal",
                )
                h = bytearray(raw[:8])
                bits = fmt.unpack(raw)
                bit, mask, _, _ = fmt.SLOT[raw[1]]
                h[4] = 2
                h[6] |= mask
                formats.counts[fmt.get_slot(bits, bit)] -= 1
                fmt.put_slot(bits, bit, formats.intern(custom_formats.encode(tx, definition, create=True)))
                raw = fmt.pack_cell(h, bits)
            if p in highlights:
                require(
                    raw and p not in interactions and not custom,
                    "highlight only ordinary cells without custom formats or controls",
                )
                bits = fmt.unpack(raw)
                fmt.put_slot(bits, 7, highlights[p][0])
                fmt.put_slot(bits, 8, highlights[p][1])
                raw = fmt.pack_cell(raw[:8], bits)
            if p in interactions:
                require(
                    i >= t.hr and j >= t.hc and i < t.rows - t.fr and not key and p not in fmt_map,
                    "controls need ordinary body literals with no separate number format",
                )
                raw = controls.apply(tx, control_pool, formats, menus, raw, interactions[p], v)
            if raw is None:
                continue
            cells[j] = raw
            row_counts[i] += 1
            col_counts[j] += 1
        if cells:
            group, offset = divmod(i, tiles.STRIDE)
            groups.setdefault(group, []).append(packed_row(offset, cells))
    if t.rows <= tiles.STRIDE:
        tx.update(tile_id, tile.put(4, len(groups[0])).replace(5, groups[0]))
    else:
        tiles.publish(tx, mid, groups)
    strings.write()
    formats.write()
    formulas.write()
    control_pool.write(refs=list(menus.values()))
    styles.write(refs=[M(v).get(1) for v in styles.values.values()])
    for oid, sizes, counts in [
        (store.sub(1).rid(2), spec["_heights"], row_counts),
        (store.rid(2), spec["_widths"], col_counts),
    ]:
        header = tx.body(oid, 6006)
        parts = [ref(j) + f(2, z, 5) + f(3, 0) + f(4, counts[j]) for j, z in enumerate(sizes)]
        tx.update(oid, header.replace(2, parts))
    return row_counts
