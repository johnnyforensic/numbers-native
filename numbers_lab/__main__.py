"""Local command line for Apple Numbers. JSON on stdout, errors on stderr."""

from __future__ import annotations

import argparse
import csv
import os
import struct
import sys
import zipfile
from pathlib import Path
from xml.etree.ElementTree import ParseError

from . import __version__, check, create, edit, packing, reference, snapshot, workflow
from .archive import Document
from .util import bindings, dump, load, require


def parser():
    p = argparse.ArgumentParser(
        prog="python3 -m numbers_lab",
        description="Inspect, author and test native Apple Numbers files locally.",
    )
    p.add_argument("--version", action="version", version=__version__)
    sub = p.add_subparsers(dest="command", required=True)

    def action(name, help, *paths):
        a = sub.add_parser(name, help=help, description=help)
        for arg in paths:
            a.add_argument(arg, type=Path)
        return a

    action("doctor", "Check the installed Numbers build, local controls and help index.")
    a = action("register-seeds", "Validate and pin ten clean Blank-derived local controls.", "folder")
    a.add_argument("--check-only", action="store_true", help="Validate and test the set without installing")
    action("chart-inputs", "Create small tables for native chart controls.", "folder")
    a = action("register-charts", "Validate and pin locally created native chart controls.", "folder")
    a.add_argument("--check-only", action="store_true", help="Validate a local set without installing")
    a = action(
        "register-pivot", "Pin one unmodified local blank pivot for the synthetic Records plan.", "source"
    )
    a.add_argument(
        "--check-only", action="store_true", help="Run two trial builds without installing the pivot control"
    )
    a = action(
        "create-pivot",
        "Build one new source table and a configured empty pivot using a pinned local control. Refresh in Numbers.",
        "plan",
        "destination",
    )
    a.add_argument("--row", required=True, help="Exact name of the left label column")
    a.add_argument("--sum", required=True, help="Exact name of the numeric measure")
    a = action("functions", "Look up Apple syntax or list functions. Use an English function name.")
    a.add_argument("query", nargs="?", default="")
    a.add_argument(
        "--concepts", action="store_true", help="Search the Apple formula guide topics instead of names"
    )
    a.add_argument("--language", default="en", help="Installed help localization, for example fr")
    a.add_argument("--writable", action="store_true", help="Limit to the direct compiler")
    a.add_argument(
        "--examples", action="store_true", help="Include verified examples for one English function name"
    )
    a.add_argument("--manual-only", action="store_true", help="List functions outside the compiler")
    a = action("capabilities", "Search the guide coverage and evidence map.")
    a.add_argument("query", nargs="?", default="")
    a.add_argument("--tasks", action="store_true", help="Include each individual guide topic and link")
    a = action(
        "snapshot", "Save a verified private baseline or compare an existing baseline.", "source", "folder"
    )
    a.add_argument("--verify", action="store_true")
    action("stage", "Make a verified private baseline and a separate Work.numbers copy.", "source", "folder")
    action("audit", "Reverify the original and compare the work copy with its baseline.", "source", "folder")
    for name, help in [
        ("summary", "Inspect sheets, tables, objects and feature counts."),
        ("read", "Extract sparse typed cells and normalized formula programs."),
    ]:
        a = action(name, help, "source")
        a.add_argument("--sheet")
        a.add_argument("--table")
        if name == "read":
            a.add_argument("--range", dest="region", help="A1 rectangle, include blanks")
            a.add_argument("--hashes", action="store_true")
            a.add_argument("--formulas-only", action="store_true")
            a.add_argument("--errors-only", action="store_true")
    a = action(
        "comments",
        "Inspect cell comment threads in one table. Text is opt-in and authors are excluded.",
        "source",
    )
    a.add_argument("--sheet", required=True)
    a.add_argument("--table", required=True)
    a.add_argument("--range", dest="region")
    a.add_argument("--text", action="store_true", help="Include the comment messages in local output")
    a = action(
        "trace", "List possible inputs and dependents for one ordinary cell. Does not calculate.", "source"
    )
    for key in ("sheet", "table", "cell"):
        a.add_argument("--" + key, required=True)
    a.add_argument(
        "--limit", type=int, default=80, help="Maximum rows shown in each direction, from 1 through 10000"
    )
    a = action("lint", "Validate the entire plan in temporary storage and report formula use.", "plan")
    a.add_argument("--programs", action="store_true")
    c = action("create", "Build a fresh workbook from an explicit local plan.", "plan", "destination")
    for target in (a, c):
        target.add_argument(
            "--control",
            type=Path,
            metavar="BLANK.numbers",
            help="Use one matching synthetic Blank for this command only (see VERIFY.md)",
        )
        target.add_argument(
            "--asset",
            metavar="NAME=PNG_PATH",
            action="append",
            default=[],
            help="Explicitly bind a local PNG to the named plan asset",
        )
    action(
        "configure-pivot",
        "Assign one row and one sum field to a blank pivot created in Numbers. Requires native Refresh.",
        "source",
        "patch",
        "destination",
    )
    action("edit", "Apply guarded edits to a new local output.", "source", "patch", "destination")
    action(
        "relabel",
        "Change one plain, unlocked drawing label in a new workbook.",
        "source",
        "patch",
        "destination",
    )
    action(
        "move",
        "Relocate a labelled body row or column on a plain, pre-finalization workbook.",
        "source",
        "movement",
        "destination",
    )
    a = action("check", "Check structural integrity and optional explicit expectations.", "source")
    a.add_argument("--spec", type=Path, help="Whole workbook creation plan")
    a.add_argument("--strict", action="store_true", help="Also compare formula bytes against the plan")
    a.add_argument("--expect", type=Path, help="Selected cell, pivot and chart assertions")
    a.add_argument("--settled", action="store_true", help="Reject pending calculations or empty pivots")
    action("compare", "Compare stored records, members and formula bytes.", "before", "after")
    action(
        "replay",
        "Check two settled saves and a witnessed input/result change against expectations.",
        "before",
        "after",
        "before_expect",
        "after_expect",
    )
    a = action(
        "check-refresh",
        "Compare two saved states around a manual pivot refresh.",
        "before",
        "after",
        "expect",
    )
    a.add_argument("--before-expect", type=Path, help="Required before refreshing an already-populated pivot")
    a = action("package", "Repackage to a new path and verify record equality.", "source", "destination")
    a.add_argument("--kind", choices=["single", "package", "folder"], required=True)
    a.add_argument("--compact", action="store_true")
    a.add_argument("--smaller", action="store_true", help="Publish only on a byte saving")
    a = action(
        "proof",
        "Check the PDF exported from a copy saved in Numbers. Use stage first. Optionally render with PDFKit.",
        "source",
        "pdf",
    )
    a.add_argument("--expect", required=True, type=Path)
    a.add_argument("--scale", type=int, choices=(1, 2, 3), default=1)
    a.add_argument("--render", type=Path, help="New private directory for PNGs")
    a.add_argument("--text", action="store_true", help="Include local PDF text in the report")
    a = action("check-export", "Inspect secondary exports without importing them.", "source")
    a.add_argument("--kind", required=True, choices=["csv", "tsv", "xlsx"])
    a.add_argument("--expect", type=Path)
    return p


def run(a):
    op = a.command
    if op == "doctor":
        return workflow.doctor()
    if op == "register-seeds":
        from .seed_setup import register

        return register(a.folder, check_only=a.check_only)
    if op in ("chart-inputs", "register-charts"):
        from . import chart_setup

        return (
            chart_setup.prepare(a.folder)
            if op == "chart-inputs"
            else chart_setup.register(a.folder, check_only=a.check_only)
        )
    if op == "functions":
        if a.concepts:
            require(
                not (a.writable or a.examples or a.manual_only) and a.language == "en",
                "use --concepts with an optional topic only",
            )
            return reference.concepts(a.query)
        return reference.catalog(a.query, a.language, a.writable, examples=a.examples, manual=a.manual_only)
    if op == "capabilities":
        from .features import search

        return search(a.query, tasks=a.tasks)
    if op == "snapshot":
        return snapshot.snapshot(a.source, a.folder, verify=a.verify)
    if op == "stage":
        return workflow.stage(a.source, a.folder)
    if op == "audit":
        return workflow.evidence(a.source, a.folder)
    if op in ("summary", "read"):
        with Document(a.source) as doc:
            return workflow.view(
                doc,
                detail=op == "read",
                hashes=getattr(a, "hashes", False),
                sheet=a.sheet,
                table=a.table,
                region=getattr(a, "region", None),
                formulas_only=getattr(a, "formulas_only", False),
                errors_only=getattr(a, "errors_only", False),
            )
    if op == "comments":
        from .comments import inspect

        with Document(a.source) as d:
            return inspect(d, a.sheet, a.table, a.region, text=a.text)
    if op == "trace":
        from .trace import inspect

        with Document(a.source) as d:
            return inspect(d, a.sheet, a.table, a.cell, limit=a.limit)
    if op in ("lint", "create"):
        from .seed_setup import for_plan

        plan = load(a.plan)
        assets = bindings(a.asset)
        with for_plan(a.control, plan) as seeds:
            if op == "lint":
                return workflow.lint(plan, a.programs, assets=assets, _seed_root=seeds)
            return create.create(plan, a.destination, assets=assets, _seed_root=seeds)
    if op in ("create-pivot", "register-pivot"):
        from . import pivot_create

        if op == "register-pivot":
            return pivot_create.register(a.source, check_only=a.check_only)
        return pivot_create.build(load(a.plan), a.destination, a.row, a.sum)
    if op == "configure-pivot":
        from .pivots import configure

        return configure(a.source, load(a.patch), a.destination)
    if op == "edit":
        return edit.patch(a.source, load(a.patch), a.destination)
    if op == "relabel":
        from .relabel import patch

        return patch(a.source, load(a.patch), a.destination)
    if op == "move":
        from .motion import move

        return move(a.source, load(a.movement), a.destination)
    if op == "check":
        with Document(a.source) as doc:
            return workflow.verify(doc, spec=a.spec, expect=a.expect, settled=a.settled, strict=a.strict)
    if op == "compare":
        with Document(a.before) as x, Document(a.after) as y:
            return check.compare(x, y)
    if op == "replay":
        return workflow.paired(a.before, a.after, a.before_expect, a.after_expect)
    if op == "check-refresh":
        from .refresh import verify

        return verify(a.before, a.after, a.expect, before_expect=a.before_expect)
    if op == "package":
        return packing.package(a.source, a.destination, a.kind, compact=a.compact, smaller=a.smaller)
    if op == "proof":
        from .proof import proof

        return proof(a.source, a.pdf, load(a.expect), render=a.render, scale=a.scale, include_text=a.text)
    if op == "check-export":
        from .exports import inspect

        return inspect(a.source, a.kind, load(a.expect) if a.expect else None)
    raise ValueError("unknown command")


def main(argv=None):
    os.umask(0o077)
    args = parser().parse_args(argv)
    try:
        output = dump(run(args))
        sys.stdout.buffer.write(output)
        return 0
    except BrokenPipeError:
        return 1
    except (
        ValueError,
        ArithmeticError,
        TypeError,
        LookupError,
        OSError,
        RuntimeError,
        AttributeError,
        struct.error,
        zipfile.BadZipFile,
        EOFError,
        csv.Error,
        ParseError,
    ) as e:
        sys.stderr.buffer.write(dump(dict(ok=False, error=type(e).__name__, detail=str(e))))
        return 2


if __name__ == "__main__":
    sys.exit(main())
