# Native verification in Apple Numbers

The CLI works on files. It never controls Numbers, signs in, requests an agent connection, clicks Refresh, or sends data to a service. Use the app on an authorized, isolated copy to observe calculation, fix presentation and export. A saved cache can be plausible and still wrong.

## Before using the app

1. Record the Numbers version and build, operating system and locale. Run `python3 -m numbers_lab doctor`. If the build or local templates changed, rerun the small native trials first.
2. Work in a private local folder outside shared storage. Identify the requested source by full path. If the user has unsaved work open, leave that window alone. A copy represents the last saved file only.
3. Stage a file with `stage SOURCE NEW_FOLDER`. Record its SHA-256. Keep `source.numbers` closed. Open only `Work.numbers` in that exact folder for a validation run. For the final document use a separate copy with the intended inputs. Numbers may autosave while testing.
4. Check the window URL, sheet, table and cell or object before each change. If controls are inaccessible, inspect the screen at readable size or pause. Enter a value into a verified editor, check the displayed text, then commit. Avoid clipboard paste. Cancel unintended edits in the test copy. Keep other windows, settings, privacy prompts and unsaved user work untouched.
5. Look for recovery, missing font, formula, reference and collaboration warnings. If the app repairs anything, retain both versions and treat the trial as failed. A thumbnail or successful open proves little. Inspect native controls and make a reversible edit on a disposable copy.

## Save and verify a working copy

`stage` creates a byte-checked baseline and a separate editable file. Open only the reported `Work.numbers`. Verify the formulas with a real input change on a test copy, refresh pivots when present, then save, close and reopen. Preserve the intended data on the copy used for the final export. Export the PDF from that saved copy. The [Signals exercise](V1.1.md#save-and-check-a-pdf) includes complete commands.

`proof` rejects pending calculations, empty pivots and workbooks without native save previews on the tested build. A direct write intentionally removes stale previews. Run `check` and look for `proof_requires_native_save`. A value of `true` means another native save is required even if a table has no formulas. The check recognizes a preview header and calculation flags. Only a witnessed edit can establish that recalculation works. The proof command also rejects files that change as it inspects them. Opening a workbook without saving can leave the original archive unchanged. If Save is unavailable, make a controlled change in the test copy, save, restore its original value, save again and recheck the restored results. Do not inject a thumbnail or clear recalculation flags. An available preview only indicates that a file can proceed to the PDF checks. It cannot establish who saved it or whether a formula, chart or pivot is current.

The PDF inspector accepts unrotated pages with matching crop and media boxes up to 10,000 points per side. A yearly table exported on one tall page can exceed 8,000 points. Start with `--scale 1` for long sheets. Rendering is limited to 32 million pixels per page. Omit `--render` for a text and geometry check, then inspect the PDF visually in a local viewer.

## Ledger acceptance test

The [example plan](examples/RenderCosts.json) and predictions are included. The original development workbook is private. Prepare the [local controls](VERIFY.md#ten-local-table-controls) before creating a new copy. To build the ledger from source, first run `create examples/RenderCosts.json NEW.numbers` and `check NEW.numbers --spec examples/RenderCosts.json --strict`. In a new staged copy, inspect each sheet, then complete these steps.

- On Logs select the full Runs table, including its one header row. Use the Pivot Table toolbar command to put a pivot on a new sheet. Keep the default sheet and table names `Runs Pivot`. Include Vendor as the row field and Cash as the summed value. Verify the source by table and the operation by field. The app can show zero for the empty Dialogue service group. Leave Logs B6 blank and add an editable note explaining the unknown charge.
- On Summary select the full Vendor cash table, insert the standard 2D bar chart and check the category names and the Cash series. Use the chart inspector to set the value axis minimum to 0. An automatic minimum of 3.40 exaggerated the difference during the first trial. Keep the chart beneath the summary, away from the reconciliation table. The reviewed layout used a 532 × 178 pt chart and 173 / 125 pt pivot columns.
- Keep the sheet order Logs, Runs Pivot, Summary. Verify that the chart refers to the ordinary summary and the pivot refers to Runs. Verify the note, units, blank and zero. Save, close and reopen the completed baseline on Summary. Preserve it unchanged before testing live edits.

From the project directory, use a fresh folder. Replace `base` with the saved local baseline if you built it yourself.

```sh
umask 077
base="$PWD/native/Render Costs.numbers"
run="$(mktemp -d "$HOME/Numbers-check.XXXXXXXX")"
python3 -m numbers_lab check "$base" --settled --expect examples/expect/Base.json
python3 -m numbers_lab stage "$base" "$run/Trial"
file="$run/Trial/Work.numbers"
```

Read `Logs::Runs::B2` as sheet, table, cell. Inspect `Summary::Production costs`, `Summary::Vendor cash`, the linked bar chart and `Summary::Reconciliation`. The following amounts are independent predictions. The first change adds $2 to the original $2.40. The second adds another $1.

| Observed stage | B2 | Confirmed cash | A, formula and bar | A, pivot | B, both | Pivot total |
|---|---:|---:|---:|---:|---:|---:|
| Saved baseline | $2.40 | $7.50 | $4.00 | $4.00 | $3.50 | $7.50 |
| Edit and save before refresh | $4.40 | $9.50 | $6.00 | $4.00 | $3.50 | $7.50 |
| Refresh, save and reopen | $4.40 | $9.50 | $6.00 | $6.00 | $3.50 | $9.50 |
| Second edit after reopen | $5.40 | $10.50 | $7.00 | $6.00 | $3.50 | $9.50 |
| Second refresh, save and reopen | $5.40 | $10.50 | $7.00 | $7.00 | $3.50 | $10.50 |

At every stage verify 18 credits, one unknown and a $0 reconciliation difference. Check B5 is a numeric zero, B6 is blank and D6 is Unknown. Confirm the sheet title and exact cell before changing B2. Open the formula editor on at least one dependent cell and inspect its referenced ranges without changing the program.

**Pivot refresh is a separate operation.** After each edit observe the old pivot first. Select the pivot table, open **Organize → Pivot Options** and choose **Refresh**. Check both individual vendor totals and the displayed Grand Total. Save, close and reopen. Apple documents this distinction in [Refresh a pivot table](https://support.apple.com/guide/numbers/refresh-a-pivot-table-tanaac8c7972/mac).

Run each block at the corresponding saved stage, with no update in progress. Never copy a file mid-save.

```sh
# After the first edit, before Refresh
python3 -m numbers_lab check "$file" --settled --expect examples/expect/PendingPivot.json
python3 -m numbers_lab snapshot "$file" "$run/OldPivot"

# After the first refresh and reopen
python3 -m numbers_lab check "$file" --settled --expect examples/expect/Refreshed.json
python3 -m numbers_lab snapshot "$file" "$run/First"
python3 -m numbers_lab check-refresh "$run/OldPivot/source.numbers" "$file" \
  examples/expect/Refreshed.json --before-expect examples/expect/PendingPivot.json
python3 -m numbers_lab replay "$base" "$file" examples/expect/Base.json examples/expect/Refreshed.json

# After the second refresh and reopen
python3 -m numbers_lab check "$file" --settled --expect examples/expect/Reopened.json
python3 -m numbers_lab replay "$run/First/source.numbers" "$file" \
  examples/expect/Refreshed.json examples/expect/Reopened.json
python3 -m numbers_lab audit "$base" "$run/Trial"
```

The saved pivot can omit the displayed total row. Assertions match a pivot by source, row heading, measure and group label. Check the on-screen total separately. A settled document can contain the wrong pivot totals. `PendingPivot.json` intentionally proves that case.

## Create a new pivot workbook

For a dedicated source and pivot pair use the registered control and a source-only plan. This procedure is separate from the three-sheet ledger. Start in the project root.

```sh
umask 077
run="$(mktemp -d "$HOME/Numbers-pivot.XXXXXXXX")"
python3 -m numbers_lab create-pivot examples/pivots/Runs.json "$run/Runs.numbers" --row Vendor --sum Cash
python3 -m numbers_lab check "$run/Runs.numbers"
python3 -m numbers_lab stage "$run/Runs.numbers" "$run/Trial"
```

On the initial file, `unpopulated_pivots` is 1 and `check --settled` must refuse to pass. Open only `Trial/Work.numbers`. In Logs verify Runs B2 is $2.40, B5 is $0.00, C5 is 18, B6 is blank and D6 is Unknown. Select the empty Runs Pivot on its own sheet. Verify that the source is Runs, the rows are Vendor and the values are Cash (Sum). Use **Organize → Pivot Options → Refresh**. Compare Render A $4.00, Render B $3.50 and Grand Total $7.50. The displayed Dialogue aggregate is zero, while the source amount remains unknown. Save, close and reopen. Then run the checks.

```sh
python3 -m numbers_lab check "$run/Trial/Work.numbers" --settled --expect examples/pivots/VendorTotals.json
python3 -m numbers_lab check-refresh "$run/Runs.numbers" "$run/Trial/Work.numbers" examples/pivots/VendorTotals.json
python3 -m numbers_lab audit "$run/Runs.numbers" "$run/Trial"
```

For an edit trial use a fresh derivative of the populated workbook. Set B2 to 4.40 and retain a pending copy before Refresh. Verify the old $4.00, then refresh, save, close and reopen. Compare the $6.00, $3.50 and $9.50 results by label. Use `check-refresh PENDING.numbers NEW.numbers examples/pivots/VendorUpdated.json --before-expect examples/pivots/VendorPending.json`.

Repeat on [Shifts](examples/pivots/Shifts.json) with `--row Team --sum Cost` and [ShiftTotals](examples/pivots/ShiftTotals.json). East, North, South and West should show $40.75, $38.50, $34.75 and $5.00. The displayed total should be $119.00.

## Start with a blank pivot

For a clean field-configuration trial use [Records.json](examples/pivots/Records.json). Create it with the CLI. In Numbers select all of Source → Records and create a new pivot on its own sheet. Leave every field unassigned. Save, close, then stage the resulting file. Confirm a single blank `Records Pivot` exists. See [Authoring](AUTHORING.md#pivot-fields-and-comments) for the patch format.

Apply `configure-pivot` with Group as row and Units as sum. Check the output's `unpopulated_pivots` count is 1. The first `check --settled` must fail. In Numbers verify the field selections. Choose **Refresh**. Expect Amber 6, Blue 5, Gold 4 and Grand Total 15. Save, close and reopen. Use `check --settled --expect examples/pivots/Units.json`. If the configured pre-refresh workbook was retained separately, also run `check-refresh CONFIGURED.numbers SAVED.numbers examples/pivots/Units.json`. Both measures were tested. For a separate trial with the alternative measure Value, use another untouched blank pivot. Assign Group and Sum of Value. Refresh in Numbers, then save and reopen. Expect Amber 48, Blue 47, Gold 49 and Grand Total 144. Check the retained copies with `check-refresh CONFIGURED.numbers FIRST.numbers examples/pivots/Value.json`.

On a copy of the populated Value workbook change Source → Records C2 from 27 to 37. Verify that Blue is still 47 and the total is still 144, save a separate pending copy, then refresh manually. Expect Blue 57, Grand Total 154, Amber 48 and Gold 49. Save, close, reopen and verify the displayed grand total and fields. Compare these saves with `check-refresh PENDING.numbers UPDATED.numbers examples/pivots/UpdatedValue.json --before-expect examples/pivots/PendingValue.json`.

This command writes fields in an existing native shell. For new workbooks in the supported profile, `create-pivot` reuses one registered blank control. Numbers must create the initial control, perform the refresh and handle more complex pivots. Do not rely on the last refresh date alone.

## Formula and structure trials

- Start with [Timber](examples/Timber.json). Verify B4 = 4. Edit B2 from 2.4 to 3.4. Verify B4 = 5, save, close, reopen and inspect the formula. Try a second different amount to catch a lost dependency.
- For larger probes use the paired plans listed in [Verification](VERIFY.md). Test a change from 2 to 3 in the specified input. Compare the corresponding planned typed values and inspect any native errors. An equality before any input change may only confirm a copied cache.
- [Errors](examples/Errors.json) starts with B2 = 2 and C2 = 6. Change B2 to zero in Numbers. Look for a direct and a propagated error beside the handled results. Inspect `read FILE --errors-only`. Correct B2 to 4 in the app. Check the recovered values 3 and 9. Save, close, reopen and verify the formulas still exist.
- [Moves](examples/Moves.json) contains local, mixed, fixed, range and cross-sheet references. On separate derivatives insert above Ash, delete the inserted row, delete Ash, sort by Units and transpose the original table. Compare the formula text, referenced label, result, parent table and range endpoints. Both absolute and relative references followed an insert. Sorting left the referenced coordinates in place. See [Apple's row and column commands](https://support.apple.com/guide/numbers/move-rows-and-columns-tan0403655e1/mac).
- For controls, select every widget and change it natively. For filters and categories, compare the visible row set with the unfiltered source and the resulting formulas. For charts, check the data editor, category order, affected series, units, axis minima and any interactive control both before and after reopening. A linked drawing can contain a stale embedded grid until Numbers opens and saves it.
- For any new app build, language or region, test decimal and argument separators, currency, date interpretation, time zone, translated function names and displayed formats. Do not change global settings. The tested new-file profile is English (US).

## PDF and secondary exports

Use Numbers **File → Export To → PDF** on the intended saved workbook. Pick the sheet-fit layout for this specimen. Keep the page order and include the explanatory note. The print-settings layout is a separate check. Inspect print preview for split tables, repeated headers, missing drawings and footers. Export into a new private path. Do not send a print job.

```sh
python3 -m numbers_lab proof "$base" "$PWD/native/Render Costs.pdf" \
  --expect examples/expect/Print.json --render "$run/Pages" --scale 2
```

View each PNG. Inspect labels, axes, currency signs, margins, numbers and exact line breaks. Text extraction cannot detect every overlap or a misleading chart scale. The checker uses Swift and PDFKit locally. PDF checks are independent of a native edit and reopen.

For requested text or Excel copies choose the native export command. This specimen used one table per CSV file and one table per Excel worksheet. Choose new destinations. Replace the file names below with the actual output paths.

```sh
python3 -m numbers_lab check-export "$run/Export" --kind csv --expect examples/expect/CSV.json
python3 -m numbers_lab check-export "$run/Export.xlsx" --kind xlsx --expect examples/expect/Excel.json
```

Inspect warnings and test in the receiving app if fidelity there matters. Some Numbers features have no equivalent. Treat CSV and TSV values as untrusted text, including leading formula characters. A text export has no live formulas, pivot rules or chart links.
