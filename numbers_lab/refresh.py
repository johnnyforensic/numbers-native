"""Check a witnessed, isolated manual pivot refresh between two saved files.

Does not calculate totals or invoke Numbers. Compare independent expectations,
source identity and content, field bindings and the app's refresh identity.
"""

from . import calculation, check, read, snapshot
from .archive import Document
from .formulas import address
from .util import load, require


def split(book):
    tables = {}
    pivots = []
    for sheet in book["sheets"]:
        require(sheet.get("name") and not sheet.get("hidden"), "requires visible named sheets")
        for table in sheet["tables"]:
            key = (sheet["name"], table["name"])
            if "pivot" in table:
                pivots.append((key, table))
            else:
                require(key not in tables, "ambiguous ordinary table")
                tables[key] = table
    key, pivot = calculation.one(pivots, "visible pivot for this check")
    return tables, key, pivot


def binding(table):
    p = table["pivot"]
    return (
        table["uid"],
        p["source_uuid"],
        p["source_table"],
        p["model_id"],
        p["owner_id"],
        p["row_fields"],
        p["column_fields"],
        p["values"],
    )


def validate(book, spec):
    checked = check.assertions(book, spec)
    target = calculation.one(spec.get("pivots", ()), "pivot expectation")
    return checked["assertions"], target


def saved_values(table, labels):
    by_address = read.values_by_address(table)
    result = {}
    for i in range(table["header_rows"], table["rows"]):
        name = by_address.get(address(i, 0), {}).get("value")
        if name not in labels:
            continue
        cell = by_address.get(address(i, 1), {"kind": "blank"})
        require(cell["kind"] in ("number", "currency", "blank"), "expected numeric pivot totals")
        require(name not in result, "duplicate pivot label")
        result[name] = cell
    require(result.keys() == labels, "missing stored pivot labels")
    return result


def verify_source(left, right, before, after, *, first_fill=False):
    """Permit only the measured first-save removal of a redundant bold override.

    Check the layout, data, cell bytes, parent, inherited settings and all other
    style properties. Never treat an ordinary value change as part of Refresh.
    """
    error = "ordinary table content changed during refresh"
    if before == after:
        return 0
    require(first_fill and before.keys() == after.keys(), error)
    normalized = 0
    for key, a in before.items():
        b = after[key]
        require(dict(a, cells=None) == dict(b, cells=None) and len(a["cells"]) == len(b["cells"]), error)
        for x, y in zip(a["cells"], b["cells"], strict=True):
            if x == y:
                continue
            old = x.get("style_ids", [])
            new = y.get("style_ids", [])
            delta = [(i, j) for i, j in zip(old, new) if i != j]
            inherited = x.get("inherited_style", {}).get("bold")
            require(
                x.get("cell_sha256")
                and len(old) == len(new)
                and len(delta) == 1
                and type(inherited) is bool
                and x.get("style", {}).get("bold") is inherited
                and dict(x, style_ids=new, style={k: v for k, v in x["style"].items() if k != "bold"}) == y,
                error,
            )
            i, j = delta[0]
            a1 = left.body(i, 2022)
            b1 = right.body(j, 2022)
            parent = a1.sub(1).rid(3)
            require(
                parent
                and left.body(parent, 2022).raw == right.body(parent, 2022).raw
                and a1.sub(11).get(1) == int(inherited)
                and a1.get(10) > 0
                and a1.put(10, a1.get(10) - 1).within((11,), lambda m: m.replace(1, [])).raw == b1.raw,
                error,
            )
            normalized += 1
    return normalized


def verify(before, after, expect, *, before_expect=None):
    spec = load(expect)
    prior = load(before_expect) if before_expect is not None else None
    paths = [before, after]
    pins = [snapshot.fingerprint(p) for p in paths]
    with Document(before) as left, Document(after) as right:
        for doc in (left, right):
            info = check.structural(doc)
            require(
                not any(
                    info[k]
                    for k in (
                        "stored_errors",
                        "opaque_cells",
                        "pending_recalculation",
                        "opaque_ordinary_formulas",
                    )
                ),
                "requires error-free, settled ordinary tables with readable formulas",
            )
        a, b = read.project(left, hashes=True), read.project(right, hashes=True)
        regular, name, first = split(a)
        current, new_name, last = split(b)
        normalized = verify_source(left, right, regular, current, first_fill=first["pivot"]["empty"])
        require(name == new_name and binding(first) == binding(last), "pivot identity or fields changed")
        p, q = first["pivot"], last["pivot"]
        require(
            p.get("refresh_uuid") and q.get("refresh_uuid") and p["refresh_uuid"] != q["refresh_uuid"],
            "no new pivot refresh identity",
        )
        n, target = validate(b, spec)
        labels = target["values"].keys()
        final = saved_values(last, labels)
        counts = [0, n]
        if p["empty"]:
            require(
                p["needs_initial_refresh"] and prior is None,
                "the initial check needs assigned fields and no prior total assertions",
            )
            mode = "first population"
            changes = len(final)
        else:
            require(prior is not None, "supply --before-expect for a populated pivot")
            counts[0], base = validate(a, prior)
            require(base["values"].keys() == labels, "compare the same group labels on both saves")
            require(check.compare(left, right)["formula_programs_identical"], "formula programs changed")
            previous = saved_values(first, labels)
            changes = sum(not read.match_value(previous[key], target["values"][key]) for key in labels)
            require(changes, "no asserted group amount changed")
            mode = "updated totals"
        require(pins == [snapshot.fingerprint(p) for p in paths], "a save changed during the check")
        return dict(
            ok=True,
            mode=mode,
            sha256=[v["sha256"] for v in pins],
            assertions=counts,
            unchanged_ordinary_tables=len(regular),
            redundant_bold_overrides_removed=normalized,
            checked_groups=len(labels),
            changed_groups=changes,
            stable_pivot_binding=True,
            new_refresh_identity=True,
            native_refresh_proven=False,
            observation_needed="Witness Refresh, check the displayed grand total, save and reopen in Numbers.",
        )
