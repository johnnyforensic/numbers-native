# Numbers Native 1.1 verification

The public source was checked on Apple silicon with Numbers 16.0 (7052.0.68), macOS 27.3.1 (26C91) and Python 3.14.7. New workbooks used English (US) Blank controls. Repeat the native checks on your own build before relying on the results.

## Automated checks

Run `python3 -m unittest discover -v` from the repository root. These are separate runs of the same 343 tests, including all 311 tests from the 1.0 public release. Skipped tests are excluded from the pass count.

| Source and inputs on the test Mac | Passed | Skipped | Failed |
|---|---:|---:|---:|
| Fresh source, no controls | 161 | 182 | 0 |
| Same extraction after local control registration | 265 | 78 | 0 |
| Same code with the full development fixtures, kept offline | 343 | 0 | 0 |

The first two runs used a temporary home directory and a fresh source extraction. The second added ten table controls, 26 chart controls and one pivot control made in Numbers. The 78 remaining tests need archived native saves, additional comparison files or research helpers. Those inputs stay outside the public repository. Counts can differ when optional tools such as Node are missing.

A separate installation check verified the package manifest, reproduced its ZIP, installed the skill in an isolated home, checked the path and repeated installation without changing it. The CLI compiled [Timber](examples/Timber.json) and [Signals](examples/Signals.json) from one synthetic control without registering a full set. A mismatched control was refused. It also staged and edited a copy of a synthetic ledger without creation controls and rejected the result as unsettled until recalculation.

After registration the same CLI built the [ledger](examples/RenderCosts.json), [chart atlas](examples/charts/Atlas.json), [drawing example](examples/canvas/Objects.json), small workbook, three [time series](examples/series.py) and two pivot workbooks. Both new pivots correctly required manual refresh. These command-line checks cover file structure and stored data.

An additional offline replay rechecked the original 171 synthetic controls, 429 formula cases, both ledger trials and all ten sets of input traces. It found reference paths to all 8,562 previously observed result changes. The retained ledger PDF and workbook passed 31 PDF checks and 54 assertions. These comparisons use earlier native saves. They are separate from the automated test counts.

## New checks in 1.1

The [Signals trial](V1.1.md#highlight-the-result-of-a-formula) places three ordered rule sets on 12 formulas. Its checks distinguish a blank input, a known zero and a formula with an empty text result. Negative cases cover a missing prediction, a stale rule, a changed formula, a direct build submitted for PDF proof and a PDF or workbook that changes during inspection.

The [series generator](examples/series.py) produced files at 21, 70 and 366 days with 46, 144 and 736 formulas respectively. In separate file tests, each of 26 chart types was built at 21 and 366 points. The tests checked every numeric point, labels, source programs and dependency storage across the 128-row and 256-row boundaries. A 367-row source failed without emitting a file. These 52 builds test archive structure. The example’s separate `--expect` option also checks the predicted series for all 365 allowed lengths from 2 to 366 days. The native trials cover the specific cases listed separately.

## Live trials in Numbers 16.0

The trials used new, fictional workbooks. Only staged copies were opened in Numbers. The final checks covered 15 saved states across seven working copies. Each state was reopened, the original and baseline still matched byte for byte, and the formula programs were unchanged. Live edits were observed in the app. The separate `replay` checks pair changed values with paths through the saved references.

### Formula results and highlighting

In Signals, changing the blue input from 3 to 8 changed the doubled amount from 6 to 16, the amber Review status to green Ready and the empty total to green 16. The native rule editor still showed the two ordered numeric rules on C2. A direct `edit` of the original input on a separate copy also produced 16, Ready and 16 after Numbers recalculated. Changing 8 back to 3 in Numbers restored the original colors and empty total. The zero remained numeric and highlighted. The blank input and empty results stayed uncolored. All four saves passed 59 assertions each and matched 25 positions, 12 programs and 31 table settings each.

A separate 16-formula trial used deliberately wrong initial caches. Numbers replaced them on opening. An empty text result had length zero and passed `ISTEXT`. Only the untouched input passed `ISBLANK`. A reference to the untouched input and an `INDEX` lookup of it each returned zero. For a range containing an absent input, zero and computed empty text, `COUNTBLANK` returned 2, contrary to the initial prediction of 1. `COUNTA` also returned 2. These counts overlap. After an input edit changed the empty text to 6, the counts were 1 and 2. The same edit changed a division-by-zero error and its `IFERROR` fallback from an error and empty text to 0.5 each. Both saves passed the corrected 58 assertions and all seven changed formula results traced back to the edited input.

### Longer linked charts

Each workbook had three sheets, seven tables and a native 2D line chart. The first and last readings were initially 11 and 14. The first was changed to 29, then the last to 37. Each change moved the corresponding endpoint, left the other endpoint in place and updated the colors and count of high days. The count advanced from 0 to 1 to 2.

| Body rows | Cell positions per save | Formulas per save | Original total | First edit | Last edit |
|---:|---:|---:|---:|---:|---:|
| 21 | 162 | 46 | 138 | 156 | 179 |
| 70 | 456 | 144 | 434 | 452 | 475 |
| 366 | 2,232 | 736 | 2,208 | 2,226 | 2,249 |

All nine saves matched the independent day labels, numeric series, formula programs, rule selections and totals. For the annual workbook, the 2,265 dependency coordinates remained unique and unchanged on all three saves. The [format notes](FORMAT.md#conditional-formula-results-and-linked-ranges) describe the ordering correction made during testing. Each of the six edits changed five connected formula results. Long-series live coverage is specific to this chart type and layout. The other chart families at these lengths have file tests only.

### Exports

Two Signals PDFs and five series PDFs passed 151 PDF assertions across 17 pages. All pages were visually reviewed. PDFKit reported no outlying glyphs. The annual sheets reached 8,248 points in height. The plotted axis used a subset of the day labels, and all 366 daily readings were present in the exported table. A five-row Signals CSV matched every field. The CSV does not preserve the distinction between an empty formula result and a blank input.

## Earlier 1.0 checks in Numbers

Two staged workbooks built with `--control` were edited in Numbers, saved, closed and reopened. The original files passed their source audits. In the reopened copies, strict comparisons matched all 20 cells and the three original formula programs against the independently updated plans.

| Test | Change in Numbers | Before | After edit and reopen |
|---|---|---|---|
| [Quick start](README.md#create-your-first-workbook) | B2 from 2.4 to 3.4 | B4 was 4 | B4 was 5 |
| Lookup variation | B2 from 2.4 to 1.4 | B4 was 4 and C4 was Oak | B4 was 3 and C4 was Pine |

To reproduce the variation, add a third column to Timber with the heading `Largest`, blank cells C2 and C3, and `=INDEX(A2:A3,MATCH(MAX(B2:B3),B2:B3,0))` in C4. Use `Oak` as the initial expected result. Update the column widths to `[150,110,120]`. Stage a fresh copy before editing B2.

The [original trial report](REPORT.md) records the earlier 306-test development suite and separate live trials, including 429 formula cases. The public 1.0 source added five regression tests for one-file setup and saved formula text. All 311 baseline tests ran again before the 1.1 changes. Neither automated test counts nor stored values alone prove live recalculation. Follow the [native acceptance procedure](NATIVE.md#ledger-acceptance-test) to check formula changes and pivot refresh separately.

## Repeating the checks

- [Set up local controls](VERIFY.md#local-controls) using only fresh synthetic data.
- Run `python3 build_reference.py --check` to compare the generated guide and matrix with their source data.
- Run `python3 release.py` to verify the source file list and build a reproducible package in memory.
- When reporting a problem, include the Numbers build, language, exact action, expected result and observed result. Use a minimal fictional example. Keep real workbooks, logs and personal paths private.
