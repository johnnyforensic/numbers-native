"""Assign a row grouping and a sum to an existing, unused Numbers pivot.

Numbers must allocate the shadow source, pivot drawing and calculation owners.
This command authors the two field definitions and their change identities.
The native "empty" flag stays set until the user refreshes and saves in Numbers.
Never write a fabricated pivot cache or its refresh timestamp.
"""

from uuid import uuid4

from . import calculation, check, edit, formulas, graph, grid, read, snapshot
from .archive import Document
from .util import fields, require, string
from .wire import field as f
from .wire import ref

KEYS = {"source_sha256", "sheet", "table", "source_sheet", "source_table", "row", "sum"}
OWNER_FIELDS = [2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 17, 18, 19, 20]


def identity():
    return graph.uuid_pair(uuid4().bytes)


def whole_source(uid):
    # Absolute origin and the native table reference constructor in the shadow formula.
    coord = ref(0) + f(2, 1)
    point = ref(36) + f(26, coord) + f(27, coord) + f(28, f(1, formulas.cf_uuid(uid)))
    tokens = f(1, point) + f(1, ref(16) + f(2, 168) + f(3, 1))
    return f(2, 0) + f(3, ref(0) + f(2, f(1, tokens)))


def configuration(owner, row, measure):
    group = f(1, row) + f(2, 0) + f(4, identity())
    aggregate = f(1, measure) + f(2, 0) + f(3, 2) + f(4, 0) + f(5, identity())
    return owner.put(3, f(1, group)).put(5, f(1, aggregate)).put(19, identity()).put(20, identity())


def resolve(source, plan):
    """Resolve the labels against the actual source, refusing ambiguous or mixed units."""
    require(
        source["header_rows"] == 1
        and source["header_columns"] == 1
        and not source["footer_rows"]
        and source["rows"] >= 3
        and 2 <= source["columns"] <= 128,
        "requires one header row, one header column and no footer",
    )
    index = read.values_by_address(source)
    blank = {"kind": "blank"}

    def cell(i, j):
        return index.get(formulas.address(i, j), blank)

    headers = [cell(0, j) for j in range(source["columns"])]
    require(
        all(c["kind"] == "text" and "formula" not in c for c in headers),
        "all source columns need text headings",
    )
    names = [string(c["value"], limit=100) for c in headers]
    require(
        len(set(map(formulas.norm, names))) == len(names) and all(n.strip() == n for n in names),
        "use distinct, trimmed source headings",
    )
    require(
        plan["row"] == names[0] and plan["sum"] in names[1:],
        "choose the left label column and a different numeric field",
    )
    column = names.index(plan["sum"])
    labels = {}
    units = set()
    for i in range(1, source["rows"]):
        key = cell(i, 0)
        value = cell(i, column)
        require(
            key["kind"] == "text"
            and "formula" not in key
            and "formula" not in value
            and value["kind"] in ("number", "currency", "blank"),
            "use ordinary text labels and numeric literal amounts",
        )
        label = string(key["value"], limit=120)
        require(
            label == label.strip()
            and "\t" not in label
            and labels.setdefault(formulas.norm(label), label) == label,
            "ambiguous group labels",
        )
        if value["kind"] != "blank":
            display = value.get("data_format", {})
            category = display.get("kind")
            require(category in (None, "number", "currency"), "use plain numeric or currency amounts only")
            units.add((value["kind"], display.get("currency")))
    require(len(units) == 1 and len(labels) >= 2, "need one nonempty unit and at least two groups")
    return column


def configure(source, plan, destination):
    fields(plan, KEYS, KEYS)
    for k in KEYS:
        string(plan[k], limit=100)
    before = snapshot.fingerprint(source)
    require(before["sha256"] == plan["source_sha256"], "source fingerprint mismatch")
    with Document(source) as d:
        tx = graph.Transaction(d)
        require(tx.before == before, "source changed during opening")
        state = check.structural(d)
        require(
            not any(
                state[k]
                for k in ("stored_errors", "pending_recalculation", "opaque_cells", "opaque_formulas")
            ),
            "requires a settled workbook with recognized cells and formulas",
        )
        book = read.project(d, hashes=True)
        require(
            book["locale"] == "en_US"
            and not any(s.get("hidden") or not s.get("name") for s in book["sheets"]),
            "expected visible en_US sheets",
        )
        target = read.find_table(book, plan["sheet"], plan["table"])
        base = read.find_table(book, plan["source_sheet"], plan["source_table"])
        require(
            plan["sheet"] != plan["source_sheet"]
            and not target["locked"]
            and target.get("pivot")
            and target["rows"] == 10
            and target["columns"] == 5
            and target["header_rows"] == target["header_columns"] == 1
            and not any(
                target.get(k)
                for k in (
                    "categories",
                    "merge_ranges",
                    "hidden_rows",
                    "hidden_columns",
                    "filtered_rows",
                    "footer_rows",
                    "comment_entries",
                    "control_specs",
                    "highlight_specs",
                    "formula_programs",
                )
            ),
            "select a fresh empty pivot on its own sheet",
        )
        pivot = target["pivot"]
        oid = pivot["owner_id"]
        require(
            pivot["source_table"] == base["name"]
            and pivot["source_uuid"] == base["uid"]
            and calculation.one(d.of_kind(6370), "single pivot owner").oid == oid,
            "pivot source mismatch",
        )
        expected = {"B1": "Columns", "A2": "Rows", "B2": "Values"}
        old = read.values_by_address(target)
        require(
            old.keys() == expected.keys() and all(read.match_value(old[k], v) for k, v in expected.items()),
            "needs the original empty pivot placeholder",
        )
        model = edit.ordinary(tx, base)
        require(
            not any(base.get(k) for k in ("control_specs", "comment_entries", "formula_programs")),
            "use a plain source table of literals",
        )
        j = resolve(base, plan)
        cols = grid.axis(tx.body(model.rid(46), 6267), 1)
        require(len(cols) == base["columns"], "unexpected source axis")
        owner = tx.body(oid, 6370)
        require(
            [x.n for x in owner.fields] == OWNER_FIELDS
            and all(owner.get(k) == b"" for k in (3, 4, 5))
            and owner.get(6) == owner.get(7) == 1
            and owner.get(11) == owner.get(13) == 0
            and owner.get(17) == whole_source(base["uid"])
            and not tx.body(owner.rid(10), 6374).raw,
            "unrecognized, configured or partial pivot. Use Numbers",
        )
        shadow = tx.body(pivot["model_id"], 6001)
        require(
            (shadow.get(6), shadow.get(7)) == (base["rows"], base["columns"])
            and shadow.string(1) != base["uid"],
            "stale or unsupported pivot shadow source",
        )
        tx.update(oid, configuration(owner, cols[0], cols[j]))

        def verify(candidate):
            stats = check.structural(candidate)
            require(
                stats["unpopulated_pivots"] == 1 and stats["stored_formulas"] == state["stored_formulas"],
                "unexpected change to the unpopulated pivot",
            )
            actual = read.project(candidate, hashes=True)
            now = read.find_table(actual, plan["sheet"], plan["table"])["pivot"]
            require(
                now["empty"]
                and now["needs_initial_refresh"]
                and not now["column_fields"]
                and len(now["row_fields"]) == len(now["values"]) == 1
                and now["row_fields"][0]["header"] == plan["row"]
                and now["row_fields"][0]["grouping_code"] == 0
                and now["values"][0]["header"] == plan["sum"]
                and now["values"][0]["aggregate_code"] == 2
                and now["refresh_uuid"] == pivot["refresh_uuid"],
                "field verification failed",
            )
            for k in ("row_fields", "values", "needs_initial_refresh"):
                pivot[k] = now[k]
            require(book == actual, "unrelated content changed while configuring the pivot")

        result = tx.save(destination, verify)
        return dict(
            result,
            assigned_row=plan["row"],
            assigned_sum=plan["sum"],
            native_verified=False,
            requires_manual_refresh=True,
            next_check="In Numbers select the pivot, use Organize > Pivot Options > Refresh, verify totals by label, save and reopen.",
        )
