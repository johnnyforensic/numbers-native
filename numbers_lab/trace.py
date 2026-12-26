"""Identify cells to retest using normalized native programs. This module never computes a value."""

from collections import defaultdict, deque

from . import formulas, read
from .util import num, require
from .functionspec import BRANCHES


def spans(tree):
    """Retain the compact references as well as branch context."""

    def walk(node, branch):
        if node.tag in ("ref", "column", "row"):
            table, a, locks, b, end = node.v
            start = formulas.address(*a)
            stop = formulas.address(*b) if b else start
            yield dict(
                sheet=table.sheet,
                table=table.name,
                kind="point" if not b else "range" if node.tag == "ref" else node.tag,
                cells=start if start == stop else start + ":" + stop,
                token=node.display(table),
                branch_argument=branch,
            )
        else:
            for i, child in enumerate(node.args):
                yield from walk(child, branch or (node.tag == "call" and node.v in BRANCHES and i > 0))

    return list(walk(tree, False))


def edges(programs, selected):
    """Only materialize edges between formula cells and the requested position."""
    successors = defaultdict(list)
    predecessors = defaultdict(list)
    count = 0
    for target, tree in programs.items():
        parents = set()
        for source in tree.coordinates():
            count += 1
            require(count <= 2_000_000, "reference expansion exceeds the trace limit")
            if (source in programs or source in selected) and source not in parents:
                parents.add(source)
                successors[source].append(target)
                predecessors[target].append(source)
    return successors, predecessors


def distances(start, graph):
    found = {start: 0}
    visit = deque([start])
    while visit:
        here = visit.popleft()
        for nxt in graph.get(here, ()):
            require(nxt != start, "circular reference at selected cell. Inspect in Numbers")
            if nxt not in found:
                found[nxt] = found[here] + 1
                visit.append(nxt)
    del found[start]
    return found


def linked_tables(book, affected, known):
    """Report chart and pivot *table* links, without claiming to identify affected series or groups."""
    charts, pivots = [], []
    missing = 0
    for sheet in book["sheets"]:
        for table in sheet["tables"]:
            if "pivot" not in table:
                continue
            source = table["pivot"].get("source_uuid")
            if source not in known:
                missing += 1
            elif source in affected:
                pivots.append(dict(sheet=sheet["name"], table=table["name"], manual_refresh=True))
        for obj in sheet["objects"]:
            if obj.get("kind") != "chart":
                continue
            sources = obj.get("data_sources", [])
            ids = {uid for entry in sources for uid in entry.get("table_uids", ())}
            if not ids or ids - known or any(not v.get("table_uids") for v in sources):
                missing += 1
            if ids & affected:
                charts.append(dict(sheet=sheet["name"], id=obj["id"], chart_type=obj["chart_type"]))
    return charts, pivots, missing


def compiled(book, context):
    programs = {}
    skipped = 0
    groups = 0
    pivot_cells = 0
    partial_sheets = 0
    for sh in book["sheets"]:
        if sh.get("kind") == "unsupported_sheet":
            partial_sheets += 1
        for tab in sh["tables"]:
            if "pivot" in tab:
                pivot_cells += sum("formula" in c for c in tab["cells"])
                continue
            if tab.get("categories") or tab.get("merge_ranges"):
                groups += 1
            uid = tab["uid"]
            host = context[uid]
            for item in tab["cells"]:
                program = item.get("formula")
                if program is None:
                    continue
                if not program.get("canonical"):
                    skipped += 1
                    continue
                p = formulas.parse_address(item["address"])
                programs[uid, p] = formulas.parse(program["expression"], host, context.values())
                require(len(programs) <= 100_000, "too many formulas to trace")

    return programs, skipped, groups, pivot_cells, partial_sheets


def linked_changes(book, cs, inputs, results):
    """Require an asserted ordinary input path for each asserted changed result."""
    context = {t.uid: t for t in cs}
    programs, *_ = compiled(book, context)

    def key(path):
        table = read.find_table(book, *path[:2])
        require("pivot" not in table, "separate pivot results from recalculation. Use check-refresh")
        return table["uid"], formulas.parse_address(path[2])

    roots = {key(path) for path in inputs}
    targets = {key(path) for path in results}
    require(roots and targets and not roots.intersection(targets), "assert distinct inputs and results")
    for uid, pos in roots:
        context[uid].bound(pos)
    require(
        not roots.intersection(programs) and targets <= programs.keys(),
        "changed results need ordinary, reproducible formula programs",
    )
    steps = dict.fromkeys(roots, 0)
    successors, _ = edges(programs, roots)
    queue = deque(steps)
    while queue:
        current = queue.popleft()
        for nxt in successors.get(current, ()):
            if nxt not in steps:
                steps[nxt] = steps[current] + 1
                queue.append(nxt)
    require(targets <= steps.keys(), "changed formula lacks a reference path from an asserted input")
    return dict(
        connected_results=len(targets),
        max_distance=max(steps[t] for t in targets),
        scope="Static formula paths. Active branches and cause of change require an app check.",
    )


def inspect(doc, sheet, table, cell, *, limit=80):
    num(limit, 1, 10000, integer=True)
    return analyze(read.project(doc), read.contexts(doc), sheet, table, cell, limit=limit)


def analyze(book, cs, sheet, table, cell, *, limit=80):
    num(limit, 1, 10000, integer=True)
    context = {c.uid: c for c in cs}
    chosen = read.find_table(book, sheet, table)
    require("pivot" not in chosen, "trace an ordinary source cell. Inspect and refresh pivots separately")
    pos = formulas.parse_address(cell)
    key = chosen["uid"], pos
    context[key[0]].bound(pos)
    addr = formulas.address(*pos)
    subject = read.values_by_address(chosen).get(addr, {"kind": "blank"})
    programs, skipped, groups, pivot_cells, partial_sheets = compiled(book, context)
    require(
        "formula" not in subject or key in programs,
        "cannot trace the selected noncanonical formula. Use Numbers",
    )
    successors, predecessors = edges(programs, {key})
    down = distances(key, successors)
    up = distances(key, predecessors)
    affected = {key[0]} | {uid for uid, _ in down}
    charts, pivots, unknown = linked_tables(book, affected, set(context))

    def present(nodes):
        rows = []
        for (uid, ij), distance in nodes.items():
            if len(rows) == limit:
                break
            c = context[uid]
            rows.append(dict(sheet=c.sheet, table=c.name, cell=formulas.address(*ij), distance=distance))
        return dict(
            count=len(nodes),
            direct=sum(n == 1 for n in nodes.values()),
            truncated=len(rows) < len(nodes),
            formulas=rows,
        )

    warning = [
        "Static references only. Criteria, branches, inactive inputs and equal results can leave a displayed value unchanged.",
        "Check links by table. Inspect charts and refresh pivots in Numbers after the source edit.",
    ]
    if skipped or unknown or partial_sheets or groups:
        warning.append(
            "Partial coverage. Unresolved formulas, groupings, merges, links or sheets can hide additional relationships."
        )
    return dict(
        ok=True,
        query=dict(sheet=sheet, table=table, cell=addr, kind=subject["kind"], formula=key in programs),
        pending_recalculation=book["pending_recalculation"],
        scope="Ordinary formula references at the current table bounds. No values or expression text included.",
        traced_programs=len(programs),
        skipped_ordinary_programs=skipped,
        excluded_pivot_programs=pivot_cells,
        grouped_or_merged_tables=groups,
        unsupported_sheets=partial_sheets,
        unresolved_links=unknown,
        direct_references=spans(programs[key]) if key in programs else [],
        upstream=present(up),
        downstream=present(down),
        related_charts=charts,
        source_pivots=pivots,
        notes=warning,
    )
