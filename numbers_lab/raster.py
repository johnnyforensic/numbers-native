"""Local, bounded, byte-preserving PNG input. Never resolve a path from a plan."""

from __future__ import annotations

import zlib
from dataclasses import dataclass
from hashlib import sha1, sha256
from pathlib import Path
from struct import unpack

from . import drawings, graph, snapshot
from .util import require
from .wire import Message as M
from .wire import field as f
from .wire import ref

LIMIT = 8 * 1024**2
SIGNATURE = b"\x89PNG\r\n\x1a\n"


@dataclass(frozen=True)
class Raster:
    data: bytes
    width: int
    height: int

    @property
    def sha256(self):
        return sha256(self.data).hexdigest()


def inspect(data):
    require(0 < len(data) <= LIMIT and data.startswith(SIGNATURE), "expected a PNG up to 8 MiB")
    offset = 8
    parts = []
    seen = []
    while offset < len(data):
        require(offset + 12 <= len(data) and len(seen) < 2048, "truncated PNG or too many chunks")
        length, tag = unpack(">I4s", data[offset : offset + 8])
        end = offset + 8 + length
        require(
            end + 4 <= len(data)
            and zlib.crc32(data[offset + 4 : end]) == int.from_bytes(data[end : end + 4], "big"),
            "PNG length or CRC mismatch",
        )
        chunk = data[offset + 8 : end]
        if tag == b"IHDR":
            require(not seen and length == 13, "unexpected PNG header")
            w, h, bits, color, comp, filters, interlace = unpack(">IIBBBBB", chunk)
            require(
                1 <= w <= 4096 and 1 <= h <= 4096 and w * h <= 8_000_000,
                "PNG dimensions exceed the input limit",
            )
            require(
                (bits, comp, filters, interlace) == (8, 0, 0, 0) and color in (2, 6),
                "use noninterlaced RGB or RGBA 8-bit PNG",
            )
            stride = 1 + w * (3 if color == 2 else 4)
        elif tag == b"IDAT":
            require(
                seen and seen[-1] in (b"IHDR", b"sRGB", b"gAMA", b"cHRM", b"pHYs", b"IDAT"),
                "unexpected PNG image data",
            )
            parts.append(chunk)
        elif tag == b"IEND":
            require(parts and end + 4 == len(data) and length == 0, "incorrect PNG end")
        else:
            sizes = {b"sRGB": 1, b"gAMA": 4, b"cHRM": 32, b"pHYs": 9}
            require(
                seen and not parts and tag not in seen and sizes.get(tag) == length,
                "use a metadata-free PNG. Profiles, text, EXIF, animation and unknown chunks are outside scope",
            )
        seen.append(tag)
        offset = end + 4
    require(seen and seen[-1] == b"IEND", "missing PNG end")
    try:
        stream = zlib.decompressobj()
        raw = stream.decompress(b"".join(parts), stride * h + 1)
    except zlib.error as error:
        raise ValueError("invalid PNG image data") from error
    require(
        len(raw) == stride * h
        and stream.eof
        and not stream.unused_data
        and not stream.unconsumed_tail
        and all(v < 5 for v in raw[::stride]),
        "invalid PNG rows",
    )
    return Raster(data, w, h)


def load(path):
    with snapshot.regular(Path(path)) as file:
        return inspect(file.read(LIMIT + 1))


def embed(tx, im, oid):
    require(tx.created, "embed only on create")
    existing = {m.get(1) for m in map(M, tx.meta.all(4))}
    aid = max(existing | {0}) + 1
    require(aid < 1_000_000, "unexpected resource identifier")
    label = "Figure-" + im.sha256[:12]
    name = label + f"-{aid}.png"
    member = "Data/" + name
    require(member not in tx.d.source and member not in tx.extras, "image name collision")
    tx.extras[member] = im.data
    size = drawings.point(im.width, im.height)
    # SHA-1 here is the file format's legacy resource checksum. Plans use SHA-256.
    entry = (
        f(1, aid) + f(2, sha1(im.data, usedforsecurity=False).digest()) + f(3, label + ".png") + f(4, name)
    )
    entry += f(10, f(100, f(1, size) + f(3, 0) + f(5, 0) + f(7, 0))) + f(18, len(im.data))
    tx.meta = graph.add(tx.meta, 4, entry)
    tx.parts[1] = graph.add(tx.parts[1], 7, ref(aid) + f(2, ref(oid) + f(2, 1)))
    return aid


def resolve(sheets, bindings):
    required = {
        spec["asset"] for sheet in sheets for spec in sheet.get("objects", []) if spec["kind"] == "image"
    }
    require(required == set(bindings), "give exactly one --asset NAME=PATH for each image name")
    total = 0
    result = {}
    for key, path in bindings.items():
        im = load(path)
        total += len(im.data)
        require(total <= 32 * 1024**2, "image inputs exceed 32 MiB")
        result[key] = im
    return result
