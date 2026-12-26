"""Entry point helpers for controlled private copies, diagnosis and validation."""

from __future__ import annotations

import platform
import plistlib
import sys
from collections import Counter
from decimal import Decimal
from pathlib import Path

from . import (
    __version__,
    calculation,
    check,
    create,
    formulas,
    read,
    reference,
    snapshot,
)
from .archive import Document
from .util import load, require

ROOT = Path(__file__).resolve().parent.parent


def doctor():
    bundle = reference.APP / "Contents/Info.plist"
    meta = plistlib.loads(bundle.read_bytes()) if bundle.is_file() else {}
    version = meta.get("CFBundleShortVersionString")
    build = meta.get("CFBundleVersion")
    system = Path("/System/Library/CoreServices/SystemVersion.plist")
    osmeta = plistlib.loads(system.read_bytes()) if system.is_file() else {}
    controls = []
    if (create.SEED_DIR / "manifest.json").is_file():
        for i in range(1, create.MAX_TABLES + 1):
            try:
                with create.seed(i) as seed:
                    require(len(read.contexts(seed)) == i, "seed slots mismatch")
                controls.append(i)
            except (ValueError, OSError):
                pass
    from . import linked

    charts = []
    if (linked.DIR / "manifest.json").is_file():
        for kind in sorted(linked.CODES):
            try:
                with linked.control(kind) as donor:
                    if (
                        calculation.one(donor.of_kind(5021), "chart control").body.sub(10000).get(1)
                        == linked.CODES[kind]
                    ):
                        charts.append(kind)
            except (ValueError, OSError):
                pass
    from . import pivot_create

    pivot_ready = False
    if (pivot_create.DIR / "manifest.json").is_file():
        try:
            with pivot_create.control() as d:
                pivot_create.validate(d)
                pivot_ready = True
        except (ValueError, OSError, TypeError, LookupError):
            pass
    skill = Path.home() / ".codex/skills/numbers-native"
    names = ["SKILL.md", "agents/openai.yaml"]
    installed = all(
        (skill / n).is_file()
        and (ROOT / "skill/numbers-native" / n).is_file()
        and (skill / n).read_bytes() == (ROOT / "skill/numbers-native" / n).read_bytes()
        for n in names
    )
    pointer = skill / "lab.txt"
    installed = (
        installed
        and pointer.is_file()
        and not pointer.is_symlink()
        and pointer.read_bytes() == (str(ROOT) + "\n").encode()
    )
    return dict(
        version=__version__,
        python=platform.python_version(),
        executable=sys.executable,
        host=platform.system(),
        macOS=osmeta.get("ProductVersion"),
        os_build=osmeta.get("ProductBuildVersion"),
        architecture=platform.machine(),
        app=str(reference.APP) if meta else None,
        bundle_id=meta.get("CFBundleIdentifier"),
        app_version=version,
        app_build=build,
        app_matches_tested_build=(version, build) == ("16.0", "7052.0.68"),
        verified_local_table_slots=controls,
        ready_to_create=len(controls) == create.MAX_TABLES,
        verified_chart_controls=charts,
        ready_to_chart=len(charts) == len(linked.CODES),
        ready_to_create_pivot=pivot_ready,
        skill_matches_lab=installed,
        functions=reference.summary(),
        guide_topics=len(reference.data("guide")),
        native_verification="Requires a separate authorized Numbers session on a disposable copy.",
    )


def stage(source, folder):
    source, folder = Path(source), Path(folder)
    with Document(source) as d:
        report = check.structural(d)
    info = snapshot.snapshot(source, folder)
    baseline = folder / "source.numbers"
    work = folder / "Work.numbers"
    before = snapshot.fingerprint(baseline)
    snapshot.duplicate(baseline, work, before)
    require(snapshot.fingerprint(work) == before, "working copy differs from the saved baseline")
    snapshot.snapshot(source, folder, verify=True)
    return dict(
        **info,
        sha256=before["sha256"],
        baseline=str(baseline.absolute()),
        work=str(work.absolute()),
        structural=report,
        proof_steps=[
            "Open only Work.numbers in Numbers. Verify calculations and refresh pivots separately.",
            "Save the working copy in Numbers, reopen it and export the PDF from that copy.",
            "Run audit on the source and stage folder, then check Work.numbers --settled.",
            "Run proof on the saved Work.numbers and its PDF with --expect.",
        ],
        open_in_numbers_only=str(work.absolute()),
    )


def evidence(source, folder):
    folder = Path(folder)
    sealed = snapshot.snapshot(source, folder, verify=True)
    with Document(folder / "source.numbers") as a, Document(folder / "Work.numbers") as b:
        result = dict(baseline=sealed, work=check.structural(b), changes=check.compare(a, b))
    snapshot.snapshot(source, folder, verify=True)
    return result


def lint(plan, detail=False, *, assets=None, _seed_root=None):
    """Compile in a private temporary directory. Include all validations used by actual creation."""
    from tempfile import TemporaryDirectory

    with TemporaryDirectory(prefix="numbers-plan-") as tmp:
        path = Path(tmp) / "Trial.numbers"
        info = create.create(plan, path, assets=assets, _seed_root=_seed_root)
        with Document(path) as doc:
            checks = check.structural(doc)
            book = read.project(doc)
            programs = []
            names = Counter()
            for sh in book["sheets"]:
                for t in sh["tables"]:
                    for cell in t["cells"]:
                        if "formula" not in cell:
                            continue
                        p = cell["formula"]
                        programs.append(
                            dict(
                                sheet=sh["name"],
                                table=t["name"],
                                cell=cell["address"],
                                expression=p.get("expression"),
                                canonical=p.get("canonical"),
                            )
                        )
            with create.seed(info["tables"], _seed_root) as d:
                trees = create.plan_tables(plan, d)[5]
                for table in trees.values():
                    for tree in table.values():
                        names.update(n.v for n in tree.walk() if n.tag == "call")
            out = dict(
                ok=True,
                sheets=info["sheets"],
                tables=info["tables"],
                formulas=len(programs),
                function_calls=dict(sorted(names.items())),
                checks=checks,
                warning="Expected values are supplied by the plan. Test a changed input and reopen in Numbers.",
            )
            if detail:
                out["programs"] = programs
            return out


def view(
    doc, *, detail, hashes=False, sheet=None, table=None, region=None, formulas_only=False, errors_only=False
):
    book = read.project(doc, detail=detail, hashes=hashes)
    if sheet is not None:
        book["sheets"] = [
            calculation.one((sh for sh in book["sheets"] if sh.get("name") == sheet), "sheet with this name")
        ]
    if sheet is not None or errors_only or formulas_only:
        # A scoped cell read must not return unrelated archive-level URLs or filenames.
        book["hyperlinks"] = (
            len(book["hyperlinks"]) if type(book["hyperlinks"]) is list else book["hyperlinks"]
        )
        book["media_count"] = len(book.pop("media"))
        book["custom_format_count"] = len(book.pop("custom_formats"))
    if table is not None or errors_only or formulas_only:
        for sh in book["sheets"]:
            sh["objects"] = []
    if table is not None:
        require(sheet is not None, "--table needs --sheet")
        book["sheets"][0]["tables"] = [read.find_table(book, sheet, table)]
    if region is not None:
        from .cell_formats import rectangle

        require(table is not None, "--range needs --sheet and --table")
        t = book["sheets"][0]["tables"][0]
        stored = read.values_by_address(t)
        items = []
        for pos in rectangle(region, (t["rows"], t["columns"])):
            addr = formulas.address(*pos)
            items.append(stored.get(addr, {"address": addr, "kind": "blank", "stored": False}))
            require(len(items) <= 100000, "range output limit")
        t["cells"] = items
    if formulas_only or errors_only:
        for sh in book["sheets"]:
            for t in sh["tables"]:
                t["cells"] = [
                    c
                    for c in t["cells"]
                    if (not formulas_only or "formula" in c) and (not errors_only or c["kind"] == "error")
                ]
    book["sha256"] = snapshot.fingerprint(doc.path)["sha256"]
    return book


def verify(doc, *, spec=None, expect=None, settled=False, strict=False):
    out = check.structural(doc)
    out["sha256"] = snapshot.fingerprint(doc.path)["sha256"]
    if settled:
        require(
            not out["unpopulated_pivots"],
            "empty pivot. Configure and refresh the pivot in Numbers before checking",
        )
        require(
            not out["pending_recalculation"],
            "unsaved or pending calculations. Open and save a work copy in Numbers",
        )
    if spec is not None or expect is not None:
        book = read.project(doc)
        if spec is not None:
            out["plan"] = read.verify_plan(book, load(spec), strict=strict)
        if expect is not None:
            out["expectations"] = check.assertions(book, load(expect))
    require(not strict or spec is not None, "--strict needs --spec")
    return out


def stored_value(cell):
    """A different number of trailing zeros is not evidence of recalculation."""
    kind = cell["kind"]
    value = cell.get("value")
    if kind in ("number", "currency"):
        return "numeric", Decimal(value)
    return kind, value


def paired(source, destination, before_expect, after_expect):
    """Check evidence of a saved change. This cannot establish which program produced it."""
    left = load(before_expect)
    right = load(after_expect)
    with Document(source) as a, Document(destination) as b:
        stats = [check.structural(d) for d in (a, b)]
        require(
            all(not x["pending_recalculation"] and not x["unpopulated_pivots"] for x in stats),
            "both saves must be settled",
        )
        diff = check.compare(a, b)
        require(
            diff["formula_programs_identical"] and diff["formula_programs_before"] > 0,
            "formula set or program bytes changed",
        )
        first, last = read.project(a), read.project(b)
        checks = [check.assertions(first, left), check.assertions(last, right)]

        def coords(spec):
            return {
                (x["sheet"], x["table"], x["cell"])
                for x in spec.get("cells", [])
                if "value" in x or x.get("kind") == "error"
            }

        inputs = []
        results = []
        for key in sorted(coords(left) & coords(right)):
            x, y = check.checked_cell(first, *key), check.checked_cell(last, *key)
            require(
                read.find_table(first, *key[:2])["uid"] == read.find_table(last, *key[:2])["uid"],
                "asserted table identity changed",
            )
            if stored_value(x) == stored_value(y):
                continue
            if "formula" in x:
                results.append(key)
            else:
                inputs.append(key)
        require(inputs and results, "assert a changed literal and changed formula result on both saves")
        from .trace import linked_changes

        links = linked_changes(first, read.contexts(a), inputs, results)
        return dict(
            ok=True,
            changed_inputs=["::".join(k) for k in inputs],
            changed_results=["::".join(k) for k in results],
            reference_paths=links,
            unchanged_programs=diff["formula_programs_before"],
            assertions=[x["assertions"] for x in checks],
            native_recalculation_proven=False,
            observation_needed="Pair with a witnessed native edit, recalculation and reopen. Files alone cannot prove the app ran.",
        )
