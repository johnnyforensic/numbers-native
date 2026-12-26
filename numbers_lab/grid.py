"""Native Numbers axes and header registries, adapted from the local Pages lab."""

from __future__ import annotations

from collections import defaultdict
from unicodedata import normalize
from uuid import uuid5

from .util import flag, require
from .wire import Message, field

LIMIT = (4096, 128)
MAX_POSITIONS = 524288


def pair(raw):
    m = Message(raw)
    return m.get(2), m.get(1)


def axis(m, n):
    """Physical UUID storage is sorted by high then low word, independent of display order."""
    values = m.all(n)
    order = m.packed(n + 1)
    inverse = m.packed(n + 2)
    size = len(values)
    require(
        0 < size <= max(LIMIT)
        and sorted(order) == sorted(inverse) == list(range(size))
        and all(order[j] == i for i, j in enumerate(inverse))
        and sorted(values, key=pair) == values
        and len(set(values)) == size,
        "unsupported row or column identity index",
    )
    return [values[j] for j in inverse]


def resize_axis(m, n, size, namespace):
    values = axis(m, n)[:size]
    for j in range(len(values), size):
        # This private table namespace is part of the pinned layout. The
        # extension is deterministic, just like the identities in the seed.
        u = uuid5(namespace, f"axis-{n}-{j}").int
        values.append(field(1, u & ((1 << 64) - 1)) + field(2, u >> 64))
    order = sorted(range(size), key=lambda i: pair(values[i]))
    inverse = [0] * size
    for stored, logical in enumerate(order):
        inverse[logical] = stored
    result = m.replace(n, [values[i] for i in order]).replace(n + 1, order).replace(n + 2, inverse)
    require(axis(result, n) == values, "failed table axis round trip")
    return result


def settings(spec, nr, nc):
    from .util import num

    hr = num(spec.get("header_rows", 1), 0, min(nr - 1, 5), integer=True)
    hc = num(spec.get("header_columns", 1), 0, min(nc - 1, 5), integer=True)
    fr = num(spec.get("footer_rows", 0), 0, min(nr - hr - 1, 5), integer=True)
    repeat = flag(spec.get("repeat_headers", True))
    return hr, hc, fr, repeat


def header_keys(grid, header_columns, header_rows=1):
    for i, row in enumerate(grid):
        for j in range(len(row) if i < header_rows else header_columns):
            yield i, j, row[j]


def members(axes, hr, hc):
    return sorted(axis(axes, 4)[:hr], key=pair), sorted(axis(axes, 1)[:hc], key=pair)


def index_all(entries):
    """The cross-table 6365 registry groups a label by table, column and row UUID."""
    targets = defaultdict(lambda: defaultdict(lambda: defaultdict(list)))
    for axes, link, grid, hc, hr in entries:
        cols, rows = axis(axes, 1), axis(axes, 4)
        require((len(grid), len(grid[0])) == (len(rows), len(cols)), "table axis sizes disagree")
        require((link.all(5), link.all(6)) == members(axes, hr, hc), "header identity mismatch")
        for i, j, text in header_keys(grid, hc, hr):
            if text is None:
                continue
            require(type(text) is str and text and text.strip() == text, "table headers need trimmed text")
            for key in dict.fromkeys(normalize("NFC", text.lower()).split()):
                targets[key][link.get(1)][cols[j]].append(rows[i])
    if not targets:
        return None
    base = max(link.sub(2).get(2) for _, link, _, _, _ in entries) + 1
    ids = {key: i + base for i, key in enumerate(targets)}
    rows = []
    for key, tables in sorted(targets.items()):
        owners = []
        for name, columns in sorted(tables.items(), key=lambda entry: pair(entry[0])):
            positions = []
            for col, row_list in sorted(columns.items(), key=lambda entry: pair(entry[0])):
                row_data = b"".join(field(2, row) for row in sorted(row_list, key=pair))
                positions.append(field(1, field(1, col) + row_data))
            owners.append(field(1, field(1, name) + field(2, b"".join(positions))))
        rows.append(field(1, key) + field(2, field(2, ids[key]) + field(3, 1)) + field(3, b"".join(owners)))
    return Message().put(1, min(targets)).put(2, max(targets)).replace(3, rows)


def coordinates(rows, cols, hc, hr=1):
    return [(row, col) for row in range(hr) for col in range(hc, cols)] + [
        (row, col) for row in range(hr, rows) for col in range(hc)
    ]


def set_bounds(root, nr, nc, hr, hc, fr):
    for n in (7, 8):
        for k in (2, 3):
            values = (0, 0, nc - 1, nr - 1) if k == 2 else (hc, hr, nc - 1, nr - 1 - fr)
            bounds = root.sub(n, k)
            for idx, v in enumerate(values, 1):
                bounds = bounds.put(idx, v)
            root = root.within((n,), lambda x: x.put(k, bounds))
    return root
