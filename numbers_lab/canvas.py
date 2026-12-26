"""Construct ordinary text boxes, filled shapes and PNG drawings on a Blank sheet."""

from __future__ import annotations

import re
from hashlib import sha256
from math import isclose, sqrt
from urllib.parse import urlsplit

from . import calculation as ca
from . import drawings as dr
from . import graph, raster, styles
from .util import enum, fields, flag, num, paint, require, string
from .wire import Message as M
from .wire import Record, ref, scalar
from .wire import field as f

KINDS = ("text", "rectangle", "rounded", "ellipse", "image")
BASE = {"kind", "box", "alt", "link", "locked"}
TEXT = {"text", "size", "bold", "italic", "align", "color"}
GUARDS = {2011: ((6,), (1, 1, 12), (1, 1, 13)), 3005: ((1, 12), (1, 13))}


def validate(spec):
    require(type(spec) is dict, "object specification")
    k = enum(spec.get("kind"), KINDS)
    if k == "image":
        fields(spec, BASE | {"asset", "sha256"}, {"kind", "box", "asset", "sha256", "alt"})
        require(
            re.fullmatch(r"[a-zA-Z][a-zA-Z0-9._-]{0,63}", string(spec["asset"]))
            and re.fullmatch(r"[a-f0-9]{64}", string(spec["sha256"])),
            "give an image name and its lowercase SHA-256",
        )
    else:
        fields(spec, BASE | TEXT | {"fill"} | ({"radius"} if k == "rounded" else set()), {"kind", "box"})
        if k == "text" or (set(spec) & TEXT):
            require("\t" not in string(spec.get("text"), limit=2048), "use one paragraph with no tabs")
        if "fill" in spec:
            paint(spec["fill"])
        if "size" in spec:
            num(spec["size"], 6, 96)
        if "bold" in spec:
            flag(spec["bold"])
        if "italic" in spec:
            flag(spec["italic"])
        if "align" in spec:
            enum(spec["align"], ("left", "right", "center"))
        if "color" in spec:
            paint(spec["color"])
    if "alt" in spec:
        string(spec["alt"], limit=1024)
    if "locked" in spec:
        flag(spec["locked"])
    if "link" in spec:
        url = string(spec["link"], limit=2048)
        parsed = urlsplit(url)
        require(
            url.isascii()
            and re.fullmatch(r"https://[A-Za-z0-9.-]+(?:/[A-Za-z0-9._~/-]*)?", url)
            and parsed.hostname
            and re.fullmatch(r"(?:[a-z0-9][a-z0-9-]{0,61}[a-z0-9]?\.)+[a-z]{2,63}", parsed.hostname),
            "use an explicit HTTPS destination with a plain host and simple path only",
        )
    box = dr.box(spec["box"], (24, 18))
    if k == "rounded":
        num(spec.get("radius", min(12, min(box[2:]) / 4)), 1, min(box[2:]) / 2)
    return box


def proto(kind):
    base = graph.record(kind, M(), 1, version=b"\x0a\x01\x00" if kind == 3097 else b"\x01\x00\x05")
    if kind not in GUARDS:
        return base
    info = base.infos[0].replace(4, [f(1, f(1, bytes(path))) + f(3, 1) for path in GUARDS[kind]])
    return Record(base.header.replace(2, [info]), base.payloads)


def style_id(tx, label, kind):
    ids = [m.rid(2) for m in map(M, tx.body(tx.body(1).rid(4), 401).all(2)) if m.string(1) == label]
    key = ca.one(ids, "local drawing style " + label)
    require(tx.get(key).kind == kind, "unexpected local drawing style")
    return key


def graphic_style(tx, spec):
    sr = tx.body(1).rid(4)
    base = style_id(tx, "textbox-0-shapestyle" if spec["kind"] == "text" else "shape-0-shapestyle", 2025)
    if "fill" not in spec:
        return base
    label = "numbers-canvas-" + str(tx.high + 1)
    original = tx.get(base)
    m = original.body.within((1, 1), lambda b: b.put(2, label)).within(
        (1, 11), lambda p: p.put(1, f(1, paint(spec["fill"])))
    )
    oid = tx.insert(2025, m, sr, proto=original, refs=tx.refs(base), assign_uuid=True)
    root = graph.add(graph.add(tx.body(sr, 401), 1, ref(oid)), 2, f(1, label) + f(2, ref(oid)))
    tx.update(sr, root, refs=[*tx.refs(sr), oid])
    return oid


def story(tx, spec, style):
    master = tx.body(1).rid(4)
    paragraph = tx.body(style, 2025).sub(11).rid(10)
    require(tx.get(paragraph).kind == 2022, "drawing has no default paragraph style")
    lst = style_id(tx, "text-0-liststyle-None", 2023)
    options = {k: v for k, v in spec.items() if k in TEXT - {"text"}}
    if options:
        body = styles.style_body(options, 6, paragraph, master)
        paragraph = styles.add_style(tx, paragraph, 2022, body)
    text = spec.get("text", "")

    def run(value):
        return f(1, ref(0) + f(2, value))

    zero = f(1, ref(0) + f(2, 0) + f(3, 0))
    body = (
        f(2, ref(master))
        + (f(3, text) if text else b"")
        + f(5, run(ref(paragraph)))
        + f(6, zero)
        + f(7, run(ref(lst)))
    )
    body += f(10, 1) + f(14, zero) + (f(19, run("en")) if text else b"") + f(24, zero) + f(28, f(1, ref(0)))
    return tx.insert(2001, M(body), 1, proto=proto(2001), refs=[paragraph, lst], assign_uuid=True)


def path(w, h, ellipse=False):
    # Four cubic arcs for an ellipse, shared with the local Pages drawing convention.
    def command(op, *points):
        return f(1, ref(op) + b"".join(f(2, dr.point(*p)) for p in points))

    if ellipse:
        a, b = w / 2, h / 2
        t = 4 * (sqrt(2) - 1) / 3
        begin = command(1, (a, 0))
        mid = (
            command(4, (a * (1 + t), 0), (w, b * (1 - t)), (w, b))
            + command(4, (w, b * (1 + t)), (a * (1 + t), h), (a, h))
            + command(4, (a * (1 - t), h), (0, b * (1 + t)), (0, b))
            + command(4, (0, b * (1 - t)), (a * (1 - t), 0), (a, 0))
        )
    else:
        begin = command(1, (0, 0))
        mid = command(2, (w, 0)) + command(2, (w, h)) + command(2, (0, h))
    return begin + mid + command(5) + begin


def source(spec, w, h):
    kind = spec["kind"]
    start = ref(0) + f(2, 0)
    if kind == "rounded":
        radius = spec.get("radius", min(12, min(w, h) / 4))
        return start + f(4, ref(0) + f(2, radius, 5) + f(3, dr.point(w, h)) + f(4, 1))
    return start + f(5, f(2, dr.point(w, h)) + f(3, path(w, h, kind == "ellipse")))


def base_drawable(tx, sid, spec, coords):
    image = spec["kind"] == "image"
    x, y, w, h = coords
    geometry = f(1, dr.point(x, y)) + f(2, dr.point(w, h)) + f(3, 3) + f(4, 0, 5)
    wrap = ref(4) + f(2, 2) + f(3, 1) + f(4, 12, 5) + f(5, 0.5, 5) + f(6, 0)
    title, caption = [tx.insert(3097, M(), 1, proto=proto(3097), assign_uuid=True) for _ in range(2)]
    body = f(1, geometry) + f(2, ref(sid)) + f(3, wrap)
    if "link" in spec:
        body += f(4, spec["link"])
    body += f(5, int(spec.get("locked", False))) + f(7, int(image))
    if "alt" in spec:
        body += f(8, spec["alt"])
    body += f(10, ref(title)) + f(11, ref(caption)) + f(12, 0) + f(13, 0)
    return body, [caption, title]


def author(tx, sid, spec, coords, assets):
    x, y, w, h = coords
    oid = tx.alloc()
    draw, refs = base_drawable(tx, sid, spec, coords)
    data = []
    if spec["kind"] == "image":
        i = assets[spec["asset"]]
        require(i.sha256 == spec["sha256"], "image SHA-256 mismatch")
        require(abs(h - w * i.height / i.width) <= 0.1, "use the PNG aspect ratio")
        kind = 3005
        style = style_id(tx, "image-0-imageStyle", 3016)
        refs.append(style)
        aid = raster.embed(tx, i, oid)
        m = f(1, draw) + f(3, ref(style)) + f(4, dr.point(w, h)) + f(7, 0) + f(9, dr.point(i.width, i.height))
        m += f(11, ref(aid)) + f(18, 0) + f(19, path(i.width, i.height))
        data.append(aid)
    else:
        kind = 2011
        style = graphic_style(tx, spec)
        content = story(tx, spec, style)
        refs.extend([style, content])
        shape = f(1, draw) + f(2, ref(style)) + f(3, source(spec, w, h)) + f(6, 0, 5)
        m = f(1, shape) + f(2, ref(content)) + f(4, ref(content)) + f(6, int(spec["kind"] == "text"))
    tx.insert(kind, M(m), 1, proto=proto(kind), refs=refs, assign_uuid=True, oid=oid, data=data)
    dr.attach(tx, sid, oid)


def install(tx, sheets, contexts, specs, spots, bindings):
    assets = raster.resolve(sheets, bindings)
    count = 0
    for sid, sheet in zip(tx.body(1).refs(1), sheets, strict=True):
        frames = dr.table_frames(sheet["name"], contexts, specs, spots)
        for chart in sheet.get("charts", []):
            dr.reserve(
                frames, chart["box"], (32, 52, 16, 75 if chart["type"].startswith("interactive") else 40)
            )
        for spec in sheet.get("objects", []):
            coords = validate(spec)
            dr.reserve(frames, coords)
            author(tx, sid, spec, coords, assets)
            count += 1
    return count


def describe(d, r, drawable, result):
    s = r.body
    if drawable.get(8):
        result["alt"] = drawable.string(8)
    if drawable.get(4):
        result["link"] = drawable.string(4)
    if drawable.rid(6):
        result["comment_id"] = drawable.rid(6)
    if r.kind == 2011:
        result["text_box"] = bool(s.get(6))
        src = s.sub(1, 3)
        if src.get(4) and src.sub(4).get(1) == 0:
            result["path_kind"] = "rounded"
            result["radius"] = scalar(src.sub(4).get(2))
        if src.get(5):
            ops = [M(i).get(1) for i in src.sub(5, 3).all(1)]
            result["path_kind"] = "bezier"
            if ops in ([1, 4, 4, 4, 4, 5, 1], [1, 2, 2, 2, 5, 1]):
                result["path_operations"] = ops
        style = s.sub(1).rid(2)
        if style in d.objects and d.objects[style].kind == 2025:
            fill = d.body(style).sub(1, 11, 1)
            if fill.get(1):
                result["fill"] = styles.rgb(fill.sub(1))
        if result.get("story"):
            para = d.body(result["story"]).sub(5, 1).rid(2)
            if para in d.objects:
                result["first_paragraph_style"] = {
                    **styles.inherited(d, [para]),
                    **styles.describe(d, [para]),
                }
    if r.kind == 3005:
        aid = s.rid(11)
        media = d.media().get(aid)
        if media and media["available"]:
            result["embedded_sha256"] = sha256(d.read(media["member"])).hexdigest()
        result["natural_size"] = [scalar(s.sub(9).get(k)) for k in (1, 2)]
    if r.kind == 3007:
        result.update(
            audio_only=bool(s.get(9)),
            streaming=bool(s.get(18)),
            loop=s.get(24),
            has_remote_url=bool(s.get(17)),
            autoplay=bool(s.get(8)),
        )
    if r.kind == 3008:
        result["children"] = s.refs(2)


def verify(sheet, specification):
    if "objects" not in specification:
        return 0
    actual = [o for o in sheet["objects"] if o["kind"] != "chart"]
    require(len(actual) == len(specification["objects"]), "sheet object count changed")
    for s, o in zip(specification["objects"], actual, strict=True):
        coords = validate(s)
        require(
            all(isclose(a, b, abs_tol=0.01) for a, b in zip(coords, o["position"] + o["size"], strict=True)),
            "object geometry changed",
        )
        require(
            o.get("locked") == s.get("locked", False)
            and o.get("alt") == s.get("alt")
            and o.get("link") == s.get("link"),
            "object lock, alternative text or link changed",
        )
        if s["kind"] == "image":
            require(o.get("embedded_sha256") == s["sha256"], "embedded PNG changed")
            continue
        require(
            o.get("text_box") == (s["kind"] == "text") and o.get("text") == s.get("text", ""),
            "drawing text or type changed",
        )
        if s["kind"] == "rounded":
            require(
                o.get("path_kind") == "rounded"
                and isclose(o["radius"], s.get("radius", min(12, min(coords[2:]) / 4)), abs_tol=0.01),
                "rounded geometry changed",
            )
        else:
            ops = [1, 4, 4, 4, 4, 5, 1] if s["kind"] == "ellipse" else [1, 2, 2, 2, 5, 1]
            require(o.get("path_operations") == ops, "unexpected path commands")
        if "fill" in s:
            require(o.get("fill") == s["fill"].upper(), "object fill changed")
        for key in TEXT - {"text"}:
            if key in s:
                require(
                    o.get("first_paragraph_style", {}).get(key)
                    == (s[key].upper() if key == "color" else s[key]),
                    "object text style changed " + key,
                )
    return len(actual)
