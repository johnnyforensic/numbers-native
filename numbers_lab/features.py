"""Conservative, per-action routing. Topic numbers are local to this help index."""

from .reference import data
from .util import require

ACTIONS = ("inspect", "author", "edit", "keep", "app")
LEVELS = {
    "D": "Direct in the stated scope",
    "V": "Verified on the named native control",
    "P": "Partial inspection or constrained behavior",
    "E": "Experimental, test a copy",
    "U": "Unverified in this route",
    "X": "Outside scope",
    "G": "Guide or manual procedure only",
}
# Every row has an exact range list. The five slots are independent claims.
GROUPS = [
    (
        "1-3,174",
        "Version and help",
        "GXXXG",
        "",
        "Numbers for Mac user guide. Recheck the build before using stored controls.",
    ),
    (
        "4-7,27-28,44",
        "Subscriptions, intelligence, Magic Fill and external agents",
        "XXXXX",
        "",
        "No subscription action, MCP connection, assistant access or cloud processing.",
    ),
    (
        "8",
        "Canvas inventory",
        "PDPVV",
        "012 124 125 127 128 135 136",
        "Identify drawing classes, table and chart handles. Unknown object types retain raw records.",
    ),
    (
        "9,10,14",
        "Create, open, save and close",
        "DDDVV",
        "001 007 010 012 015 018",
        "Free Blank controls supply the local template. Use a disposable copy for native verification.",
    ),
    (
        "11,23,168",
        "Templates and personalization",
        "PPXUP",
        "001 002 003",
        "Read-only checks on 40 installed templates without the premium marker. Creation uses local Blank controls. No template publication or .nmbtemplate writing.",
    ),
    (
        "12",
        "Sheets and table ownership",
        "DDPVV",
        "003 008 012 015",
        "Compose multiple sheets with independent table origins and repeated table names across different sheets. Fixed topology during a patch.",
    ),
    (
        "13",
        "Undo and redo",
        "X X X X P",
        "001",
        "Native undo is useful during isolated entry. Transactional outputs keep a separate original.",
    ),
    (
        "15-16,164-167,169-171",
        "Original file management, transfer, locking and passwords",
        "XXXXX",
        "",
        "Do not delete, move, send, unlock or change versions of originals. Encrypted files are outside scope.",
    ),
    (
        "17",
        "Printing and PDF",
        "PPUUV",
        "023 029 048",
        "Read and set orientation, print scale and repeating table headers. Check PDF text, render pages and visually review. Both print layouts tested.",
    ),
    (
        "18",
        "Sheet background and tab color",
        "DDUPV",
        "023 029",
        "Flat RGB fills. Background images and gradients need the app.",
    ),
    (
        "19,21,30,81,172-173",
        "View, selection and keyboard",
        "GXXGV",
        "012 014 018",
        "Use the document URL, sheet, table, cell and current selection to guard native actions.",
    ),
    (
        "20,22,26,147",
        "Preferences and author identity",
        "XXXXX",
        "",
        "No application preferences, privacy controls or author name changes.",
    ),
    (
        "24-25",
        "VoiceOver",
        "GXXXG",
        "",
        "AX observations are evidence of displayed values. A VoiceOver workflow was not tested.",
    ),
    (
        "29,36,39",
        "Tables, titles, geometry and locks",
        "DPPPV",
        "008 009 012 031 142 147 148 149 150 151 152 153",
        "Author up to ten named tables with optional titles, including plain grids up to 4,096 rows and 128 columns. Read locks and refuse direct locked-table edits.",
    ),
    (
        "31",
        "Insert and delete rows or columns",
        "DPUUV",
        "034 035 046 126 129",
        "Size a new grid in the plan. Native row and column insertion, deletion and reference errors were exercised. Use the app to change the dimensions of an existing grid.",
    ),
    (
        "32",
        "Row and column movement",
        "DDDPV",
        "036 120 130 131 132 133 134",
        "Use move on one labelled body axis in a plain new workbook before first native save. It follows references and rejects split ranges. Native transpose and edits of relocated cells passed. A sort can change referents. Native handle dragging was inconclusive.",
    ),
    (
        "33",
        "Row and column sizes",
        "DDUPV",
        "023 029 032 116 117 118 119",
        "Explicit dimensions in points. Read or set manual body-row and column hiding separately from filtered rows.",
    ),
    (
        "34",
        "Merges",
        "DDXUV",
        "042 043 044 045",
        "Merge fresh ordinary body rectangles with text or blank at the upper left. Reject covered content and dependencies. Native unmerge tested.",
    ),
    (
        "35,51,90-92,108",
        "Cell text appearance, wrap and alignment",
        "PDDPV",
        "009 012 021 023 029",
        "Sparse RGB, emphasis, points, alignment, wrap, insets and vertical placement. Parent style inheritance can affect the visible result.",
    ),
    (
        "37-38",
        "Gridlines and table styles",
        "PPUUG",
        "009",
        "Use cell style overrides. Borders and named preset management require Numbers.",
    ),
    (
        "40,45,85",
        "Typed cell content",
        "DDDVV",
        "022 023 029 040",
        "Text, exact decimals, Boolean, local dates and times, durations, blanks, zero and calculated empty text. Body literals on eligible grids can be patched.",
    ),
    (
        "41",
        "Objects embedded in cells",
        "PUUUG",
        "",
        "Report rich story identifiers when available. No direct attachment changes.",
    ),
    ("42", "Online stock data", "GXXXG", "", "No fetching prices or writing external-data functions."),
    (
        "43",
        "Autofill",
        "PUUUV",
        "034",
        "The native app filled one cost formula after insertion. Check the new formulas individually.",
    ),
    (
        "46",
        "Snapshot of a table",
        "XUUUG",
        "",
        "The snapshot command safeguards an entire file. It is separate from a Numbers table snapshot.",
    ),
    (
        "47",
        "Number, date, time, currency, duration and fraction formats",
        "DDDPV",
        "021 023 029",
        "Use explicit formats and confirm the displayed result in the document locale.",
    ),
    (
        "48",
        "Custom cell formats",
        "DDXUV",
        "041 042 043 044",
        "Document-local number, text and date suffix patterns only. Verify after saving.",
    ),
    (
        "49",
        "Checkboxes, sliders, steppers, star ratings and pop-up menus",
        "DDXUV",
        "038 039 040",
        "Five direct control types. Native changes triggered five dependent formulas. Plain text options only for pop-up menus.",
    ),
    (
        "50,86-89,106",
        "Language, locale, bidirectional and vertical writing",
        "PPUUG",
        "023 029",
        "Inspect the workbook locale and store Unicode. No locale switch or dedicated RTL, vertical or phonetic layout.",
    ),
    (
        "52",
        "Conditional highlighting",
        "PDXUV",
        "043 044",
        "Ordered numeric comparisons and ASCII text equality on body literals and formula results. Signals verified changes in both directions after saving and reopening. Change rules in Numbers.",
    ),
    (
        "53",
        "Filters",
        "DDXUV",
        "112 113 114 115 117 118 119",
        "Create one Quick Filter on simple integer or text literals. Inspect live and compatibility rule counts and row UUIDs separately. Use Numbers to edit a filtered table.",
    ),
    (
        "54",
        "Sorting",
        "PXUUV",
        "036",
        "Inspect stored sort criteria when present. One-off descending sort tested. No sort may remain in the file.",
    ),
    (
        "55-58",
        "Categories and group calculations",
        "PXUUP",
        "037",
        "Detect active category rules. Native grouping tested. Verify groups and summaries in the app.",
    ),
    (
        "59-61",
        "Pivot table source and fields",
        "PPPVV",
        "012 014 137 138 139 140 141 143 144 145 146 154 155 156 157 158 159 160 161 162 163 164 165 166 167",
        "Create one source and a configured empty pivot with a pinned local control, or assign fields to an existing blank pivot. One label and a sum. Refresh in Numbers. Source, fields and refresh verified separately.",
    ),
    (
        "62,64",
        "Pivot sorting, grouping and source details",
        "PXUUG",
        "012",
        "Physical caches need a displayed-row check. Do not infer the grand total or the visible order from storage.",
    ),
    (
        "63",
        "Pivot refresh",
        "PXPVV",
        "012 013 014 015 019 020 143 144 145 146 158 160 162 163 164 165 166 167",
        "A source edit retains the pivot. Explicitly refresh and verify separately from formula recalculation.",
    ),
    (
        "65",
        "Quick statistics for a selection",
        "GXXXG",
        "",
        "Use Numbers for the selection summary. For a permanent result, insert a supported aggregate formula and test its source range.",
    ),
    (
        "66",
        "Formulas, operators, references, ranges, anchors, errors and names",
        "PDDVV",
        "004 005 016 017 018 021 030 033 034 035 046 052 058 061 062 063 148 149 150 151 152 153 168 169 170 171",
        "Compile scalar results with bounded or dynamic header aliases. Use trace to find possible dependents and related charts or pivots. Verify a changed input and reopen.",
    ),
    (
        "67",
        "Function reference and syntax",
        "DGXGV",
        "016 017 018 052 055 056 057 058 064 065 066",
        "Use functions to check the official topic, local signature, compiled examples and supported argument counts. Constrain arrays to scalar consumers.",
    ),
    (
        "68-69,74",
        "Data-linked charts",
        "PDPVV",
        "012 013 014 019 020 072 073 074 096 097 098 099 100 111",
        "Use 2–366 complete numeric rows. The 2D line chart passed live endpoint edits at 21, 70 and 366 rows. Other long series have file checks only. Dense labels may be omitted visually.",
    ),
    (
        "70-71",
        "Scatter, bubble, interactive and other chart families",
        "PDUPV",
        "067 068 069 070 071 075 076 077 078 079 080 081 082 083 084 085 086 087 088 089 090 091 092 093 094 095 096 097 098",
        "All 14 standard 2D, eight 3D and four interactive palette types tested with default local styles. Source data changed in all 26 after reopen. All four native selectors advanced and returned.",
    ),
    (
        "72-73",
        "Chart removal and type conversion",
        "PXUUG",
        "",
        "No chart deletion or in-place type switch. Use a new chart or work in Numbers.",
    ),
    (
        "75-80",
        "Chart position, size and appearance",
        "PPUUP",
        "012 047 048 096 097 098",
        "Read or specify position and size at creation. Native resizing and fixed zero axis tested. Review data labels and styles in Numbers.",
    ),
    (
        "83-84,93-105,107,109-113,115,143-146,148",
        "Rich text, equations and writing tools",
        "PUUUG",
        "",
        "Inspect plain story text where available. No rich typography, equation or spelling changes.",
    ),
    (
        "114",
        "Links",
        "PDUVV",
        "058 124 125 127 128 135 136",
        "Inspect known URL records. Create a simple HTTPS destination on a new drawing. Native link indicator and stored URL checked without opening the destination. Use the app to edit links.",
    ),
    (
        "116",
        "PNG images",
        "PDUVV",
        "123 124 125 127 128 135 136",
        "Embed simple verifiable RGB or RGBA PNGs with alternative text and original proportions. Bind each asset and checksum explicitly. Reopen verified image digest and description.",
    ),
    (
        "117-118,124,126-130",
        "Image editing, galleries, video, audio and 3D objects",
        "PUUUG",
        "",
        "Inventory media and identify some drawing classes. No fetch, recording or transcoding.",
    ),
    (
        "82,119,123",
        "Shapes and text boxes",
        "PDPVV",
        "048 121 122 124 125 127 128 135 136",
        "Author single-paragraph text, rectangles, rounded rectangles and ellipses. Relabel a verified plain, unlocked, unshared text story. Checked live edit and reopen. Geometry changes need the app.",
    ),
    (
        "120-122,125",
        "Custom paths, diagrams and shape library",
        "PUUUG",
        "",
        "No Boolean shape operations, connector routing or shape library writes.",
    ),
    (
        "132,135,137,142",
        "Canvas placement, fill, size and locking",
        "PPUVV",
        "124 125 127 128 135 136",
        "Use non-overlapping rectangles, flat RGB fills and optional locks at creation. No groups, rotation, flipping or arbitrary stacking. Native size, position, styles and lock checked.",
    ),
    (
        "131,133-134,136,138-141",
        "Guides, nested shapes, captions and effects",
        "PUUUG",
        "",
        "Check hierarchy, effects and layout visually.",
    ),
    (
        "149",
        "Comments",
        "PUUUG",
        "",
        "Read scoped cell comment threads with optional text and no author traversal. Four threads and four replies checked on a public fixture. Native writing, printing and edit preservation are unverified.",
    ),
    (
        "150-159",
        "Sharing and collaboration",
        "XXXXX",
        "",
        "No invitation, cloud, Box, access, history or shared-state changes.",
    ),
    (
        "160",
        "External import",
        "GXXXG",
        "",
        "Use a separate, explicit import task if required. The writer builds native files directly.",
    ),
    (
        "161",
        "Excel, CSV and other exports",
        "PXXXV",
        "012 048",
        "Native PDF, Excel and CSV exports tested. Check the destination format independently. Series label fitting changed in Excel.",
    ),
    (
        "162-163",
        "Compaction and package layout",
        "DPPDV",
        "101 102",
        "Verify member and record equality. Compact package with nested Index.zip opened and recalculated. Numbers resaved this small control as a single file.",
    ),
]


def topics():
    guide = data("guide")
    rows = []
    for scope, area, codes, evidence, notes in GROUPS:
        codes = codes.replace(" ", "")
        require(len(codes) == len(ACTIONS) and set(codes) <= LEVELS.keys(), "bad feature codes " + area)
        for part in scope.split(","):
            a, _, b = part.partition("-")
            for k in range(int(a), int(b or a) + 1):
                title, url = guide[k - 1]
                rows.append(
                    dict(
                        n=k,
                        topic=title,
                        url=url,
                        area=area,
                        **dict(zip(ACTIONS, codes, strict=True)),
                        controls=evidence.split(),
                        scope=notes,
                    )
                )
    require(
        sorted(row["n"] for row in rows) == list(range(1, len(guide) + 1)),
        "incomplete or duplicated guide mapping",
    )
    return sorted(rows, key=lambda x: x["n"])


def search(query="", *, tasks=False):
    rows = topics()
    words = [
        {
            "pivots": "pivot",
            "columns": "column",
            "rows": "row",
            "charts": "chart",
            "names": "name",
            "formulas": "formula",
            "tables": "table",
            "filters": "filter",
        }.get(w, w)
        for w in query.casefold().split()
    ]
    selected = [
        r
        for r in rows
        if all(
            q
            in (
                " ".join(
                    [
                        r["area"],
                        r["topic"],
                        r["scope"],
                        r["url"].split("/")[-2].replace("-", " "),
                        str(r["n"]),
                    ]
                )
            ).lower()
            for q in words
        )
    ]
    result = dict(guide_topics=len(rows), matches=len(selected), legend=LEVELS)
    if tasks:
        result["tasks"] = selected
    else:
        groups = {}
        for x in selected:
            if x["area"] not in groups:
                groups[x["area"]] = {k: v for k, v in x.items() if k not in ("n", "topic", "url")} | {
                    "topic_numbers": []
                }
            groups[x["area"]]["topic_numbers"].append(x["n"])
        result["groups"] = list(groups.values())
    return result
