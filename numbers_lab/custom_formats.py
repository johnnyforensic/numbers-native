"""Document-local custom cell formats adapted from the local Pages format lab.

A 222 carries parallel UUID and definition vectors. A table's 6005 entries point
to the UUID, so a change can affect several cells and several tables. Only
measured, single-token/short date patterns have a writer. Preserve every other
definition and its relative position, including dormant definitions.
"""

from __future__ import annotations

import re
from hashlib import sha256
from uuid import UUID, uuid5

from .util import fields, require, string
from .wire import FormatError, Message, field, ref

CODES = {"custom_number": 270, "custom_text": 271, "custom_date": 272}
TYPE = {270: 2, 271: 3, 272: 5}
BASE = {270: "#,###", 271: "\ue421", 272: "MMM d, y"}
NAMESPACE = UUID("53957bec-5502-5d6a-bd10-78b391f13dad")
STANDARD = {
    "automatic",
    "number",
    "currency",
    "percentage",
    "fraction",
    "numeral system",
    "scientific",
    "text",
    "date & time",
    "duration",
    "create custom format…",
}


def recognized(spec):
    return isinstance(spec, dict) and isinstance(spec.get("kind"), str) and spec["kind"] in CODES


def definition(spec):
    keys = {"kind", "name", "suffix"}
    fields(spec, keys, keys)
    require(recognized(spec), "choose a supported custom format kind")
    code = CODES[spec["kind"]]
    name = string(spec["name"], limit=48)
    literal = string(spec["suffix"], limit=24)
    require(
        re.fullmatch(r"[A-Za-z][A-Za-z0-9 ._-]*", name)
        and name == name.strip()
        and name.casefold() not in STANDARD,
        "use a distinct simple format name",
    )
    require(
        re.fullmatch(r" [A-Za-z]+(?: [A-Za-z]+)*", literal),
        "use a space and a short alphabetic unit or label",
    )
    pattern = BASE[code] + (literal if code == 271 else "'" + literal + "'")
    props = ref(code) + field(5, int(code == 270)) + field(6, 0) + field(11, 4294967293)
    props += field(18, pattern) + field(19, 1.0, 1) + field(20, 0)
    props += b"".join(field(n, 0) for n in (27, 28, 29, 30))
    props += field(31, len(literal) if code != 272 else 0)
    props += b"".join(field(n, 0) for n in (34, 35, 36)) + field(37, int(code != 271))
    return field(1, name) + field(2, code) + field(3, props) + field(5, code)


def describe(raw):
    item = Message(raw)
    code = item.get(2)
    try:
        name = item.string(1)
        pattern = item.sub(3).string(18)
        token = BASE[code]
        require(pattern.startswith(token), "different token")
        tail = pattern[len(token) :]
        kind = next(k for k, v in CODES.items() if v == code)
        spec = dict(kind=kind, name=name, suffix=tail if code == 271 else tail[1:-1])
        if definition(spec) == raw:
            return spec
    except (ValueError, TypeError, AttributeError, KeyError, StopIteration):
        pass
    return dict(kind="unmodeled", code=code if type(code) is int else None, sha256=sha256(raw).hexdigest())


def record(d, tx=None):
    oid = d.body(1).sub(8).rid(12)
    if not oid:
        return None
    return tx.get(oid) if tx else d.objects.get(oid)


def entries(r):
    require(r and r.kind == 222 and len(r.payloads) == 1, "missing custom format registry")
    m = r.body
    keys, values = m.all(1), m.all(2)
    require(len(keys) == len(values) == len(set(keys)) and len(keys) <= 2048, "bad custom format registry")
    for key in keys:
        u = Message(key)
        require(
            [f.n for f in u.fields] == [1, 2]
            and all(f.wire == 0 for f in u.fields)
            and (u.get(1) or u.get(2)),
            "unexpected custom format identifier",
        )
    return dict(zip(keys, values, strict=True))


def registry(d, tx=None):
    r = record(d, tx)
    if not r:
        return {}
    try:
        return {k: describe(v) for k, v in entries(r).items()}
    except (FormatError, KeyError, IndexError, TypeError, ValueError):
        return {}


def report(d):
    r = record(d)
    if not r or not r.payloads[0]:
        return []
    specs = registry(d)
    if not specs:
        return [dict(kind="unmodeled", sha256=sha256(r.payloads[0]).hexdigest())]
    return sorted(specs.values(), key=lambda x: (x.get("name", ""), x.get("sha256", "")))


def slot(key, code):
    return ref(code) + field(41, key)


def resolve(raw, definitions):
    """Report a modeled definition only with a full byte-for-byte round trip."""
    from .cell_formats import decode

    m = Message(raw)
    if m.get(1) in TYPE and m.get(41) in definitions:
        key = m.get(41)
        fmt = definitions[key]
        if recognized(fmt) and raw == slot(key, CODES[fmt["kind"]]):
            return dict(fmt)
    return decode(raw)


def controlled(tx):
    r = record(tx.d, tx)
    pairs = entries(r)
    require(
        len(tx.d.of_kind(222)) == 1
        and not r.infos[0].packed(5)
        and not r.infos[0].packed(6)
        and all(f.n in (1, 2) and f.wire == 2 for f in r.body.fields),
        "use Numbers for a layered custom registry",
    )
    result = {}
    for key, raw in pairs.items():
        fmt = describe(raw)
        require(
            recognized(fmt) and fmt["name"].casefold() not in result,
            "resolve the unmodeled or ambiguous custom format in Numbers",
        )
        result[fmt["name"].casefold()] = (key, fmt)
    return r, result


def encode(tx, spec, create=False):
    body = definition(spec)
    r, result = controlled(tx)
    name = spec["name"].casefold()
    if name in result:
        key, old = result[name]
        require(old == spec, "that name already has a different definition, choose a different name")
    else:
        require(create and len(result) < 128, "missing custom format or catalog is full")
        # Document-local deterministic IDs allow independent replay.
        uid = uuid5(NAMESPACE, body.hex()).bytes
        key = ref(int.from_bytes(uid[:8], "little")) + field(2, int.from_bytes(uid[8:], "little"))
        require(key not in r.body.all(1), "identifier collision")
        m = r.body.replace(1, [*r.body.all(1), key]).replace(2, [*r.body.all(2), body])
        tx.update(r.oid, m)
    return slot(key, CODES[spec["kind"]])
