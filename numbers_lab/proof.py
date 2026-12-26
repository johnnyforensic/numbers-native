"""Inspect a native Numbers PDF export locally with Apple PDFKit. No app launch or print job."""

from __future__ import annotations

import json
import os
import subprocess
import unicodedata
from pathlib import Path

from . import check, read
from .archive import Document
from .snapshot import fingerprint, regular
from .util import fields, num, require, string
from .wire import FormatError

HERE = Path(__file__).resolve().parent


def inspect_pdf(path, folder=None, scale=1, *, with_digest=False):
    path = Path(path)
    num(scale, 1, 3, integer=True)
    require(path.suffix.lower() == ".pdf", "supply a native Numbers PDF export")
    with regular(path) as f:
        require(
            os.fstat(f.fileno()).st_size <= 256 * 1024**2 and f.read(5) == b"%PDF-",
            "invalid or oversized PDF",
        )
    before = fingerprint(path)
    argv = [
        "/usr/bin/xcrun",
        "swift",
        str(HERE / "pdf.swift"),
        str(path.resolve()),
        str(folder) if folder is not None else "-",
        str(scale),
    ]
    try:
        run = subprocess.run(argv, capture_output=True, stdin=subprocess.DEVNULL, timeout=240)
    except subprocess.TimeoutExpired as exc:
        raise FormatError("local PDFKit inspection timed out") from exc
    if run.returncode:
        reasons = {
            b"Unsupported PDF crop or media box": "PDF pages need matching crop and media boxes up to 10,000 points per side",
            b"Cannot allocate a safe page raster": "PDF raster exceeds available memory or 32 million pixels. Try --scale 1 or omit --render",
        }
        for message in run.stderr.splitlines():
            if message in reasons:
                raise FormatError(reasons[message])
        raise FormatError("PDFKit could not inspect the export. Check encryption, size, rotation and Xcode tools.")
    pages = [json.loads(r) for r in run.stdout.splitlines() if r]
    require(pages and [p["page"] for p in pages] == list(range(1, len(pages) + 1)), "incomplete PDF read")
    require(before == fingerprint(path), "PDF changed during analysis")
    return (pages, before) if with_digest else pages


def compact(text):
    return " ".join(unicodedata.normalize("NFKC", text).replace("\u00ad", "").split())


def grade(pages, spec):
    fields(spec, {"pages", "exclude", "layout", "expect"}, {"pages"})
    require(
        type(spec["pages"]) is list and len(spec["pages"]) == len(pages),
        "unexpected number of exported pages",
    )
    count = 0
    for row, page in zip(spec["pages"], pages, strict=True):
        fields(row, {"contains", "exclude", "links", "min_size", "max_size"}, {"contains"})
        content = compact(page["text"])
        for field, words, positive in [
            ("contains", row["contains"], True),
            ("exclude", row.get("exclude", []), False),
            ("exclude", spec.get("exclude", []), False),
        ]:
            require(type(words) is list and (not positive or words), "provide a list of search strings")
            for word in words:
                require(
                    (compact(string(word, multiline=True)) in content) == positive,
                    f"PDF page {page['page']} {field} failed for {word!r}",
                )
                count += 1
        if "links" in row:
            require(
                len(page["links"]) + len(page["destinations"]) == num(row["links"], 0, 100000, integer=True),
                "PDF link count differs",
            )
            count += 1
        for name, sign in [("min_size", 1), ("max_size", -1)]:
            if name in row:
                sizes = row[name]
                require(
                    type(sizes) is list
                    and len(sizes) == 2
                    and all(sign * x >= sign * num(y, 0, 10000) for x, y in zip(page["size"], sizes)),
                    "unexpected PDF page size",
                )
                count += 1
    return count


def proof(source, pdf, spec, *, render=None, scale=1, include_text=False):
    with Document(source) as d:
        original = fingerprint(source)
        state = check.structural(d)
        require(
            not state["unpopulated_pivots"],
            "refresh empty pivots in Numbers and save Work.numbers before exporting its PDF",
        )
        # Every direct transaction strips stale previews, even for a chart-only plan.
        # Their presence after a save is a prerequisite on the tested build, never proof of calculation.
        require(
            not state["proof_requires_native_save"],
            "proof needs a saved Numbers copy with current results and a native preview. "
            "Use stage SOURCE NEW_FOLDER, open NEW_FOLDER/Work.numbers in Numbers, save, reopen "
            "and export its PDF. Run proof on that saved copy. See NATIVE.md",
        )
        checks = check.assertions(read.project(d), spec["expect"]) if "expect" in spec else None
    if render is not None:
        render = Path(render)
        require(
            not render.exists()
            and not render.is_symlink()
            and render.parent.is_dir()
            and not any(
                p.suffix.lower() in (".pages", ".key", ".numbers", ".nmbtemplate", ".template")
                for p in [render.resolve(), *render.resolve().parents]
            ),
            "use a new local proof folder outside document packages",
        )
        render.mkdir(mode=0o700)
    pages, exported = inspect_pdf(pdf, render, scale, with_digest=True)
    require(spec.get("layout", "custom") in ("custom", "one_page_per_sheet"), "unsupported layout check")
    if spec.get("layout") == "one_page_per_sheet":
        require(len(pages) == state["sheets"], "expected one page per sheet")
    count = grade(pages, spec)
    info = []
    for a in pages:
        w, h = a["size"]
        bounds = [x for x in a["bounds"] if x]
        outside = sum(x < -0.5 or y < -0.5 or x + dx > w + 0.5 or y + dy > h + 0.5 for x, y, dx, dy in bounds)
        item = dict(
            page=a["page"],
            size=a["size"],
            characters=len(a["text"]),
            outlying_glyphs=outside,
            links=len(a["links"]) + len(a["destinations"]),
        )
        if include_text:
            item["text"] = a["text"]
        if render is not None:
            path = render / f"page-{a['page']:03d}.png"
            item.update(image=str(path.absolute()), sha256=fingerprint(path)["sha256"])
        info.append(item)
    require(fingerprint(source) == original, "workbook changed during proof. Save and export again")
    require(fingerprint(pdf) == exported, "PDF changed during proof. Use the matching export")
    return dict(
        ok=True,
        pdf_checks=count,
        document_checks=checks,
        pdf_sha256=exported["sha256"],
        workbook_sha256=original["sha256"],
        pages=info,
        review="Check every rendered page for clipping, axis baselines, labels, cropping and pagination. These checks cannot prove data linkage or live evaluation.",
    )
