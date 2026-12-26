# Writing an editable Numbers workbook

Start in the folder containing this file. Use `python3 -m numbers_lab --help` for the command list. CLI examples assume a fresh private working directory and [registered local controls](VERIFY.md#ten-local-table-controls) for creation. To try one plan without registration, pass the same `--control PATH.numbers` to `lint` and `create`. See the [one-table example](README.md#create-your-first-workbook).

```sh
umask 077
work="$(mktemp -d "$HOME/Numbers-work.XXXXXXXX")"
python3 -m numbers_lab doctor
python3 -m numbers_lab functions SUMIF --examples
python3 -m numbers_lab lint examples/RenderCosts.json --programs
python3 -m numbers_lab create examples/RenderCosts.json "$work/Costs.numbers"
python3 -m numbers_lab check "$work/Costs.numbers" --spec examples/RenderCosts.json --strict
```

**A successful compile confirms storage. Only Numbers can settle the results.** The compiler writes the predicted values supplied in the plan and requests recalculation. Every new formula needs an independent prediction, a meaningful change in a test copy, and a check in Numbers. [Follow the native procedure](NATIVE.md) before delivering.

## Design the data first

Identify one row's meaning, its units, what makes it unique and which values a person will edit. Use a plain rectangular source with stable labels. Put summaries in separate tables. Distinguish the amount the user knows, the unit of measure and the reason a value is missing. Reserve blank cells for genuine unknowns. Give each new input a visible heading and each amount an explicit display format.

An example ledger keeps cash in B, credits in C and status in D. The confirmed cash formula is `=SUMIF(Logs::Runs::D2:D6,"Confirmed",Logs::Runs::B2:B6)`. A separate `=COUNTIF(Logs::Runs::D2:D6,"Unknown")` makes missing quotes visible. Summing credits separately keeps their unit intact. Check the vendor sum against confirmed cash. The example compares two render vendors and assumes every cash entry for them is confirmed. For a multi-status ledger use `SUMIFS` with both vendor and status, and revisit the list of vendors whenever the source grows.

## A small plan

```json
{
  "sheets": [{
    "name": "Proof",
    "tables": [{
      "name": "Inputs",
      "footer_rows": 1,
      "column_widths": [150, 110],
      "rows": [
        ["Material", "Amount"],
        ["Oak", 2.4],
        ["Pine", 1.6],
        ["Total", {"formula": "=SUM(B2:B3)", "expected": 4}]
      ]
    }]
  }]
}
```

The file [Timber.json](examples/Timber.json) is the same example. Save plans as UTF-8 JSON. Unknown fields, repeated JSON keys and ambiguous names are refused. Numbers treats a sheet as a canvas. Every A1 address belongs to one named table. Give tables distinct names on the same sheet. Qualify a repeated table name with the sheet.

| Level | Required | Optional fields and limits |
|---|---|---|
| Workbook | `sheets` | 1–10 sheets, at least one table on each, at most 10 tables total |
| Sheet | `name`, `tables` | `background` and `tab_color` as `#RRGGBB`, `landscape` as Boolean, `print_scale` from 0.1 to 4, `charts` and `objects` |
| Table | `name`, `rows` | Rectangular array of 1–4,096 rows and 1–128 columns. Leave a body row and a body column |
| Bands | — | `header_rows` and `header_columns` default to 1. `footer_rows` defaults to 0. Each can be 0–5. Set `header_columns` to 0 for a numeric first column. Header cells require trimmed plain text or null |
| View | — | `repeat_headers` and `show_title` default to true. `freeze_rows` and `freeze_columns` default to true for existing header bands |
| Layout | — | `position: [left, top]`, `row_height` or `row_heights`, `column_widths`. Heights 16–1024 pt, widths 22–2048 pt. Lists must match the full table, including headers and footers |
| Decoration | — | `formats`, `styles`, `controls`, `highlights`, `merges`, `quick_filter`, `hidden_rows`, `hidden_columns` |

Use trimmed names up to 100 characters. Avoid colons and tabs. Table widths default to 110 pt per column and heights to 27 pt per row. Tables without positions stack vertically. The writer checks the declared frames for collisions and reserves space above titled tables. Font metrics, wrapped content and the print area still need a visual check. Leave extra space beside and below long labels.

Allow no more than 524,288 positions across all tables, including blanks. Width and height are each capped at 100,000 pt per table. For 4,096 rows, choose `"row_height": 22`. On tables above 256 rows use a plain grid. Styles, data formats and formulas can be specified at creation. Leave out controls, highlighting, merges, Quick Filter and hidden rows or columns. The long-table example is a generator in [examples/long_table.py](examples/long_table.py). Follow the [large table test](VERIFY.md#long-tables) to check boundary references and sparse blocks.

### Cell values

| Plan cell | Stored meaning |
|---|---|
| `null` | Blank, possibly with a separate style or format |
| `0` | Known numeric zero |
| `"0014"` | Text that keeps its leading zeros |
| `true` or `false` | Boolean |
| `12.25` | Number with ordinary JSON parsing |
| `{"number":"12345.6700"}` | Exact decimal input with up to 34 significant digits. Use this for values that may not survive binary floating-point parsing |
| `{"date":"2024-02-29"}` | Gregorian calendar date |
| `{"date":"2024-02-29T16:45:30"}` | Local wall-clock time. No zone offset. Supported years 1583–9999 |
| `{"duration":5400}` | 90 minutes, stored in seconds to whole milliseconds |
| `{"formula":"=B2*2","expected":4.8}` | Native formula with an explicit numeric prediction |
| `{"formula":"=IF(ISBLANK(B2),\"\",B2*2)","expected":""}` | Empty text predicted for a formula while B2 is blank |

Text is literal, including a leading `=`. A formula is always an object with exactly `formula` and `expected`. Strings may contain line breaks inside body cells. Use null for an empty cell. The reader exposes numbers as decimal strings with an explicit kind to avoid losing precision. Supply a number or an exact-number object when asserting numeric equality.

### Calculated empty text

Use `""` as the explicit `expected` value when an expression returns a zero-length string. This is a typed result with a formula. Use `null` for a physically empty input. A missing result forecast, `"expected":null`, an untyped error and a standalone empty text literal are rejected. To test a saved formula error use `kind: "error"` and the specific error in an assertion. Never use an empty forecast to hide an error.

Write the empty branch explicitly. Apple documents how omitted branches behave in [IF](https://support.apple.com/guide/functions/if-ffa5834118/web). If an unrecorded amount must stay distinct from zero, use [ISBLANK](https://support.apple.com/guide/functions/isblank-ffa57eb830/web) on the original input. Check the downstream formula separately. Use automatic formatting for a result that switches between text and numbers. [Signals](examples/Signals.json) gives a complete example.

In the [Numbers 16.0 trial](TESTED.md#formula-results-and-highlighting), `ISBLANK` returned false on a formula returning `""`, and `LEN` returned 0. For a range containing a physical blank, a numeric zero and that empty text, both [COUNTBLANK](https://support.apple.com/guide/functions/countblank-ffa5a1ef74/web) and [COUNTA](https://support.apple.com/guide/functions/counta-ffa5b36220/web) returned 2. Avoid treating those counts as complementary. For missing data, count explicit statuses or check the input cells themselves.

## Choosing and compiling formulas

Consult the [local function index](Guide.html#functions), the installed Function Help and [Apple's Formulas and Functions Help](https://support.apple.com/guide/functions/welcome/web). Choose a function that fits the requested result and the available inputs. The CLI can show an installed translation without changing the spreadsheet.

```sh
python3 -m numbers_lab functions SUMIFS --examples
python3 -m numbers_lab functions XLOOKUP --language fr
python3 -m numbers_lab functions --concepts references
python3 -m numbers_lab functions --manual-only
python3 -m numbers_lab functions --writable
```

The writer uses English names, `.` decimals, commas between arguments and `::` for table scope. Use `local_name` and `syntax` to understand an installed localization. `writer_arity` lists accepted argument counts and `native_trial_arity` lists those actually observed. An example gives the source plan, cell, changed input and two predictions. Read that plan to learn the types and ranges involved. Recheck the local app if its version or language changes.

| Example | Interpretation |
|---|---|
| `=B3*C3` | Two relative references in the current table |
| `=$B$3`, `=B$3`, `=$B3` | Lock both axes, the row or the column when filling a formula |
| `=SUM(Parts::D2:D5)` | Refer to Parts on the same sheet, or a uniquely named table |
| `=SUM(Logs::Runs::$B$2:$B$6)` | Explicit sheet, table and anchored bounded range |
| `='Team''s log'::Runs::B2` | Single-quoted name with an apostrophe doubled |
| `=SUM(Logs::Runs::B)` | Native whole-column reference under a supported aggregate |
| `=SUM(Logs::Runs::$B:$C)` | Anchored column span. Only combine columns with compatible units |
| `=SUM(Logs::Runs::3)` | Qualified whole row. Use a bounded range if the row mixes units |
| `=SUM(Logs::Runs::[Cash])` | Plan shorthand that resolves one unambiguous bottom header row label to the current body range with both axes fixed |
| `=SUM(Logs::Runs::[[Cash]])` | Plan shorthand that resolves that label to an anchored whole column |

Both bracket forms are conveniences of this compiler. The native program stores a reference. Use the resolved expression from `lint --programs` to check the bounds. For explicit cells, use ordered ranges and matching endpoint locks. Opposing mixed endpoint locks are allowed on a two-dimensional rectangle. Names resolve with Unicode normalization and case folding. Use quoted names for punctuation. Arbitrary text labels, workbook-wide invented names, dynamic indirection and external workbooks are outside the parser. [See Apple's reference conventions](https://support.apple.com/guide/numbers/calculate-values-using-data-in-table-cells-tan727173a8/mac).

- Arithmetic supports `+ - * / ^`, unary minus, postfix `%` and parentheses. Comparisons support `= <> < <= > >=`. Concatenate strings with `&`. Use double quotes in string constants and double any embedded quote. Parenthesize signed powers, chained powers and nested comparisons explicitly.
- Use `SUMIF` or `SUMIFS` for conditions. Make every criteria range align with its corresponding data range. Validate lookup dimensions and match modes. Keep `INDEX` bounded. In a native trial `INDEX(B,1)` selected the header, while an aggregate on B skipped header and footer values.
- `MONTHNAME` accepts a month number. Use `MONTHNAME(MONTH(B2))` for a date. Verify localized text and time separately from dates. Some base conversions store a numeric result and apply a numeral display format.
- Supported array-producing calls such as `FILTER`, `UNIQUE` and `SEQUENCE` can appear only in checked scalar combinations. Look up the exact example. Naked ranges, standalone spills, arbitrary array nesting and unrestricted regular expressions are excluded. Use Numbers for unsupported expressions. Never synthesize a matching constant instead.
- The compiler checks address bounds, known function IDs, argument counts, selected shapes and dependency cycles. It deliberately rejects risky structures. It does not validate every argument domain, evaluate results or approximate the full Numbers calculation engine. Treat unseen combinations as experimental. The current limits include 1,500 formula characters, 120 expression nodes and a dependency expansion cap of two million positions.
- Inspect stored errors using `read FILE --errors-only`. Correct the upstream input and watch the dependent results recover in Numbers. A fallback that masks an error must have the meaning intended by the user.

## Formatting and interactive cells

Use a cell or a rectangular range as a key. Avoid overlapping rules of the same type. This fragment belongs inside a table.

```json
{
  "formats": {
    "B2:B6": {"kind":"currency","currency":"USD","decimals":2,"thousands":true},
    "C2:C6": {"kind":"percentage","decimals":1}
  },
  "styles": {
    "A1:C1": {"fill":"#102B3C","color":"#FFFFFF","bold":true,"size":12,"wrap":false},
    "B2:B6": {"align":"right","vertical":"middle","inset":6}
  }
}
```

Store 0.125 for 12.5%. Currency is a numeric amount with format settings. Supported currencies are USD, EUR, GBP and JPY. Choose `number`, `currency`, `percentage` or `scientific` with 0–12 decimals. Non-scientific displays also support thousands grouping and `minus`, `red`, `parentheses` or `red-parentheses` negatives. Accounting mode determines its own negative treatment. Other formats include `text`, `fraction`, `numeral`, `date` and `duration`. Try [Types.json](examples/Types.json) for exact combinations. Supported date patterns are listed in `numbers_lab/cell_formats.py`. Custom suffix formats use `custom_number`, `custom_text` or `custom_date`, a distinct name and a short suffix beginning with a space. [Rules.json](examples/Rules.json) demonstrates all three.

Styles accept flat colors, `bold`, `italic`, `underline`, `strike`, point `size` from 6 to 96, `wrap`, `inset` from 0 to 36 and horizontal `align` or `vertical` alignment. Explicit overrides inherit other properties from a local style. Inspect the settled workbook to see how Numbers normalized them.

| Control or operation | Plan and limitations |
|---|---|
| Interactive input | `"controls":{"B2":"checkbox","B3":"rating"}`. Checkbox uses Boolean and rating uses a whole number from 0 through 5. Slider and stepper require aligned numeric increments. Popup uses a list of unique plain text choices containing the current value. See [CellControls.json](examples/CellControls.json) |
| Conditional highlighting | Map a body range to 1–10 ordered rules. Require `when`, `value`, `fill` and `color`. Numeric tests use `eq ne lt le gt ge`. Use `text_is` for plain ASCII. Use ordinary body literals or typed formula results. Keep rules separate from controls, custom formats and merged cells. Check the winning rule after changing an input |
| Merges | `"merges":["B2:C2"]`. Body only. Keep plain text or blank at the top left. Other positions must be empty, free of styles and unreferenced |
| Manual hiding | `"hidden_rows":[3],"hidden_columns":["C"]`. Only body positions, with visible content left over |
| Quick Filter | `"quick_filter":{"column":"B","hide":[6,7]}`. One header row. The entire column body must contain simple integer or text literals. Hide 1–32 distinct existing values and leave visible rows. See [Visibility.json](examples/Visibility.json) |

A rule list is evaluated in order. The first match wins. The reader reports one-based `applied_rule`, `null` for no match, and `cache_consistent` for a recognized comparison. The selected style before opening is provisional. Change a precedent in Numbers to verify that the style updates. A table with known formula rules permits a guarded `set` on an unhighlighted ordinary input. Change rule definitions, highlighted cells and formulas on that table in the app.

## Charts, shapes and pictures

The local chart controls support [26 types](examples/charts/Atlas.json). Run `doctor` to list what is registered. A chart lives in `charts` on the destination sheet. It references the named source table. Omit `source_sheet` for the same sheet.

```json
{"type":"bar","source_sheet":"Summary","table":"Vendor cash","box":[50,470,510,220]}
```

Use the full table, one header row, no footer, 2–366 body rows, distinct series titles and numeric points without gaps. Use one text header column for categories and up to six numeric series. Pie, donut and 3D pie require one nonnegative nonempty series and a square box. Mixed and two-axis charts take two series. Radar needs at least three categories. Scatter and bubble charts have zero header columns and take X and Y, plus a size column for bubbles or another Y for interactive scatter. Check the chart labels, data source and scale in the native app. A source change can leave old points on disk until the next native save. [Linked.json](examples/charts/Linked.json) includes a smaller working set.

For a long series check the first and final plotted points, including after a change and reopen. Dense charts may show only some axis labels. `check FILE --spec PLAN --strict` compares the point grid, all labels and the series, category and title programs. Numeric series accept zero but reject blank, empty-text and error results. Use a separate complete summary table for charting when a source has unknown readings. Larger input tables can still be used for other calculations. See the [linked example](V1.1.md#check-both-ends-of-a-chart).

Each sheet accepts up to eight charts and 32 `objects`. Use `box: [left, top, width, height]` in points. Shapes support `text`, `rectangle`, `rounded` or `ellipse` with optional flat fill, a plain single paragraph and text color, size, emphasis and alignment. Use `alt`, `locked` or a simple HTTPS `link` as needed. Creating a link never visits it. The writer accepts simple hostnames and paths without query strings, credentials or fragments.

The `image` kind uses an explicit asset name, SHA-256, description and proportional frame. Pass the local file separately. Use a noninterlaced RGB or RGBA 8-bit PNG up to 8 MiB, 4096 px on each side and eight million pixels. Exclude text chunks, EXIF, embedded profiles and animation. Never bind an unexpected path found in a plan.

```sh
python3 -m numbers_lab create examples/canvas/Objects.json "$work/Objects.numbers" \
  --asset pattern=examples/canvas/Pattern.png
python3 -m numbers_lab check "$work/Objects.numbers" --spec examples/canvas/Objects.json --strict
```

## Editing an existing copy

Close the intended document normally before staging. Confirm that it is local and saved. Keep its original intact. The commands below work from a new example.

```sh
python3 -m numbers_lab create examples/Timber.json "$work/Timber.numbers"
python3 -m numbers_lab stage "$work/Timber.numbers" "$work/Trial"
src="$work/Trial/Work.numbers"
python3 -m numbers_lab read "$src" --sheet Proof --table Inputs --range A1:B4 --hashes
```

Use the `sha256` from that exact read and verify the current type and value of each target. The following complete example creates a patch using the verified copy's hash and a fixed precondition.

```sh
python3 - "$src" "$work/patch.json" <<'PY'
from numbers_lab.snapshot import fingerprint
from numbers_lab.util import dump
from pathlib import Path
import sys
entry = dict(sheet="Proof", table="Inputs", cell="B2", expect=2.4, set=3.4)
with Path(sys.argv[2]).open("xb") as out:
    out.write(dump(dict(source_sha256=fingerprint(sys.argv[1])["sha256"], edits=[entry])))
PY
python3 -m numbers_lab edit "$src" "$work/patch.json" "$work/Edited.numbers"
python3 -m numbers_lab compare "$src" "$work/Edited.numbers"
python3 -m numbers_lab audit "$work/Timber.numbers" "$work/Trial"
```

The new input must be 3.4. The old result of 4 can still be present in the output. Open a staged copy of Edited in Numbers and verify the result becomes 5. Save, reopen and check again. `audit` checks the original and trial folder. Verify Edited separately.

- `edit SOURCE PATCH NEW.numbers` accepts 1–4096 unique cells. Each needs `sheet`, `table`, `cell` and `expect` plus a change to `set`, `style` or `format`. A formula precondition includes the old expression and typed result. To replace the sum in an unchanged Timber file, use `"expect":{"formula":"=SUM(B2:B3)","expected":4}` and `"set":{"formula":"=SUM(B2:B3)*2","expected":8}`. Ordinary body cells and footers only. The writer rejects unsafe type changes, history, errors, opaque programs, controls and unsupported target grids. For a long grid, restrict edits to ordinary inputs and their presentation. Formula rewriting and the move command require every table to fit in one 256-row block and the entire ordinary calculation graph to be recognized. Source literals under a chart or pivot can be eligible when formula rewriting is blocked. Review `pivots_to_refresh_in_numbers` and `charts_to_verify_in_numbers`.
- `relabel SOURCE LABEL NEW.numbers` changes one plain uniform standalone drawing story. Include `source_sha256`, `sheet`, integer `id` and `story` from the object in a sheet read, exact old `expect` and new `text`. Do not use on protected, shared, annotated or rich content. Recheck wrapping and clipping.
- `move SOURCE MOVEMENT NEW.numbers` works on a simple labelled grid before its first native save. Provide `source_sha256` and the fields below. Row numbers start at 1. Column letters use the same convention as A1. The destination is the final place of the moved item. The old destination's label serves as a second precondition. Both header bands are required. The operation refuses disjoint ranges, hidden or extended data and unsupported edit history. It follows both fixed and relative references to moved cells. Use the app for other structural changes and sorting.

```json
{"sheet":"Workshop","table":"Parts","axis":"row","from":3,"to":5,"label":"Ash","destination_label":"Pine"}
```

This fragment is for [Moves.json](examples/Moves.json). With source hash added, move Ash first. A separate column request can then move `B` to `C` with labels `Units` and `Price`. Get the new hash before each change.

## Pivot fields and comments

### New pivot workbook

Use `create-pivot PLAN NEW.numbers --row LABEL --sum MEASURE` with the [local pivot control](VERIFY.md#optional-pivot-control). Its input is a one-sheet, one-table source plan. It creates the source sheet and a second sheet named after the table with ` Pivot` appended. The second sheet opens with a configured **empty** pivot. The previous timestamp belongs to the control until the first manual Refresh. The CLI never supplies the displayed totals.

- Use 3–128 total rows and 2–8 columns, including one header row and one header column. Leave out footers, formulas, charts, objects, controls, sorting, filtering and decorative sheet properties. The source table can have row heights, widths, explicit styles and a supported monetary format.
- Use distinct column headings and at least two group labels. Headings and labels may contain ASCII letters and single spaces up to 48 characters. Capitalization variants of the same label are ambiguous. Choose the exact first heading as `--row` and another numeric heading as `--sum`.
- Other columns accept plain text, numbers or two-decimal USD, one kind per column. Allow blank cells within a column, with at least one populated value. Apply a currency format consistently over the entire body column, including formatted blanks. Use the app for other locales, multiple grouping levels or other aggregations.
- The reader can see physical group values, which can differ from displayed order. Check the displayed grand total manually. Use [Runs](examples/pivots/Runs.json), [Shifts](examples/pivots/Shifts.json) and the [native acceptance steps](NATIVE.md#create-a-new-pivot-workbook).

### Existing blank pivot

`configure-pivot SOURCE PATCH NEW.numbers` takes a saved file with exactly one new, unconfigured 10 × 5 pivot placeholder on its own sheet. Use the complete source table when creating it in Numbers. The measured layout has one header row, one header column and no footer. Use a plain table of literals, at least two unambiguous text groups in A and one consistent numeric or currency measure with at least one known value. Do not combine cash and credits. The source, pivot, axis identities, headings, shadow table and placeholder are checked before writing.

This example uses [Records.json](examples/pivots/Records.json) after the [native shell step](NATIVE.md#start-with-a-blank-pivot). Replace the placeholder hash with the `sha256` of the exact staged source. Use an unmodified original for every configuration trial.

```json
{
  "source_sha256": "replace-with-the-current-64-digit-hash",
  "sheet": "Records Pivot",
  "table": "Records Pivot",
  "source_sheet": "Source",
  "source_table": "Records",
  "row": "Group",
  "sum": "Units"
}
```

This narrow operation creates field bindings. It leaves the pivot empty and the previous refresh identifier unchanged. Check the selected fields in Numbers, explicitly refresh, compare each expected group by name and inspect the displayed grand total. Save, close and reopen. Freshness cannot be inferred from a populated pivot.

### Cell comments

`comments FILE --sheet NAME --table NAME --range A1:B4` lists recognized cell threads with reply relationships. Omit the range for the whole table. Messages are excluded unless `--text` is requested. Author records are never traversed by this command. Keep any returned text private. Creation, resolution, editing and threaded collaboration belong in Numbers.

## Trace an input or a total

A trace can help choose which results to verify and which controls need attention. It reads the original formula programs. It needs no creation controls and never opens Numbers.

```sh
python3 -m numbers_lab trace "native/Render Costs.numbers" --sheet Logs --table Runs --cell B2
python3 -m numbers_lab trace "native/Render Costs.numbers" --sheet Summary --table Reconciliation --cell B3
```

In the first trace, the charge can affect the total and both vendor calculations directly. Two reconciliation cells refer to those results. The related chart uses the vendor table. The pivot uses the original Runs table and needs a separate manual refresh. After the first charge increases by $2, the total, Render A and the vendor sum each rise by $2. Render B stays fixed because the condition selects another name. The difference stays zero because both sides increase equally.

The second query starts at that difference. Its two direct references point to the confirmed total and the vendor sum. Four other formula cells contribute in all. Run the same command on any of them to inspect the next references. Sheet and table names disambiguate repeated coordinates.

- `direct_references` gives the selected formula's current ranges and anchor tokens. A branch argument may be inactive. The command never evaluates conditions or displays cell values or complete formula text.
- `upstream` and `downstream` count formula cells once each. Distance is the shortest number of formula references from the selected cell. `--limit N` controls rows printed per direction, from 1 to 10,000, with 80 by default. Counts include rows beyond the display limit.
- `related_charts` and `source_pivots` identify table-level links from the selected or downstream tables. Verify the actual series, field and summary in Numbers. Chart label links, hidden models and pivot calculations can be outside this trace.
- The graph includes only programs the compiler can reproduce exactly, up to 100,000 formulas, 100,000 positions per range and two million references after expansion. Inspect skipped counts, unresolved links and notes. Use the app for unsupported formulas, groupings, merges or unrecognized references. Sheet and table labels may still be sensitive.

## Checking results

`check FILE` inspects structure. Read `stored_errors`, `opaque_cells`, `opaque_formulas`, `notes` and `pending_recalculation` even on success. Use `--spec PLAN --strict` to compare a whole planned workbook including encoded formula bytes. Use `--settled` to reject pending ordinary calculations and empty pivots. A settled status does not test pivot freshness. The ordinary and pivot formula counts are listed separately. The ledger demo has seven ordinary programs and four internal opaque pivot programs.

For targeted checks, `--expect ASSERTIONS.json` supports `no_errors: true`, `pending_recalculation` and lists of `cells`, `charts` or `pivots`. Every cell assertion uses sheet, table and cell plus at least one check. Available checks are `kind`, `value`, `formula` as Boolean, normalized `expression`, `program_sha256`, `format`, `control`, `error` and `applied_rule`. Compare formulas with their normalized fully qualified expressions. Use [Base.json](examples/expect/Base.json) for a simple one-series chart and a one-row-field sum pivot. Audit totals by label in the app. Physical pivot rows and displayed rows can differ.

A decoded formula can return text that Numbers stores as rich text. For a canonical program a `value` assertion compares the exact string. Include `kind` to require a specific storage type. Literal checks and edit preconditions still require matching cell types.

Use a separate baseline and final save with `replay BEFORE AFTER BEFORE_ASSERTIONS AFTER_ASSERTIONS`. It requires unchanged programs, a changed input and at least one changed ordinary formula result. Every asserted changed result needs a recognized reference path from an asserted changed input. Use separate pivot assertions for the refreshed groups. Pair it with the actual observed edit. For intentionally changed formulas, use separate `check` and `compare` reports. Never claim native behavior from a replay alone.

For a saved, populated pivot run `check-refresh OLD NEW AFTER_ASSERTIONS --before-expect BEFORE_ASSERTIONS`. Between saves perform only Refresh. Include the same group labels in both assertion files. The check requires one stable pivot binding, unchanged ordinary table contents and program hashes, a new refresh identity and a changed asserted group amount. For a configured but empty pivot omit `--before-expect`. This narrower test checks initial population and keeps the source fixed. These checks cannot establish who performed the refresh or validate an unasserted group.
