"""Structural checks, source comparisons and typed, explicit assertions. No evaluator."""

from __future__ import annotations

from collections import Counter

from . import calculation, read
from .formulas import address, parse_address
from .graph import PREVIEWS
from .util import fields, flag, require, string
from .wire import Message as M


def structural(d):
    """Check storage and graph consistency. A pass says nothing about evaluation or visual layout."""
    stats = d.stats()
    require(d.identical_streams == len(d.components), "unverified IWA stream")
    has_preview = False
    for name in d.source:
        data = d.read(name)  # Includes ZIP member CRC checking.
        if name in PREVIEWS:
            magic = b"\xff\xd8\xff" if name.endswith(".jpg") else b"\x89PNG\r\n\x1a\n"
            has_preview |= data.startswith(magic) and len(data) > len(magic)
        del data
    unresolved = {i for r in d.objects.values() for q in r.infos for i in q.packed(5) if i not in d.objects}
    require(not unresolved, "unresolved object reference(s): " + str(sorted(unresolved)[:12]))
    sids = d.body(1, 1).refs(1)
    require(sids and len(set(sids)) == len(sids), "empty or repeated sheet identity")
    engine = d.body(calculation.anchor(d), 4000)
    rules = engine.sub(2).get(5)
    total = sum(len(b.body.all(4)) for b in d.of_kind(4009))
    notes = []
    if d.opaque:
        notes.append("Opaque streams remain outside the structural check")
    if rules != total:
        notes.append("Calculation node count differs from physical bucket count")
    seen = set()
    seen_tables = set()
    for sid in sids:
        sh = d.body(sid)
        if d.objects[sid].kind != 2:
            notes.append("Unsupported sheet object " + str(sid))
            continue
        for obj in sh.refs(2):
            require(obj not in seen, "repeated sheet drawing ID")
            seen.add(obj)
            if d.objects[obj].kind != 6000:
                continue
            draw = d.body(obj)
            mid = draw.rid(2)
            require(mid not in seen_tables and draw.sub(1).rid(2) in (None, sid), "table parent disagreement")
            seen_tables.add(mid)
            m = d.body(mid, 6001)
            nr = m.get(6)
            nc = m.get(7)
            require(
                type(nr) is int and type(nc) is int and 1 <= nr <= 1_000_000 and 1 <= nc <= 1024,
                "invalid grid size",
            )
            require(m.get(9, 0) + m.get(11, 0) < nr and m.get(10, 0) < nc, "table has no body")
            for item in map(M, m.sub(4, 3).all(1)):
                tile = d.body(item.rid(2), 6002)
                require(tile.get(4, 0) == len(tile.all(5)), "tile row count disagrees")
    b = read.project(d)
    found = [c for s in b["sheets"] for t in s["tables"] for c in t["cells"]]
    formulas = [c for c in found if "formula" in c]
    pivot_programs = [
        c["formula"]
        for sheet in b["sheets"]
        for t in sheet["tables"]
        if "pivot" in t
        for c in t["cells"]
        if "formula" in c
    ]
    unresolved_forms = sum("expression" not in c["formula"] for c in formulas)
    unresolved_pivot = sum("expression" not in program for program in pivot_programs)
    exact = sum(c["formula"]["canonical"] for c in formulas) - sum(
        program["canonical"] for program in pivot_programs
    )
    other = len(formulas) - len(pivot_programs) - exact - (unresolved_forms - unresolved_pivot)
    if unresolved_forms > unresolved_pivot:
        notes.append(
            "Some ordinary formula programs are opaque. Keep them in the original file and use Numbers."
        )
    opaque = sum(c["kind"] == "opaque" for c in found)
    if opaque:
        notes.append("Some cells are opaque and should remain unchanged")
    pivots = [t["pivot"] for s in b["sheets"] for t in s["tables"] if "pivot" in t]
    if any(p.get("needs_initial_refresh") for p in pivots):
        notes.append("An assigned pivot is still empty. Refresh it in Numbers and verify the totals.")
    if pivots:
        notes.append(
            "Pivot totals and row order need a separate native check. Refresh explicitly after editing the source."
        )
    return dict(
        ok=True,
        scope="structure and stored values only",
        container=stats["container"],
        members=stats["members"],
        iwa=stats["iwa"],
        records=stats["records"],
        unresolved_references=0,
        sheets=len(sids),
        tables=len(seen_tables),
        stored_cells=len(found),
        opaque_cells=opaque,
        stored_formulas=len(formulas),
        ordinary_formulas=len(formulas) - len(pivot_programs),
        pivot_formulas=len(pivot_programs),
        canonical_ordinary_formulas=exact,
        inspect_only_ordinary_formulas=other,
        opaque_formulas=unresolved_forms,
        opaque_ordinary_formulas=unresolved_forms - unresolved_pivot,
        opaque_pivot_formulas=unresolved_pivot,
        stored_errors=sum(c["kind"] == "error" for c in found),
        unpopulated_pivots=sum(bool(p.get("empty")) for p in pivots),
        native_preview_present=has_preview,
        proof_requires_native_save=(
            not has_preview or b["pending_recalculation"] or any(p.get("empty") for p in pivots)
        ),
        pending_recalculation=b["pending_recalculation"],
        native_recalculation_proven=False,
        notes=notes,
    )


def repacked(original, candidate):
    require(original.objects.keys() == candidate.objects.keys(), "different record set")
    require(original.components.keys() == candidate.components.keys(), "different component set")
    for key, rows in original.components.items():
        other = candidate.components[key]
        require(
            len(rows) == len(other) and all(a.encode() == b.encode() for a, b in zip(rows, other)),
            "record change: " + key,
        )
    return structural(candidate)


def checked_cell(book, sheet, table, coord):
    t = read.find_table(book, sheet, table)
    r, c = parse_address(coord)
    require(r < t["rows"] and c < t["columns"], "assertion is outside " + table)
    return read.values_by_address(t).get(address(r, c), {"address": address(r, c), "kind": "blank"})


def assertions(book, spec):
    fields(spec, {"cells", "pending_recalculation", "no_errors", "pivots", "charts"})
    require(
        spec
        and (
            spec.get("cells")
            or spec.get("pivots")
            or spec.get("charts")
            or "pending_recalculation" in spec
            or "no_errors" in spec
        ),
        "empty assertions",
    )
    n = 0
    for key in ("cells", "pivots", "charts"):
        require(type(spec.get(key, [])) is list, "expected a list of " + key)
    if "pending_recalculation" in spec:
        require(
            flag(spec["pending_recalculation"]) == book["pending_recalculation"],
            "pending recalculation state mismatch",
        )
        n += 1
    if "no_errors" in spec:
        require(flag(spec["no_errors"]), "set no_errors to true or omit it")
        require(
            not any(c["kind"] == "error" for s in book["sheets"] for t in s["tables"] for c in t["cells"]),
            "stored error cell",
        )
        n += 1
    for x in spec.get("cells", []):
        common = {"sheet", "table", "cell"}
        fields(
            x,
            common
            | {
                "kind",
                "value",
                "expression",
                "formula",
                "program_sha256",
                "format",
                "control",
                "error",
                "applied_rule",
            },
            common,
        )
        require(set(x) - common, "each cell assertion needs an expectation")
        item = checked_cell(book, x["sheet"], x["table"], x["cell"])
        prefix = "::".join((x["sheet"], x["table"], x["cell"]))
        for k in sorted(set(x) - common):
            v = x[k]
            if k == "value":
                ok = read.match_result(item, v)
            elif k == "formula":
                ok = flag(v) == ("formula" in item)
            elif k in ("expression", "program_sha256"):
                ok = item.get("formula", {}).get(k) == string(v)
            elif k == "error":
                ok = item.get("error", {}).get("meaning") == string(v)
            elif k == "applied_rule":
                ok = (
                    (v is None or (type(v) is int and 1 <= v <= 10))
                    and "highlighting" in item
                    and item["highlighting"].get("cache_consistent") is True
                    and "applied_rule" in item["highlighting"]
                    and item["highlighting"]["applied_rule"] == v
                )
            elif k == "format":
                ok = item.get("data_format", {}).get("kind") == string(v) or any(
                    z.get("kind") == v for z in item.get("blank_formats", [])
                )
            elif k == "control":
                ok = item.get("control", {}).get("name") == string(v)
            else:
                ok = item["kind"] == string(v)
            require(ok, prefix + " " + k + " assertion failed")
            n += 1
    for x in spec.get("pivots", []):
        fields(
            x,
            {"sheet", "table", "source_sheet", "source_table", "row", "sum", "values"},
            {"sheet", "table", "source_sheet", "source_table", "row", "sum", "values"},
        )
        t = read.find_table(book, x["sheet"], x["table"])
        src = read.find_table(book, x["source_sheet"], x["source_table"])
        p = t.get("pivot", {})
        require(
            not p.get("empty")
            and p.get("source_uuid") == src["uid"]
            and not p["column_fields"]
            and len(p["row_fields"]) == len(p["values"]) == 1
            and p["row_fields"][0].get("header") == x["row"]
            and p["values"][0].get("header") == x["sum"]
            and p["values"][0]["aggregate_code"] == 2,
            "expected a single row field and sum pivot with the given source",
        )
        require(t["columns"] == 2 and type(x["values"]) is dict and x["values"], "unsupported pivot shape")
        n += 1
        physical = read.values_by_address(t)
        for name, expected in x["values"].items():
            rows = [
                i
                for i in range(t["header_rows"], t["rows"])
                if physical.get(address(i, 0), {}).get("value") == name
            ]
            i = calculation.one(rows, "stored pivot label " + name)
            require(
                read.match_value(physical.get(address(i, 1), {"kind": "blank"}), expected),
                "stored pivot mismatch for " + name,
            )
            n += 1
    for x in spec.get("charts", []):
        fields(
            x,
            {"sheet", "source_sheet", "source_table", "column", "type", "labels", "values"},
            {"sheet", "source_sheet", "source_table", "column", "type", "labels", "values"},
        )
        require(
            type(x["labels"]) is list
            and type(x["values"]) is list
            and len(x["labels"]) == len(x["values"]) > 0
            and all(type(y) in (int, float) or y is None for y in x["values"]),
            "provide one chart label per point and use numbers or explicit nulls for stored gaps",
        )
        sh = calculation.one((s for s in book["sheets"] if s.get("name") == x["sheet"]), "chart sheet")
        t = read.find_table(book, x["source_sheet"], x["source_table"])
        observed = [
            c
            for c in sh["objects"]
            if c["kind"] == "chart"
            and c["chart_type"] == x["type"]
            and c["data_sources"] == [dict(table_uids=[t["uid"]], table=t["name"], whole_column=x["column"])]
        ]
        c = calculation.one(observed, "matching native chart")
        require(
            c["column_labels"] == x["labels"] and c["cached_grid"] == [x["values"]], "chart grid mismatch"
        )
        n += 1
    return dict(
        assertions=n,
        ok=True,
        pending_recalculation=book["pending_recalculation"],
        native_recalculation_proven=False,
    )


def compare(a, b):
    common = a.objects.keys() & b.objects.keys()
    diffs = [i for i in sorted(common) if a.objects[i].encode() != b.objects[i].encode()]
    left = a.member_hashes()
    right = b.member_hashes()

    def programs(d):
        snapshot = read.project(d)
        out = {}
        for sh in snapshot["sheets"]:
            for table in sh["tables"]:
                for c in table["cells"]:
                    if "formula" in c:
                        out[table["uid"], c["address"]] = c["formula"]["program_sha256"]
        return out

    x = programs(a)
    y = programs(b)
    return dict(
        common_records=len(common),
        byte_identical_records=len(common) - len(diffs),
        removed_records=sorted(a.objects.keys() - b.objects.keys()),
        new_records=sorted(b.objects.keys() - a.objects.keys()),
        changed_records=diffs,
        changed_kinds=dict(Counter(a.objects[i].kind for i in diffs)),
        new_members=sorted(right.keys() - left.keys()),
        removed_members=sorted(left.keys() - right.keys()),
        changed_members=sorted(k for k in left.keys() & right.keys() if left[k] != right[k]),
        formula_programs_before=len(x),
        formula_programs_after=len(y),
        formula_programs_identical=x == y,
        native_recalculation_proven=False,
    )
