"""Package only the explicitly listed local source files. No upload or network."""

from __future__ import annotations

import argparse
import io
import os
import re
import sys
import zipfile
from hashlib import sha256
from pathlib import Path
from urllib.parse import unquote, urlsplit

from numbers_lab import __version__
from numbers_lab.archive import write_new
from numbers_lab.snapshot import digest_file, regular
from numbers_lab.util import dump, require

ROOT = Path(__file__).resolve().parent
BASE = "numbers-native-" + __version__
REFERENCE = "SHA256SUMS"
ROOT_FILES = """README.md AUTHORING.md CREDITS.md FEATURES.md FORMAT.md NATIVE.md REPORT.md VERIFY.md V1.1.md Guide.html
.gitignore LICENSE NOTICE.md TESTED.md docs/images/production-costs.png
build_reference.py install.py release.py verify_skill.py licenses/numbers-parser.rst
skill/numbers-native/SKILL.md skill/numbers-native/agents/openai.yaml""".split()
MODULES = """__init__ __main__ archive calculation canvas cell_formats cells chart_setup charts check comments composed
controls create custom_formats drawings edit exports features formulas functionmap functionspec graph grid
highlights linked merges motion packing pivot_create pivots proof raster read reference refresh relabel seed_setup
snapshot styles tiles trace util visibility wire workflow""".split()
DATA = "concepts.json guide.json help.json pdf.swift trials.json".split()
PLANS = """AdvancedCheck AdvancedEdited AfterEdit AfterReopen Annotations Bands CellControls Composed
ComposedEdited Controls Custom Errors FormulaCheck FormulaEdited Moves RenderCosts Rules Spans SpansEdited
Timber Types Visibility Signals SignalsAfter canvas/Objects charts/Atlas charts/Linked""".split()
ASSERTIONS = """expect/Signals expect/SignalsAfter expect/SignalsPrint expect/Base expect/CSV expect/Excel expect/PendingPivot expect/Print expect/Refreshed expect/Reopened
pivots/Records pivots/Runs pivots/Shifts pivots/ShiftTotals pivots/VendorTotals pivots/VendorPending pivots/VendorUpdated pivots/Units pivots/Value pivots/PendingValue pivots/UpdatedValue""".split()
TESTS = """__init__ test_canvas test_charts test_comments test_formulas test_motion test_native test_pivots test_pivot_create
test_reference test_refresh test_release test_setup test_tiles test_trace test_visibility test_wire test_workbooks test_results test_series""".split()


def names():
    files = [
        *ROOT_FILES,
        *("numbers_lab/" + n + ".py" for n in MODULES),
        *("numbers_lab/" + n for n in DATA),
        *("tests/" + n + ".py" for n in TESTS),
        *("examples/" + n + ".json" for n in PLANS + ASSERTIONS),
        "examples/canvas/Pattern.png",
        "examples/series.py",
        "examples/long_table.py",
        "examples/chain.py",
    ]
    require(len(files) == len(set(files)), "duplicate file in source list")
    return tuple(sorted(files))


def payloads():
    items = {}
    for key in names():
        path = ROOT / key
        require(path.resolve(strict=True) == path and not path.is_symlink(), "linked source file: " + key)
        with regular(path) as f:
            body = f.read(2 * 1024**2 + 1)
        require(len(body) <= 2 * 1024**2, "source file too large: " + key)
        if key == "docs/images/production-costs.png":
            require(
                sha256(body).hexdigest() == "33056bd24d28d559d7674760356ceceefff04b5a78268b573f97936bb4a90448",
                "unexpected sample rendering",
            )
        elif key.endswith(".png"):
            from numbers_lab.util import load

            plan = load(ROOT / "examples/canvas/Objects.json")
            photos = [x for sheet in plan["sheets"] for x in sheet["objects"] if x["kind"] == "image"]
            require(
                len(photos) == 1 and sha256(body).hexdigest() == photos[0]["sha256"], "test pattern changed"
            )
        else:
            data = body.decode("utf-8")
            require(
                not any(q in data for q in (str(ROOT), str(Path.home()) + "/")), "absolute local path: " + key
            )
        items[key] = body
    return items


def verify_links(items):
    checked = 0
    for name, body in items.items():
        if not name.endswith((".md", ".html")):
            continue
        pattern = r'href="([^"]+)"' if name.endswith(".html") else r"\]\(([^)]+)\)"
        for href in re.findall(pattern, body.decode()):
            part = urlsplit(href)
            if part.scheme:
                require(part.scheme == "https", "unexpected link scheme")
                continue
            require(not part.netloc and not part.path.startswith("/"), "external path in documentation")
            if part.path:
                key = (Path(name).parent / unquote(part.path)).as_posix()
                require(key in items, "missing link target " + key + " in " + name)
            checked += 1
    return checked


def manifest(items):
    return "".join(sha256(v).hexdigest() + "  " + k + "\n" for k, v in sorted(items.items())).encode()


def archive(items):
    stream = io.BytesIO()
    with zipfile.ZipFile(stream, "w") as bundle:
        for name, content in sorted({**items, REFERENCE: manifest(items)}.items()):
            info = zipfile.ZipInfo(BASE + "/" + name, date_time=(2026, 12, 26, 0, 0, 0))
            info.create_system = 3
            info.external_attr = 0o100600 << 16
            bundle.writestr(info, content, compress_type=zipfile.ZIP_DEFLATED, compresslevel=9)
    return stream.getvalue()


def verify(raw, items):
    expected = {BASE + "/" + k: v for k, v in {**items, REFERENCE: manifest(items)}.items()}
    with zipfile.ZipFile(io.BytesIO(raw)) as bundle:
        require(bundle.namelist() == sorted(expected), "release contents differ")
        for member in bundle.infolist():
            target = expected[member.filename]
            require(
                not member.is_dir()
                and member.external_attr >> 16 == 0o100600
                and member.file_size == len(target)
                and bundle.read(member) == target,
                "changed release member " + member.filename,
            )
    return dict(
        ok=True,
        project=BASE,
        source_files=len(items),
        archive_members=len(expected),
        local_links=verify_links(items),
        archive_bytes=len(raw),
        sha256=sha256(raw).hexdigest(),
    )


def prepare(dest=None, *, check=False):
    items = payloads()
    if check:
        require(dest is not None, "specify an existing source ZIP")
        with regular(dest) as f:
            raw = f.read(8 * 1024**2 + 1)
        require(len(raw) <= 8 * 1024**2, "unexpected source archive size")
    else:
        raw = archive(items)
        require(raw == archive(items), "nonreproducible archive")
    report = verify(raw, items)
    if dest is not None:
        require(dest.suffix.lower() == ".zip", "use a .zip file name")
        if not check:
            write_new(dest, raw)
        require(digest_file(dest) == report["sha256"], "published file differed")
        report["file"] = dest.name
    return report


if __name__ == "__main__":
    os.umask(0o077)
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("destination", type=Path, nargs="?", help="New ZIP path. Omit to validate in memory.")
    cli.add_argument(
        "--check", action="store_true", help="Compare an existing ZIP with the allowlisted source."
    )
    try:
        args = cli.parse_args()
        sys.stdout.buffer.write(dump(prepare(args.destination, check=args.check)))
    except (ValueError, OSError, zipfile.BadZipFile) as exc:
        cli.error(str(exc))
