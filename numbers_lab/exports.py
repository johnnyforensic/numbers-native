"""Read-only checks for the optional secondary exports made by Numbers."""

import csv
import io
import re
from pathlib import Path
from xml.etree import ElementTree as ET
from zipfile import ZipFile

from .archive import _zip_index
from .snapshot import fingerprint, regular
from .util import fields, require


def document(z, member):
    data = z.read(member)
    require(
        len(data) <= 32 * 1024**2 and not re.search(rb"<!DOCTYPE|<!ENTITY", data, re.I),
        "complex or oversized XML member",
    )
    return ET.fromstring(data)


def excel(path):
    ns = "{http://schemas.openxmlformats.org/spreadsheetml/2006/main}"
    with regular(path) as f, ZipFile(f) as z:
        names = _zip_index(z)
        require("xl/workbook.xml" in names, "missing spreadsheet workbook")
        titles = [s.attrib.get("name") for s in document(z, "xl/workbook.xml").iter(ns + "sheet")]
        sheets = [n for n in names if re.fullmatch(r"xl/worksheets/sheet\d+\.xml", n)]
        require(len(sheets) == len(titles) and titles, "worksheet count mismatch")
        errors = 0
        formulas = 0
        formula_cells = {}
        for name in sorted(sheets):
            xml = document(z, name)
            for c in xml.iter(ns + "c"):
                errors += c.get("t") == "e"
                if c.find(ns + "f") is not None:
                    require(c.get("r"), "formula has no cell address")
                    formulas += 1
                    formula_cells[Path(name).stem + "!" + c.get("r")] = c.findtext(ns + "v")
        charts = sum(bool(re.fullmatch(r"xl/charts/chart\d+\.xml", n)) for n in names)
        pivots = sum(bool(re.fullmatch(r"xl/pivotTables/pivotTable\d+\.xml", n)) for n in names)
        return dict(
            kind="xlsx",
            worksheets=titles,
            formulas=formulas,
            stored_errors=errors,
            charts=charts,
            pivots=pivots,
            formula_caches=formula_cells,
        )


def flat(path, kind):
    files = sorted(path.iterdir()) if path.is_dir() else [path]
    require(1 <= len(files) <= 256 and not path.is_symlink(), "choose a file or a folder of exported tables")
    shapes = {}
    tables = {}
    size = 0
    for item in files:
        if item.name == ".DS_Store":
            continue
        require(item.suffix.lower() == "." + kind, "unexpected flat file extension")
        with regular(item) as f:
            data = f.read(16 * 1024**2 + 1)
        size += len(data)
        require(len(data) <= 16 * 1024**2 and size <= 64 * 1024**2, "oversized export")
        rows = []
        for r in csv.reader(
            io.StringIO(data.decode("utf-8-sig"), newline=""),
            delimiter="," if kind == "csv" else "\t",
            strict=True,
        ):
            require(len(rows) < 100000 and len(r) <= 1024, "table dimensions exceed limit")
            rows.append(r)
        require(
            rows and len({len(r) for r in rows}) == 1 and rows[0],
            "expected a single rectangular table per file",
        )
        shapes[item.name] = [len(rows), len(rows[0])]
        tables[item.name] = rows
    require(shapes, "no tables")
    return dict(kind=kind, tables=shapes), tables


def inspect(path, kind, spec=None):
    path = Path(path)
    require(kind in ("csv", "tsv", "xlsx"), "unsupported export type")
    before = fingerprint(path)
    if kind == "xlsx":
        report = excel(path)
        if spec is not None:
            fields(spec, {"worksheets", "formulas", "stored_errors", "charts", "pivots", "formula_caches"})
            require(spec, "empty expectations")
            for k, v in spec.items():
                require(v == report[k], "mismatch for Excel " + k)
    else:
        report, tables = flat(path, kind)
        if spec is not None:
            fields(spec, {"tables", "rows"})
            require(spec and (spec.get("tables") or spec.get("rows")), "empty expectations")
            if "tables" in spec:
                require(spec["tables"] == report["tables"], "flat file shape mismatch")
            for r in spec.get("rows", []):
                fields(r, {"file", "row", "values"}, {"file", "row", "values"})
                require(
                    r["file"] in tables and type(r["row"]) is int and 1 <= r["row"] <= len(tables[r["file"]]),
                    "unknown table row",
                )
                require(tables[r["file"]][r["row"] - 1] == r["values"], "exported row differs")
    require(before == fingerprint(path), "export changed while checking")
    return dict(
        ok=True,
        sha256=before["sha256"],
        **report,
        scope="Read the exported structure and caches only. Recheck functionality and presentation in the receiving app.",
    )
