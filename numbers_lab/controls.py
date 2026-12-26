"""Numbers cell interactions, measured with 16.0 synthetic values. Pop-ups use plain text only."""

from decimal import Decimal

from . import cell_formats as fmt
from .util import enum, fields, num, require, string
from .wire import Message as M
from .wire import field as f
from .wire import ref, scalar

NAMES = {4: "stepper", 5: "slider", 6: "rating", 7: "popup", 8: "checkbox"}
CODES = {v: k for k, v in NAMES.items()}


def describe(d, spec, key):
    code = spec.get(1)
    out = {"interaction": code, "name": NAMES.get(code, "unmodeled"), "key": key}
    for n, k in ((3, "minimum"), (4, "maximum"), (5, "increment")):
        if spec.get(n) is not None:
            out[k] = scalar(spec.get(n))
    if spec.rid(6):
        oid = spec.rid(6)
        out["popup_id"] = oid
        out["start_with_first"] = bool(spec.get(7))
        if d and oid in d.objects and d.objects[oid].kind == 6206:
            items = []
            for m in map(M, d.body(oid).all(2)):
                if m.get(1) == 1:
                    continue
                if m.get(1) == 5 and m.get(5):
                    items.append(m.sub(5).string(1))
                else:
                    items.append({"unmodeled": True, "type": m.get(1)})
            out["choices"] = items
    return out


def validate(spec, value):
    if type(spec) is str:
        spec = {"kind": spec}
    fields(spec, {"kind", "minimum", "maximum", "increment", "choices"}, {"kind"})
    name = enum(spec["kind"], CODES)
    allowed = {"kind"}
    if name == "checkbox":
        require(type(value) is bool, "checkbox requires true or false")
    elif name == "popup":
        allowed.add("choices")
        options = spec.get("choices")
        require(type(options) is list and 2 <= len(options) <= 100, "choose two to 100 text options")
        labels = [string(x, limit=250) for x in options]
        require(
            len(set(labels)) == len(labels) and value in labels,
            "choose a unique text list containing the cell value",
        )
    else:
        if name == "rating":
            num(value, 0, 5, integer=True)
            low, high, inc = 0, 5, 1
        else:
            allowed.update(("minimum", "maximum", "increment"))
            low = num(spec.get("minimum", 0), -1000000, 1000000)
            high = num(spec.get("maximum", 100), -1000000, 1000000)
            inc = num(spec.get("increment", 1), 0.0001, 1000000)
            require(low < high and (high - low) / inc <= 100000, "invalid control range")
            num(value, low, high)
            a, b, c, v = map(lambda x: Decimal(str(x)), (low, high, inc, value))
            require(not (b - a) % c and not (v - a) % c, "value and bounds must align with increment")
    fields(spec, allowed)
    return name, spec


def option(x):
    raw = f(1, x) + f(2, ref(260)) + f(4, 0) + f(5, 0) + f(6, 0)
    return ref(5) + f(5, raw)


def apply(tx, pool, formats, models, raw, spec, value):
    name, opts = validate(spec, value)
    require(raw and raw[1] in (2, 3, 6), "interaction requires a typed scalar")
    h = bytearray(raw[:8])
    bits = fmt.unpack(raw)
    desc = ref(CODES[name])
    if name == "popup":
        labels = tuple(opts["choices"])
        if labels not in models:
            payload = M().replace(2, [ref(1), *(option(x) for x in labels)])
            models[labels] = tx.insert(6206, payload, pool.oid)
        desc += f(6, ref(models[labels])) + f(7, 1)
        h[6] = 128
    elif name == "checkbox":
        h[6] = 32
    else:
        low, high, inc = (
            (0, 5, 1)
            if name == "rating"
            else (opts.get("minimum", 0), opts.get("maximum", 100), opts.get("increment", 1))
        )
        desc += f(3, low, 1) + f(4, high, 1) + f(5, inc, 1)
        h[6] = 1
    if name in ("rating", "checkbox"):
        bit = 18 if name == "checkbox" else 13
        formats.counts[fmt.get_slot(bits, bit)] -= 1
        fmt.put_slot(bits, bit, formats.intern(ref(263 if name == "checkbox" else 267)))
    fmt.put_slot(bits, 10, pool.intern(desc))
    return fmt.pack_cell(h, bits)
