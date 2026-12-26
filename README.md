# Numbers Native

**Create, inspect and edit real Apple Numbers spreadsheets on a Mac, from a terminal or with an AI agent.**

Numbers Native 1.1 writes editable `.numbers` files directly. You can put multiple tables on a sheet, link formulas across sheets, format inputs and trace which totals depend on a cell. Numbers handles live calculation, rendering and pivot refresh. The workflow stays local and requires no intermediate Excel file or external agent connection.

![Production costs in Numbers. The summary separates $7.50 in cash, 18 plan credits and one unknown charge. The chart compares $4.00 for Render A with $3.50 for Render B.](docs/images/production-costs.png)

*The Summary sheet from the [production costs example](examples/RenderCosts.json), rendered from a Numbers PDF export. The plan builds the ledger and summary. The [native walkthrough](NATIVE.md#ledger-acceptance-test) adds the chart, pivot and note, then verifies the totals after two edits.*

## New in 1.1

- **Highlight formula results.** Give a calculated total or status its own Numbers rules. Change the input and watch the style follow the result.
- **Show a missing total as empty.** Predict an empty string explicitly. Keep an untouched cell blank and a known zero numeric.
- **Chart up to 366 observations.** Use the whole table, including the final point. The writer rejects an oversized or incomplete series.
- **Check a PDF against the saved copy.** Stage the workbook, save it in Numbers and export from that copy.

Try the [one-table example and chart walkthrough](V1.1.md). The [test report](TESTED.md) separates file checks from live app trials.

## What can I do with it?

- **Build a workbook** from a JSON plan with typed cells, dates, currencies, percentages, explicit blanks, formulas, formatting, conditional highlights and supported cell controls.
- **Inspect an existing spreadsheet** by sheet, table and range. Trace formula dependencies and see which charts and pivots use an input.
- **Edit a copy** with checks on the source file and previous values. Supported edits preserve unrelated archive records. Unsupported changes belong in Numbers.
- **Look up formulas** with a searchable index of 355 function names and links to Apple help. The writer supports tested argument patterns for 331 names. Check the exact syntax before using a function.
- **Check the result** against independently predicted values, inspect a Numbers PDF export, or compare saves around a pivot refresh.

Read the [tested scope and limitations](REPORT.md#support-by-action) for the distinction between direct writing, inspection, preservation and tasks performed in the app.

## Try it on a Mac

Use Python 3.11 or newer and a local installation of Apple Numbers. The CLI uses Python’s standard library. The reference configuration was Numbers 16.0 (7052.0.68), macOS 27.3.1 on Apple silicon and Python 3.14.7, with English (US) controls. Other builds may store data differently. PDF proofing also needs the Swift command-line tools.

Automated Installation:  Ask your AI platform of choice to install this skill for you.

Manual Installation:

Clone into a new folder. Run commands from the repository root.

```sh
git clone https://github.com/johnnyforensic/numbers-native.git
cd numbers-native
python3 -m numbers_lab doctor
python3 -m numbers_lab functions SUMIFS --examples
python3 -m numbers_lab capabilities pivot --tasks
```

**You can inspect existing files immediately.** For a private test, point `source` at a saved local spreadsheet. The commands below make a separate working copy. Output may include spreadsheet data.

```sh
umask 077
source="$HOME/Documents/Example.numbers"
work="$(mktemp -d "$HOME/Numbers-work.XXXXXXXX")"
python3 -m numbers_lab stage "$source" "$work/Test"
python3 -m numbers_lab summary "$work/Test/Work.numbers"
```

### Create your first workbook

Creation needs a small file made in your own copy of Numbers. It supplies the native table styles. For this example you need **one** file.

1. Start a new, unshared English (US) **Blank** spreadsheet. Keep the default Sheet 1 and Table 1, with one header row, one header column and no footer.
2. Enter the five values below as ordinary text and numbers. Leave A3 and the rest of the table empty.
3. Save the spreadsheet as a single file named `tables-01.numbers` in a new `Numbers-controls` folder in your home directory. Close it. Use only fresh synthetic controls. Validation cannot remove private information from a personal workbook.

| Row | A | B |
|---|---|---|
| 1 | Vendor | Cash |
| 2 | Render A | 2.4 |
| 3 | | 1.6 |

```sh
umask 077
control="$HOME/Numbers-controls/tables-01.numbers"
work="$(mktemp -d "$HOME/Numbers-work.XXXXXXXX")"
python3 -m numbers_lab lint examples/Timber.json --control "$control" --programs
python3 -m numbers_lab create examples/Timber.json "$work/Timber.numbers" --control "$control"
python3 -m numbers_lab check "$work/Timber.numbers" --spec examples/Timber.json --strict
python3 -m numbers_lab stage "$work/Timber.numbers" "$work/Test"
printf '%s\n' "$work/Test/Work.numbers"
```

Open the printed path in Numbers. In **Proof → Inputs**, change B2 from 2.4 to 3.4. The formula in B4 should recalculate from 4 to 5. Save, close and reopen the test copy. Confirm the formula is still editable and the total is still 5.

```sh
python3 -m numbers_lab trace "$work/Test/Work.numbers" --sheet Proof --table Inputs --cell B2
python3 -m numbers_lab audit "$work/Timber.numbers" "$work/Test"
python3 -m numbers_lab check "$work/Test/Work.numbers" --settled
python3 -m numbers_lab read "$work/Test/Work.numbers" --sheet Proof --table Inputs --range A1:B4
```

`--control` validates one matching file for that command only. For regular use, [register a local set](VERIFY.md#ten-local-table-controls) for up to ten tables per workbook. New linked charts and pivots require [chart controls](VERIFY.md#optional-chart-controls) and a [pivot control](VERIFY.md#optional-pivot-control), respectively. Native templates, control workbooks and app resources stay on your Mac.

## Use with an AI agent

For Codex, review the [skill instructions](skill/numbers-native/SKILL.md) and run the optional installer from this checkout.

```sh
python3 install.py
python3 install.py --check
```

For a managed installation already pointing to this same checkout, inspect the changes and use `python3 install.py --update`, then `python3 install.py --check`. The installer adds `numbers-native` to `~/.codex/skills` and points it to this checkout. Keep the folder in place. Start a fresh session and try a request like this one.

> Use $numbers-native to create a project budget in Numbers. Separate actual spending from unpriced items. Put the source and summary on different sheets, use editable formulas and test a changed amount on a copy.

For another Mac-connected agent, have it review the skill instructions and use the CLI from the checkout. Keep control files, workbooks, extracted data and logs private. An agent may have its own data-handling settings.

## How to verify a spreadsheet

A plan includes a prediction for each formula. The writer stores that prediction and marks the file for recalculation. **A matching saved value alone cannot prove the formula works.** Change a known input on a separate copy in Numbers, observe the result, save, close and reopen. For a pivot, use **Organize → Pivot Options → Refresh** and check each group and the grand total independently.

- [Installation, local controls and repeatable checks](VERIFY.md)
- [Authoring guide](AUTHORING.md) and [native workflows](NATIVE.md)
- [Feature matrix](FEATURES.md) and [searchable guide](Guide.html) — open the HTML file locally
- [Public test results](TESTED.md), [native trial report](REPORT.md) and [file format notes](FORMAT.md)

## Project and license

By John Irvine and Penny. Companion projects include [Pages Native](https://github.com/johnnyforensic/pages-native) and [Keynote Native](https://github.com/johnnyforensic/keynote-native).

Original source is available under the [Mozilla Public License 2.0](LICENSE). See [rights and notices](NOTICE.md) and [credits](CREDITS.md) for attribution and third-party terms. Numbers Native is independent of Apple.
