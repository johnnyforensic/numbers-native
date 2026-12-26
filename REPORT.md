# Numbers Native · tested scope

The [1.1 verification report](TESTED.md) covers formula highlighting, empty calculated text, larger chart sources and PDF checks. The [1.1 walkthrough](V1.1.md) reproduces these cases. The original 1.0 trials below provide the baseline for other features. The lab keeps its native evidence outside the repository.

This release creates and edits native Apple Numbers archives locally. Numbers is the authority on calculation, chart updates, pivot refresh and appearance. The authoring code writes formula programs and dependency records. It does not run a spreadsheet engine. An output with pending calculations is a candidate for native verification.

Tested on Apple Numbers Creator Studio 16.0 (7052.0.68), macOS 27.3.1 (26C91), arm64, Python 3.14.7. The new-file controls used English (US) and America/New_York. Keep this build and locale in mind when judging coverage.

## Native evidence from 1.0

Two separate end-to-end runs used an isolated, editable ledger. Both included a manual pivot refresh, save, close, reopen, a second input edit and a second refresh. The local reviewed baseline is `native/Render Costs.numbers`. The direct source plan, app finishing steps and independent checks are in the [native procedure](NATIVE.md#ledger-acceptance-test).

| State | Confirmed cash | Render A, formula and bar | Render A, pivot | Render B | Credits | Unknown |
|---|---:|---:|---:|---:|---:|---:|
| Original first charge $2.40 | $7.50 | $4.00 | $4.00 | $3.50 | 18 | 1 |
| Change to $4.40 in Numbers | $9.50 | $6.00 | $4.00 | $3.50 | 18 | 1 |
| Refresh, save and reopen | $9.50 | $6.00 | $6.00 | $3.50 | 18 | 1 |
| Change to $5.40 after reopen | $10.50 | $7.00 | $6.00 | $3.50 | 18 | 1 |
| Refresh, save and reopen again | $10.50 | $7.00 | $7.00 | $3.50 | 18 | 1 |

The other Render A charge stayed at $1.60. Song service used 18 plan credits and $0.00 cash. Dialogue service had blank cash and explicit Unknown status. The full pivot can display zero for that blank group. The editable note and summary keep the unknown visible. All seven ordinary formulas and four pivot-generated programs remained byte-identical across the reviewed saves. In a separate direct input patch only three of 1,020 records changed. The first pivot value stayed stale until [Refresh in Numbers](https://support.apple.com/guide/numbers/refresh-a-pivot-table-tanaac8c7972/mac).

Two assignments to an untouched app-created pivot further isolated field authoring. Group × Sum Units produced 6, 5, 4 and total 15 after Refresh. Group × Sum Value produced 48, 47, 49 and total 144. An input edit raised Blue from 47 to 57 and the total to 154 **only after another refresh**. Source values, field IDs, refresh identity and displayed totals were checked separately. See [the second pivot trial](NATIVE.md#start-with-a-blank-pivot).

A separate command, `create-pivot`, made new two-sheet workbooks from one reusable local control. The CLI-created Runs workbook refreshed to $7.50, a source patch changed two of 769 native records and the pivot stayed at $7.50 until Refresh. The refreshed $9.50 total and individual amounts persisted after save, close and reopen. The CLI-created Shifts example reopened at $119.00. The smallest and largest accepted source dimensions, 3 × 2 and 128 × 8, reopened with totals of 3 and 1,396 respectively.

## Formula scope

The local index maps all 355 names found in [Apple’s formula help](https://support.apple.com/guide/functions/welcome/web) to installed English signatures, help links and numeric IDs. The compiler accepts a limited set of argument shapes for 331 names that have native examples. The remaining 24 names are app-only in this version. Run `python3 -m numbers_lab functions --manual-only` for the list or `functions SUMIFS --examples` for the measured argument count and predictions. Syntax lookup supports installed translations. The JSON authoring grammar uses English names and comma separators.

| Trial | Incorrect initial results | Correct after native save | Correct after input edit | Changed as predicted |
|---|---:|---:|---:|---:|
| Operators, common functions and references | 95 | 95 | 95 | 54 |
| Extended function set | 238 | 238 | 238 | 206 |
| Row and column scopes | 33 | 33 | 33 | 29 |
| Scalar compositions | 63 | 63 | 63 | 41 |
| **Total** | **429** | **429** | **429** | **330** |

The deliberately wrong caches existed only in private test controls. After the app edits and reopen checks, all 429 original formula programs were intact. Ninety-nine expected results stayed constant. Separate trials covered a division error, propagation, guarded alternatives, recovery and four invalid references after deleting an input row. A first experimental plan confused storage and displayed base conversions. Another included the heading in an unbounded INDEX. Both were corrected and rerun. Use explicit ranges with INDEX.

A second workload exercised a 4,096-row grid, a 1,025-row sparse grid and a summary. All 8,204 deliberately wrong results were replaced in Numbers. An edit at the start changed 4,107 results. A direct patch at row 4,095 and a blank in an intervening sparse block changed 13 after calculation. The final native edit changed 11. After reopening, all 18,462 positions, 8,204 formulas and 5,196 settings matched the predicted plan. The program digest was identical at all six stages. These repeated formulas measure scale separately from function coverage.

Two opposing 1,024-formula chains used tables named Series on three different sheets. The initial native save replaced all 2,057 incorrect results. Two successive edits changed 2,054 each time and preserved the three expected constants. After the final reopen the endpoints were 1,036 and 2,059 and every formula program matched. Graph validation uses an explicit traversal stack so the same valid chain can run down or up the grid.

### Tracing dependencies

Ten pairs of saved native controls tested the input trace. It found reference paths to all 8,562 changed ordinary results across the ten comparisons. A further 32 candidates kept their prior values. These counts include repeated edits on the same cells. The trace is a list of possible effects. It excludes unsupported programs and pivot aggregation, and it never predicts a new result. On the demo, trace Logs → Runs → B2 before editing. Three of five dependent formula values should change. A linked chart and a pivot need separate checks.

## Support by action

**Direct** means the CLI reads or writes the stated native representation. **App** means a control was exercised in Numbers. A preserved record alone gives no guarantee that an unknown feature works. Additional combinations and builds need a fresh app trial.

| Area | Direct scope | App evidence and boundaries |
|---|---|---|
| Files and layout | Read ZIP and package variants. Preserve untouched objects and unknown fields on eligible transactions. New files start from pinned, local Blank controls. Up to ten tables total, on one to ten sheets. Multiple independent tables per sheet. | Native edits and saves verified, including a compact nested index. Some saves normalize container type. No password, collaboration or historical format editing. |
| Tables and values | Headers, footers, freezes, sizing, placement, blank, zero, text, Boolean, date, duration, percentages, monetary amounts and numeric formats. Up to 128 columns, 4,096 rows and 524,288 planned positions. | Long tables use the plain profile. New-file and literal edits verified at block boundaries. Formula rewrites and moves require ordinary single-block grids. |
| Formula programs | Scalar formulas including an explicit empty text result, arithmetic, comparisons, branches, ranges, mixed anchors, local, cross-table and cross-sheet references, header shorthand and restricted whole-axis references. Guarded formula replacement on simple graphs. | Input edits, recalculation, serial dependencies and errors verified in app. No general spills, volatile or remote functions, arbitrary named ranges or guaranteed argument compatibility. Unmeasured variants are experimental. |
| Structure | Move one labelled body row or column in a plain newly generated workbook. Reject a move that splits a range. | Native insert, delete, transpose, sort and subsequent edits observed. A sort can change a referent. Row-handle dragging was inconclusive. Use the app for structural changes to existing files. |
| Appearance and controls | RGB fills, typography subset, explicit formats, restricted custom suffixes, rectangular merges, conditional rules on numbers and plain text including formula results, checkbox, stepper, slider, star rating and pop-up menu on creation. | Native edits, rule changes, saved widgets and unmerge checked. Leave arbitrary rule graphs, custom designs and modified widgets to the app. |
| Filters and categories | Author simple Quick Filter exclusions and manual hide states on small tables. Read selected filter, grouping and sort state. | Quick Filter, hidden rows and columns, category grouping and sort observed. Complex filters, sort and category authoring stay in Numbers. |
| Charts | Link a new native chart to 2–366 body rows with a matching local chart control. Radar requires at least three rows. Inspect links and stored series. Edit eligible source inputs. | All 26 options in the original small-grid trial updated with input changes, including 14 two-dimensional, 8 three-dimensional and 4 interactive variants. Interactive selectors exercised. Arbitrary redesign and chart relinking remain outside the writer. |
| Pivots | Inspect source, fields, refresh ID and saved labels. Create a new two-sheet pivot workbook from one pinned local control, or configure an existing untouched placeholder. One text row and a numeric sum. Preserve populated pivots during eligible source edits. | Numbers creates the initial control and performs all refreshes. Unknown pivot-generated formulas are retained. A settled ordinary calculation state cannot certify a current pivot. |
| Canvas | Plain text, rectangle, rounded rectangle, ellipse, HTTPS links, approved PNGs, accessible descriptions, locks, flat sheet backgrounds, tab colors, narrow text replacement. | Editable text, image bytes, links and locks checked on synthetic documents. Link destinations were never opened. No arbitrary rich text, audio, video, image editing or premium template handling. |
| Notes and templates | Selected cell comment threads can be read with optional text. Only pinned synthetic controls are used to create files. | Read-only public comment fixture and 40 installed template structures. Native comment entry was inconclusive. No author lookup, collaboration, template publishing or automatic conversion. |
| Print and export | Inspect a paired PDF after saving a staged copy in Numbers and check selected CSV, TSV and XLSX outputs. | Three PDF pages visually reviewed, 31 PDF checks and 54 workbook assertions. Native CSV and XLSX exports checked, with a chart label autofit warning in the Excel path. No receiving-app round trip or physical printing. TSV inspection has no native export proof. |

For exact operations, use the [guide matrix](FEATURES.md) covering 174 linked topics, [local search](Guide.html), [authoring rules](AUTHORING.md), [format notes](FORMAT.md) and [test procedures](VERIFY.md). The script in the local guide was exercised offline with a simulated document. Browser appearance was not verified.

## Reproducibility in the original lab

| Test environment on this Mac | Passed | Skipped | Failed |
|---|---:|---:|---:|
| Full lab with all fixtures | 306 | 0 | 0 |
| Isolated extraction with no controls | 143 | 163 | 0 |
| Same extraction after local control registration | 228 | 78 | 0 |

These are three runs of the same suite. The portable source omits native captures and external test fixtures, so the 78 research-dependent tests stay skipped after registration. The isolated CLI built six sample files, including two workbooks with new pivot fields. It also read, staged and edited a synthetic ledger without creation controls. A fresh Codex skill lookup returned exactly one enabled user definition from the home and lab directories.

The control manifest holds 171 snapshots, including intermediate and intentionally incorrect examples. The integrity pass checked 134,289 records in 15,325 streams across those snapshots. This is a volume measurement. Native trials and software test counts are separate.

The original lab retains its synthetic controls, observations and output reports separately. Offline replay compares file contents with independent plans. It cannot witness an app operation. The 10 read-only public compatibility fixtures contained 1,108 cells and 411 formula entries, including 44 opaque programs. Those files were neither edited nor opened in Numbers.

Read-only checks also covered 40 installed Traditional templates present in the chooser metadata without the `_PM` marker. They contained 78 sheets, 162 tables, 10,571 stored cells and 4,890 ordinary formula programs. The reader reconstructed 2,580 programs exactly and displayed 2,302 more for inspection only. Eight category-reference programs remained opaque. The 5,154 IWA streams passed the byte-preservation check in memory. These checks did not instantiate or edit the templates.

The source ZIP excludes native templates, app resources, personal documents, research controls, workbooks, exports, installed dependencies and absolute local paths. Keep the installed lab and private controls together. On another Mac, follow [installation](VERIFY.md#new-source-installation) and repeat native verification before relying on created files.
