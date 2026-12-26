# Numbers Native 1.0 verification

The public source was checked on Apple silicon with Numbers 16.0 (7052.0.68), macOS 27.3.1 (26C91) and Python 3.14.7. New workbooks used English (US) Blank controls. Repeat the native checks on your own build before relying on the results.

## Automated checks

Run `python3 -m unittest discover -v` from the repository root. These are separate runs of the same 311 tests. Skipped tests are excluded from the pass count.

| Source and inputs on the test Mac | Passed | Skipped | Failed |
|---|---:|---:|---:|
| Fresh source, no controls | 146 | 165 | 0 |
| Same extraction after local control registration | 233 | 78 | 0 |
| Same code with the full development fixtures, kept offline | 311 | 0 | 0 |

The first two runs used a temporary home directory and a fresh source extraction. The second added ten table controls, 26 chart controls and one pivot control made in Numbers. The 78 remaining tests need archived native saves, additional comparison files or research helpers. Those inputs stay outside the public repository. Counts can differ when optional tools such as Node are missing.

A separate installation check verified the package manifest, reproduced its ZIP, installed the skill in an isolated home, checked the path and repeated installation without changing it. The CLI compiled the [small workbook](examples/Timber.json) from one synthetic control without registering a full set. A mismatched control was refused. It also staged and edited a copy of a synthetic ledger without creation controls and rejected the result as unsettled until recalculation.

After registration the same CLI built the [ledger](examples/RenderCosts.json), [chart atlas](examples/charts/Atlas.json), [drawing example](examples/canvas/Objects.json), small workbook and two pivot workbooks. Both new pivots correctly required manual refresh. These command-line checks cover file structure and stored data.

## Live checks in Numbers

Two staged workbooks built with `--control` were edited in Numbers, saved, closed and reopened. The original files passed their source audits. In the reopened copies, strict comparisons matched all 20 cells and the three original formula programs against the independently updated plans.

| Test | Change in Numbers | Before | After edit and reopen |
|---|---|---|---|
| [Quick start](README.md#create-your-first-workbook) | B2 from 2.4 to 3.4 | B4 was 4 | B4 was 5 |
| Lookup variation | B2 from 2.4 to 1.4 | B4 was 4 and C4 was Oak | B4 was 3 and C4 was Pine |

To reproduce the variation, add a third column to Timber with the heading `Largest`, blank cells C2 and C3, and `=INDEX(A2:A3,MATCH(MAX(B2:B3),B2:B3,0))` in C4. Use `Oak` as the initial expected result. Update the column widths to `[150,110,120]`. Stage a fresh copy before editing B2.

The [original trial report](REPORT.md) records the earlier 306-test development suite and separate live trials, including 429 formula cases. This version adds five regression tests for one-file setup and saved formula text. Neither automated test counts nor stored values alone prove live recalculation. Follow the [native acceptance procedure](NATIVE.md#ledger-acceptance-test) to check formula changes and pivot refresh separately.

## Repeating the checks

- [Set up local controls](VERIFY.md#local-controls) using only fresh synthetic data.
- Run `python3 build_reference.py --check` to compare the generated guide and matrix with their source data.
- Run `python3 release.py` to verify the source file list and build a reproducible package in memory.
- When reporting a problem, include the Numbers build, language, exact action, expected result and observed result. Use a minimal fictional example. Keep real workbooks, logs and personal paths private.
