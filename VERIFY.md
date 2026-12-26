# Installation and verification

## New source installation

1. Clone [the repository](https://github.com/johnnyforensic/numbers-native) or extract the GitHub source ZIP into a new, private folder. Keep the tree together. Run commands from the project root. The optional `release.py` package includes a separate `SHA256SUMS` manifest. GitHub’s automatic source ZIP does not include that manifest.
2. Use macOS and Python 3.11 or later. Check `python3 --version`. The runtime uses Python's standard library. PDF checks also need the installed Swift command-line tools and PDFKit. Node is optional for an offline guide-search test.
3. Run `python3 -m numbers_lab doctor` and `python3 -m unittest discover -v`. Missing control sets and research fixtures cause explicit skips. Lookups, parsing and eligible edits of existing local files work independently of creation controls.
4. Run `python3 install.py` to create a new managed skill in `~/.codex/skills/numbers-native`. Run `python3 install.py --check`. Use `python3 verify_skill.py` when the local Codex tools are present. No shell profile or global application preferences change. `--update` accepts an unmodified managed copy pointing to this same lab. It refuses a different lab, symlinks, extra files or local changes.
5. For a single example use the [quick start](README.md#create-your-first-workbook). For the full creation suite prepare fresh synthetic controls below. Run tests again, then [perform the native checks](NATIVE.md). Keep the controls off shared drives. The source ZIP excludes all local documents, embedded thumbnails, native templates and research captures.

Installation is optional for command-line use. To retire the skill, run `install.py --check` first and move only the verified skill directory to a private location outside the search path. Keep the lab if you need any past documents or evidence.

## Verify an installed skill

Run these checks from the lab. Use the installed skill's `lab.txt` pointer if the project was installed elsewhere.

```sh
cd "$(cat "$HOME/.codex/skills/numbers-native/lab.txt")"
python3 install.py --check
python3 verify_skill.py
python3 -m numbers_lab doctor
python3 build_reference.py --check
python3 -m unittest discover -v
```

`install.py --check` compares the managed files with the template and the recorded absolute path. `verify_skill.py` additionally runs the local skill-creator validator and asks a fresh Codex app server to list skills with a forced reload from the home directory and project. It requires exactly one enabled user definition in each. It uses stdio, starts no model turn and needs the Codex CLI, its standard skill-creator validator and the validator’s Python dependencies including PyYAML. Existing sessions may have an older list. In a fresh session select `$numbers-native`.

`doctor` reports the OS, local app, build and executable, the matching skill, verified controls and indexed names. In the original lab expect Numbers 16.0 build 7052.0.68, macOS 27.3.1 build 26C91 arm64, Python 3.14.7, 10 table controls, 26 chart controls, one blank pivot control, 355 Apple help names, 355 local signatures, 331 tested function names and 174 guide topics. Local Codex discovery used CLI 0.163.0. Opening and testing real workbooks remains a separate step.

## Local controls

For one plan, count its tables across all sheets. Make just the matching synthetic control described below, with that many default sheets and one table per sheet. For `examples/Timber.json` stop after saving the first file. Use `--control /path/to/tables-01.numbers` on both `lint` and `create`. Each command checks a private temporary copy using the same content and structure rules as registration. It discards the temporary copy on exit. `doctor` reports persistent registrations, so `ready_to_create` stays false until the complete set is registered. Chart and pivot controls are separate.

### Ten local table controls

Creation starts from the free **Blank** template. The set supports one through ten total tables. These files supply the app's own style and identity records. Never use a person's document, a premium template or an arbitrary donor. The validator checks shape and content within a measured profile. It cannot sanitize private material.

1. In a new local folder create an unshared English (US) Blank spreadsheet in Numbers. Retain Sheet 1, Table 1 and the default size, a single header row, a single header column and no footer. Enter only the five ordinary literals below. Leave A3 empty. Use no formulas, links, manual formatting or currency signs.

   | Cell | Entry |
   |---|---|
   | A1 | Vendor |
   | B1 | Cash |
   | A2 | Render A |
   | B2 | 2.4 |
   | B3 | 1.6 |

2. Save in single-file format as `tables-01.numbers`. Close it. Make an independent local copy named `tables-02.numbers`. Open only the new copy. Add one sheet with the plus button. Leave the new Sheet 2 with its original empty Table 1. Save and close. Repeat using the latest copy, adding one sheet each time through `tables-10.numbers`. Avoid duplicating the filled sheet. Keep locale and time zone consistent.
3. Verify the folder in check-only mode. The registration code inspects all ten files and compiles ten scratch workbooks with different table counts and actual formula programs. A failure leaves any previous registered set in place. If validation fails inspect the observed difference and remeasure the app before changing a guard.

```sh
controls="$HOME/Numbers-controls"
python3 -m numbers_lab register-seeds "$controls" --check-only
python3 -m numbers_lab register-seeds "$controls"
python3 -m numbers_lab doctor
```

Use the actual folder name. The registration step pins the exact files in `private/seeds`. Registration never replaces an existing set. Test updated controls in a fresh project directory. The original controls used America/New_York. The writer treats dates as local calendar values. Check time-sensitive use on the target Mac.

### Optional chart controls

Register the table controls first. Generate 26 small input workbooks covering the palette of the tested app.

```sh
python3 -m numbers_lab chart-inputs "$HOME/Numbers-chart-inputs"
```

Make a separate local copy of that folder, such as `$HOME/Numbers-chart-donors`. In each copy select the whole table. Insert exactly the corresponding default chart type. Keep the series orientation, source, sheet name, headings and values. Save and close each file under the same name. Inspect the plotted series for scatter, bubble and interactive chart types. The validator checks each type and link against its source.

```sh
charts="$HOME/Numbers-chart-donors"
python3 -m numbers_lab register-charts "$charts" --check-only
python3 -m numbers_lab register-charts "$charts"
python3 -m numbers_lab doctor
```

Registration validates all 26 controls, builds 26 temporary chart files and pins local donors in `private/charts`. Use `examples/charts/Linked.json` for a short trial and `examples/charts/Atlas.json` for the whole set.

### Optional pivot control

Use the [Records](examples/pivots/Records.json) source exactly as supplied. Prepare the control once in Numbers. Keep this synthetic workbook in a private local folder.

```sh
pivot="$(mktemp -d "$HOME/Numbers-pivot-control.XXXXXXXX")"
python3 -m numbers_lab create examples/pivots/Records.json "$pivot/Records.numbers"
python3 -m numbers_lab stage "$pivot/Records.numbers" "$pivot/Control"
```

Open only `Control/Work.numbers`. Select the entire 6 × 3 Records table using its table handle. Choose the toolbar command **Pivot Table** to create a pivot on a new sheet. Leave all three fields unselected. Keep the 10 × 5 placeholder and both default names `Records Pivot`. Save, close and verify the exact file. Do not use any private workbook or a previously populated pivot as a control.

```sh
python3 -m numbers_lab register-pivot "$pivot/Control/Work.numbers" --check-only
python3 -m numbers_lab register-pivot "$pivot/Control/Work.numbers"
python3 -m numbers_lab doctor
```

The first command validates the synthetic source, model and shadow, then makes two scratch builds. The second also pins the control in `private/pivot`. An existing installation is never replaced. Run the [new pivot acceptance trial](NATIVE.md#create-a-new-pivot-workbook). Check the actual source, selected fields, grouped results and displayed grand totals after a manual Refresh and reopen. `check-refresh` treats first-save removal of explicit bold when the identical property is already inherited as a separate counter. It still requires identical cell data and effective formatting for these sources.

## Repeating the 1.1 checks

Start with [Signals and the linked-series example](V1.1.md). The former needs one synthetic Blank file. The latter needs the table and chart controls. Keep before and after saves separate. `python3 -m unittest tests.test_results tests.test_series -v` exercises the new scope, with explicit skips for missing inputs. `python3 -m unittest discover -v` runs the full suite. Review [the test record](TESTED.md) before comparing counts across machines.

## Four formula trials

Each pair describes independently predicted values before and after changing one input from 2 to 3. The first plan contains intended results. In the original trials the pre-open files deliberately contained *wrong* cached values instead. Those controls stay apart from ordinary examples. All 429 predictions were checked against subsequent native saves. The 99 results that stayed the same include constants and unchanged branches.

| First plan in `examples/` | After edit | Input | Formulas | Changed |
|---|---|---|---:|---:|
| FormulaCheck.json | FormulaEdited.json | Inputs → Data → B2 | 95 | 54 |
| AdvancedCheck.json | AdvancedEdited.json | Source → Data → B2 | 238 | 206 |
| Spans.json | SpansEdited.json | Source → Lines → B2 | 33 | 29 |
| Composed.json | ComposedEdited.json | Source → Data → B2 | 63 | 41 |

For the first example run these commands in the project directory after registering controls.

```sh
umask 077
trial="$(mktemp -d "$HOME/Numbers-formulas.XXXXXXXX")"
python3 -m numbers_lab create examples/FormulaCheck.json "$trial/Input.numbers"
python3 -m numbers_lab stage "$trial/Input.numbers" "$trial/Trial"
work="$trial/Trial/Work.numbers"
```

Open Work in Numbers. Inspect the results, save, close and reopen. If the app reports no unsaved changes yet the pending flag remains on disk, make a verified input change and restore it on this isolated copy, then save again. Confirm the live results and check the saved file.

```sh
python3 -m numbers_lab check "$work" --spec examples/FormulaCheck.json --strict --settled
python3 -m numbers_lab snapshot "$work" "$trial/First"
```

Edit the specified input in Numbers. Verify the changed and unchanged cases, save, close and reopen. Confirm the values and formulas again. Recheck program identity on disk.

```sh
python3 -m numbers_lab check "$work" --spec examples/FormulaEdited.json --strict --settled
python3 -m numbers_lab compare "$trial/First/source.numbers" "$work"
python3 -m numbers_lab audit "$trial/Input.numbers" "$trial/Trial"
```

Repeat with the other pairs. If Numbers normalizes an expression differently, inspect the changed bytes and references before reporting a pass. Never use the second plan to manufacture an observed save.

## Long tables

This generator creates one 4,096-row event table, one sparse 1,025-row table and a summary on another sheet. Expected values depend only on the synthetic inputs. The sample does not contain incorrect cached answers.

```sh
run="$(mktemp -d "$HOME/Numbers-long.XXXXXXXX")"
python3 examples/long_table.py > "$run/Before.json"
python3 examples/long_table.py --initial 5 > "$run/After.json"
python3 -m numbers_lab create "$run/Before.json" "$run/Long.numbers"
python3 -m numbers_lab stage "$run/Long.numbers" "$run/Trial"
```

Open `Trial/Work.numbers` in Numbers. The Review table should show totals 4,130, 8,260 and 20,542, a sparse sum of 52 and a difference of zero. On Ledger change Events B2 from 3 to 5. Check that 4,132, 8,264 and 28,734 appear, the sparse sum stays 52 and the difference stays zero. Save, close, reopen and verify.

```sh
python3 -m numbers_lab check "$run/Trial/Work.numbers" --spec "$run/After.json" --strict --settled
python3 -m numbers_lab audit "$run/Long.numbers" "$run/Trial"
```

For a further trial patch Ledger → Events B4095 from 9 to 19 and Sparse → Marks B513 from blank to 27 on a fresh copy. Generate the corresponding plan with `--initial 5 --last 19 --gap 27`. After reopening in Numbers, expect 4,142, 8,284, 28,754 and 79. Edit B4095 to 23 in Numbers. Expect C4095 to read 46, D4095 to read 51 and the totals to become 4,146, 8,292 and 28,762. Reopen again and check with `--initial 5 --last 23 --gap 27`.

## Opposing chains and table scope

Use `python3 examples/chain.py > "$run/Chains.json"` to generate a plan with Review, Forward and Reverse sheets. All three have a table called Series. Review also has a Checks table. Create and stage the file. In Review change Series B2 from 7 to 11 and after reopening to 13. The Forward end should be 1,030 → 1,034 → 1,036. The Reverse end should be 2,053 → 2,057 → 2,059. Each end depends on 1,024 formulas. The difference between the column sums remains 523,776. Generate independent expectations after each change with `python3 examples/chain.py --start 11` and `--start 13`. Use `check FILE --spec PLAN --strict --settled` to compare all 4,124 positions.

## Original lab only

```sh
python3 -m research.verify
python3 -m research.public_fixtures
python3 -m research.large
python3 -m research.chain
python3 -m research.trace_replay
python3 -m research.template_inventory
python3 -m numbers_lab check "native/Render Costs.numbers" --settled --expect examples/expect/Base.json
python3 -m numbers_lab proof "native/Render Costs.numbers" "native/Render Costs.pdf" \
  --expect examples/expect/Print.json
python3 -m numbers_lab check "native/Chart Atlas.numbers" --settled
```

- `research/controls/manifest.jsonl` is the capture ledger. An ID can represent a deliberate error, an intermediate result, a template or a resave. Control counts differ from successful test counts.
- `research.verify` verifies capture digests, structural counts, both ledger runs, 429 calculation cases and public fixtures. It never launches Numbers. `research.large` checks six long-workbook states against independently generated predictions and compares all formula programs. Durable reports are in `evidence/`. `private/PROGRESS.md` records app observations and corrected assumptions.
- `research.trace_replay` checks for paths from the edited input to each changed ordinary formula in ten pairs of saved controls. It compares actual stored changes, counts unchanged candidates separately and verifies the program hashes.
- `research.template_inventory` reads ordinary Traditional templates listed in the installed chooser without the `_PM` marker, retaining only identifiers, digests and counts. It is specific to the measured build. A successful structural pass gives no evidence of native template creation or template editing.
- `research/references/` holds separately obtained comparison material. `scratch/` is for disposable derivatives. Neither belongs in a portable package.
- `python3 build_reference.py --check` checks the generated guide and feature map against the sources. Native examples live in `numbers_lab/trials.json`. Updating support requires independent predictions, an observed app save, a changed input and a reopen on the new build.

## Local source package checks

```sh
python3 release.py
python3 build_reference.py --check
```

The first command validates the explicit file list and packages in memory. The second verifies the generated documentation. To produce a private ZIP use `python3 release.py DESTINATION.zip` with a new local path. Compare with `python3 release.py --check DESTINATION.zip`. The lab-only rehearsal `python3 -m research.release_check DESTINATION.zip` checks the exact release bytes, unpacks into temporary storage, verifies the manifest, tests a fresh skill install under an isolated home directory and verifies creation and edits through the extracted CLI. It runs the test suite before and after registering copies of local controls. It leaves the original installation alone. Count skips separately. Keep native evidence, distributable source and any future user workbooks apart.
