# Numbers feature map

Use the [searchable local guide](Guide.html) or `python3 -m numbers_lab capabilities "pivot" --tasks` for individual links. Each short label below is local. The source is the [Apple Numbers guide for Mac](https://support.apple.com/guide/numbers/welcome/mac).

Read across each row. Inspect describes extraction, Create describes a new workbook, Edit describes a change to a copy, and Retain describes preservation through a supported transaction. App records what was observed in Numbers. A row covers only the named action in its scope. Native observation on one control does not cover every related command. IDs refer to private synthetic control files in the lab.

- **D**  Direct in the stated scope
- **V**  Verified on the named native control
- **P**  Partial inspection or constrained behavior
- **E**  Experimental, test a copy
- **U**  Unverified in this route
- **X**  Outside scope
- **G**  Guide or manual procedure only

| Topic group | Inspect | Create | Edit | Retain | App | Scope and control IDs |
|---|:---:|:---:|:---:|:---:|:---:|---|
| Version and help | G | X | X | X | G | Numbers for Mac user guide. Recheck the build before using stored controls. |
| Subscriptions, intelligence, Magic Fill and external agents | X | X | X | X | X | No subscription action, MCP connection, assistant access or cloud processing. |
| Canvas inventory | P | D | P | V | V | Identify drawing classes, table and chart handles. Unknown object types retain raw records. · 012, 124, 125, 127, 128, 135, 136 |
| Create, open, save and close | D | D | D | V | V | Free Blank controls supply the local template. Use a disposable copy for native verification. · 001, 007, 010, 012, 015, 018 |
| Templates and personalization | P | P | X | U | P | Read-only checks on 40 installed templates without the premium marker. Creation uses local Blank controls. No template publication or .nmbtemplate writing. · 001, 002, 003 |
| Sheets and table ownership | D | D | P | V | V | Compose multiple sheets with independent table origins and repeated table names across different sheets. Fixed topology during a patch. · 003, 008, 012, 015 |
| Undo and redo | X | X | X | X | P | Native undo is useful during isolated entry. Transactional outputs keep a separate original. · 001 |
| Original file management, transfer, locking and passwords | X | X | X | X | X | Do not delete, move, send, unlock or change versions of originals. Encrypted files are outside scope. |
| Printing and PDF | P | P | U | U | V | Read and set orientation, print scale and repeating table headers. Check PDF text, render pages and visually review. Both print layouts tested. · 023, 029, 048 |
| Sheet background and tab color | D | D | U | P | V | Flat RGB fills. Background images and gradients need the app. · 023, 029 |
| View, selection and keyboard | G | X | X | G | V | Use the document URL, sheet, table, cell and current selection to guard native actions. · 012, 014, 018 |
| Preferences and author identity | X | X | X | X | X | No application preferences, privacy controls or author name changes. |
| VoiceOver | G | X | X | X | G | AX observations are evidence of displayed values. A VoiceOver workflow was not tested. |
| Tables, titles, geometry and locks | D | P | P | P | V | Author up to ten named tables with optional titles, including plain grids up to 4,096 rows and 128 columns. Read locks and refuse direct locked-table edits. · 008, 009, 012, 031, 142, 147, 148, 149, 150, 151, 152, 153 |
| Insert and delete rows or columns | D | P | U | U | V | Size a new grid in the plan. Native row and column insertion, deletion and reference errors were exercised. Use the app to change the dimensions of an existing grid. · 034, 035, 046, 126, 129 |
| Row and column movement | D | D | D | P | V | Use move on one labelled body axis in a plain new workbook before first native save. It follows references and rejects split ranges. Native transpose and edits of relocated cells passed. A sort can change referents. Native handle dragging was inconclusive. · 036, 120, 130, 131, 132, 133, 134 |
| Row and column sizes | D | D | U | P | V | Explicit dimensions in points. Read or set manual body-row and column hiding separately from filtered rows. · 023, 029, 032, 116, 117, 118, 119 |
| Merges | D | D | X | U | V | Merge fresh ordinary body rectangles with text or blank at the upper left. Reject covered content and dependencies. Native unmerge tested. · 042, 043, 044, 045 |
| Cell text appearance, wrap and alignment | P | D | D | P | V | Sparse RGB, emphasis, points, alignment, wrap, insets and vertical placement. Parent style inheritance can affect the visible result. · 009, 012, 021, 023, 029 |
| Gridlines and table styles | P | P | U | U | G | Use cell style overrides. Borders and named preset management require Numbers. · 009 |
| Typed cell content | D | D | D | V | V | Text, exact decimals, Boolean, local dates and times, durations, blanks, zero and calculated empty text. Body literals on eligible grids can be patched. · 022, 023, 029, 040 |
| Objects embedded in cells | P | U | U | U | G | Report rich story identifiers when available. No direct attachment changes. |
| Online stock data | G | X | X | X | G | No fetching prices or writing external-data functions. |
| Autofill | P | U | U | U | V | The native app filled one cost formula after insertion. Check the new formulas individually. · 034 |
| Snapshot of a table | X | U | U | U | G | The snapshot command safeguards an entire file. It is separate from a Numbers table snapshot. |
| Number, date, time, currency, duration and fraction formats | D | D | D | P | V | Use explicit formats and confirm the displayed result in the document locale. · 021, 023, 029 |
| Custom cell formats | D | D | X | U | V | Document-local number, text and date suffix patterns only. Verify after saving. · 041, 042, 043, 044 |
| Checkboxes, sliders, steppers, star ratings and pop-up menus | D | D | X | U | V | Five direct control types. Native changes triggered five dependent formulas. Plain text options only for pop-up menus. · 038, 039, 040 |
| Language, locale, bidirectional and vertical writing | P | P | U | U | G | Inspect the workbook locale and store Unicode. No locale switch or dedicated RTL, vertical or phonetic layout. · 023, 029 |
| Conditional highlighting | P | D | X | U | V | Ordered numeric comparisons and ASCII text equality on body literals and formula results. Signals verified changes in both directions after saving and reopening. Change rules in Numbers. · 043, 044 |
| Filters | D | D | X | U | V | Create one Quick Filter on simple integer or text literals. Inspect live and compatibility rule counts and row UUIDs separately. Use Numbers to edit a filtered table. · 112, 113, 114, 115, 117, 118, 119 |
| Sorting | P | X | U | U | V | Inspect stored sort criteria when present. One-off descending sort tested. No sort may remain in the file. · 036 |
| Categories and group calculations | P | X | U | U | P | Detect active category rules. Native grouping tested. Verify groups and summaries in the app. · 037 |
| Pivot table source and fields | P | P | P | V | V | Create one source and a configured empty pivot with a pinned local control, or assign fields to an existing blank pivot. One label and a sum. Refresh in Numbers. Source, fields and refresh verified separately. · 012, 014, 137, 138, 139, 140, 141, 143, 144, 145, 146, 154, 155, 156, 157, 158, 159, 160, 161, 162, 163, 164, 165, 166, 167 |
| Pivot sorting, grouping and source details | P | X | U | U | G | Physical caches need a displayed-row check. Do not infer the grand total or the visible order from storage. · 012 |
| Pivot refresh | P | X | P | V | V | A source edit retains the pivot. Explicitly refresh and verify separately from formula recalculation. · 012, 013, 014, 015, 019, 020, 143, 144, 145, 146, 158, 160, 162, 163, 164, 165, 166, 167 |
| Quick statistics for a selection | G | X | X | X | G | Use Numbers for the selection summary. For a permanent result, insert a supported aggregate formula and test its source range. |
| Formulas, operators, references, ranges, anchors, errors and names | P | D | D | V | V | Compile scalar results with bounded or dynamic header aliases. Use trace to find possible dependents and related charts or pivots. Verify a changed input and reopen. · 004, 005, 016, 017, 018, 021, 030, 033, 034, 035, 046, 052, 058, 061, 062, 063, 148, 149, 150, 151, 152, 153, 168, 169, 170, 171 |
| Function reference and syntax | D | G | X | G | V | Use functions to check the official topic, local signature, compiled examples and supported argument counts. Constrain arrays to scalar consumers. · 016, 017, 018, 052, 055, 056, 057, 058, 064, 065, 066 |
| Data-linked charts | P | D | P | V | V | Use 2–366 complete numeric rows. The 2D line chart passed live endpoint edits at 21, 70 and 366 rows. Other long series have file checks only. Dense labels may be omitted visually. · 012, 013, 014, 019, 020, 072, 073, 074, 096, 097, 098, 099, 100, 111 |
| Scatter, bubble, interactive and other chart families | P | D | U | P | V | All 14 standard 2D, eight 3D and four interactive palette types tested with default local styles. Source data changed in all 26 after reopen. All four native selectors advanced and returned. · 067, 068, 069, 070, 071, 075, 076, 077, 078, 079, 080, 081, 082, 083, 084, 085, 086, 087, 088, 089, 090, 091, 092, 093, 094, 095, 096, 097, 098 |
| Chart removal and type conversion | P | X | U | U | G | No chart deletion or in-place type switch. Use a new chart or work in Numbers. |
| Chart position, size and appearance | P | P | U | U | P | Read or specify position and size at creation. Native resizing and fixed zero axis tested. Review data labels and styles in Numbers. · 012, 047, 048, 096, 097, 098 |
| Shapes and text boxes | P | D | P | V | V | Author single-paragraph text, rectangles, rounded rectangles and ellipses. Relabel a verified plain, unlocked, unshared text story. Checked live edit and reopen. Geometry changes need the app. · 048, 121, 122, 124, 125, 127, 128, 135, 136 |
| Rich text, equations and writing tools | P | U | U | U | G | Inspect plain story text where available. No rich typography, equation or spelling changes. |
| Links | P | D | U | V | V | Inspect known URL records. Create a simple HTTPS destination on a new drawing. Native link indicator and stored URL checked without opening the destination. Use the app to edit links. · 058, 124, 125, 127, 128, 135, 136 |
| PNG images | P | D | U | V | V | Embed simple verifiable RGB or RGBA PNGs with alternative text and original proportions. Bind each asset and checksum explicitly. Reopen verified image digest and description. · 123, 124, 125, 127, 128, 135, 136 |
| Image editing, galleries, video, audio and 3D objects | P | U | U | U | G | Inventory media and identify some drawing classes. No fetch, recording or transcoding. |
| Custom paths, diagrams and shape library | P | U | U | U | G | No Boolean shape operations, connector routing or shape library writes. |
| Guides, nested shapes, captions and effects | P | U | U | U | G | Check hierarchy, effects and layout visually. |
| Canvas placement, fill, size and locking | P | P | U | V | V | Use non-overlapping rectangles, flat RGB fills and optional locks at creation. No groups, rotation, flipping or arbitrary stacking. Native size, position, styles and lock checked. · 124, 125, 127, 128, 135, 136 |
| Comments | P | U | U | U | G | Read scoped cell comment threads with optional text and no author traversal. Four threads and four replies checked on a public fixture. Native writing, printing and edit preservation are unverified. |
| Sharing and collaboration | X | X | X | X | X | No invitation, cloud, Box, access, history or shared-state changes. |
| External import | G | X | X | X | G | Use a separate, explicit import task if required. The writer builds native files directly. |
| Excel, CSV and other exports | P | X | X | X | V | Native PDF, Excel and CSV exports tested. Check the destination format independently. Series label fitting changed in Excel. · 012, 048 |
| Compaction and package layout | D | P | P | D | V | Verify member and record equality. Compact package with nested Index.zip opened and recalculated. Numbers resaved this small control as a single file. · 101, 102 |

## Individual topics

| ID | Apple help | Local group |
|---|---|---|
| 1 | [Mac guide](https://support.apple.com/guide/numbers/welcome/mac) | Version and help |
| 2 | [Release highlights](https://support.apple.com/guide/numbers/whats-new-tan700f60676/mac) | Version and help |
| 3 | [First workbook](https://support.apple.com/guide/numbers/get-started-with-numbers-tan398cb0564/mac) | Version and help |
| 4 | [Creator Studio overview](https://support.apple.com/guide/numbers/what-is-apple-creator-studio-tand8ef7ccee/mac) | Subscriptions, intelligence, Magic Fill and external agents |
| 5 | [Subscription management](https://support.apple.com/guide/numbers/subscribe-to-apple-creator-studio-tan98fadd2e0/mac) | Subscriptions, intelligence, Magic Fill and external agents |
| 6 | [Subscriber capabilities](https://support.apple.com/guide/numbers/apple-creator-studio-features-in-numbers-tancb8be9fee/mac) | Subscriptions, intelligence, Magic Fill and external agents |
| 7 | [Intelligence tools](https://support.apple.com/guide/numbers/use-intelligence-features-tan6310bd3b0/mac) | Subscriptions, intelligence, Magic Fill and external agents |
| 8 | [Canvas objects](https://support.apple.com/guide/numbers/intro-to-images-charts-and-other-objects-tan089795ddb/mac) | Canvas inventory |
| 9 | [Workbook creation](https://support.apple.com/guide/numbers/create-a-spreadsheet-tanc33201f3f/mac) | Create, open, save and close |
| 10 | [Open and close](https://support.apple.com/guide/numbers/open-or-close-spreadsheets-tan753033f43/mac) | Create, open, save and close |
| 11 | [Template personalization](https://support.apple.com/guide/numbers/personalize-templates-tanfe4e60845/mac) | Templates and personalization |
| 12 | [Sheet management](https://support.apple.com/guide/numbers/use-sheets-tan51dd0e058/mac) | Sheets and table ownership |
| 13 | [Undo history](https://support.apple.com/guide/numbers/undo-or-redo-changes-tan267caaf5a/mac) | Undo and redo |
| 14 | [Saving work](https://support.apple.com/guide/numbers/save-your-spreadsheet-tan6507faf73/mac) | Create, open, save and close |
| 15 | [File search](https://support.apple.com/guide/numbers/find-a-spreadsheet-tan018055f2f/mac) | Original file management, transfer, locking and passwords |
| 16 | [File removal](https://support.apple.com/guide/numbers/delete-a-spreadsheet-tanc91e7cd31/mac) | Original file management, transfer, locking and passwords |
| 17 | [Print layout](https://support.apple.com/guide/numbers/print-a-spreadsheet-tan0f8a5f969/mac) | Printing and PDF |
| 18 | [Background colors](https://support.apple.com/guide/numbers/change-the-sheet-background-tan92a758dcc/mac) | Sheet background and tab color |
| 19 | [Viewing modes](https://support.apple.com/guide/numbers/change-the-spreadsheet-view-tan25d85b397/mac) | View, selection and keyboard |
| 20 | [Toolbar preferences](https://support.apple.com/guide/numbers/customize-the-toolbar-tan99b20825d/mac) | Preferences and author identity |
| 21 | [Sidebar visibility](https://support.apple.com/guide/numbers/show-or-hide-the-sidebar-tan95190244d/mac) | View, selection and keyboard |
| 22 | [Application preferences](https://support.apple.com/guide/numbers/change-settings-tan2f9dbf1d8/mac) | Preferences and author identity |
| 23 | [Default templates](https://support.apple.com/guide/numbers/set-a-default-template-tan050f77079/mac) | Templates and personalization |
| 24 | [VoiceOver workbook entry](https://support.apple.com/guide/numbers/use-voiceover-to-create-a-spreadsheet-tan70326493e/mac) | VoiceOver |
| 25 | [VoiceOver formulas](https://support.apple.com/guide/numbers/voiceover-create-formulas-autofill-cells-tan3b605018e/mac) | VoiceOver |
| 26 | [Analytics preferences](https://support.apple.com/guide/numbers/change-numbers-privacy-and-analytics-settings-tan959314545/mac) | Preferences and author identity |
| 27 | [In-app assistant](https://support.apple.com/guide/numbers/use-the-assistant-tan52b0934f4/mac) | Subscriptions, intelligence, Magic Fill and external agents |
| 28 | [External agent connection](https://support.apple.com/guide/numbers/connect-external-agents-to-numbers-tand5d77a966/mac) | Subscriptions, intelligence, Magic Fill and external agents |
| 29 | [Table management](https://support.apple.com/guide/numbers/add-or-delete-a-table-tandfc7ebc28/mac) | Tables, titles, geometry and locks |
| 30 | [Grid selection](https://support.apple.com/guide/numbers/select-cells-rows-and-columns-tan8355845e5/mac) | View, selection and keyboard |
| 31 | [Axis insertion and deletion](https://support.apple.com/guide/numbers/add-or-remove-rows-and-columns-tan504013a74/mac) | Insert and delete rows or columns |
| 32 | [Row and column relocation](https://support.apple.com/guide/numbers/move-rows-and-columns-tan0403655e1/mac) | Row and column movement |
| 33 | [Column widths and row heights](https://support.apple.com/guide/numbers/resize-rows-and-columns-tan3e89d0c0f/mac) | Row and column sizes |
| 34 | [Merged regions](https://support.apple.com/guide/numbers/merge-or-unmerge-cells-tan834b645e7/mac) | Merges |
| 35 | [Table typography](https://support.apple.com/guide/numbers/change-how-table-text-looks-tanc0d802398/mac) | Cell text appearance, wrap and alignment |
| 36 | [Table name visibility](https://support.apple.com/guide/numbers/show-hide-or-edit-a-table-title-tanc85d4a1b6/mac) | Tables, titles, geometry and locks |
| 37 | [Gridline color](https://support.apple.com/guide/numbers/change-table-grid-colors-tane80651fe1/mac) | Gridlines and table styles |
| 38 | [Table presets](https://support.apple.com/guide/numbers/use-table-styles-tan6698de8db/mac) | Gridlines and table styles |
| 39 | [Table placement and locking](https://support.apple.com/guide/numbers/resize-move-or-lock-a-table-tancea35ff59/mac) | Tables, titles, geometry and locks |
| 40 | [Cell strings](https://support.apple.com/guide/numbers/add-text-to-tables-tanbc336eea7/mac) | Typed cell content |
| 41 | [Embedded cell objects](https://support.apple.com/guide/numbers/add-objects-to-cells-tan857abff6a/mac) | Objects embedded in cells |
| 42 | [Equity quotes](https://support.apple.com/guide/numbers/add-stock-information-tan2e9e6d2d4/mac) | Online stock data |
| 43 | [Autofill behavior](https://support.apple.com/guide/numbers/autofill-cells-tan0e1129cf6/mac) | Autofill |
| 44 | [Magic Fill suggestions](https://support.apple.com/guide/numbers/use-magic-fill-tan52f80379c/mac) | Subscriptions, intelligence, Magic Fill and external agents |
| 45 | [Cell transfer and clearing](https://support.apple.com/guide/numbers/copy-move-or-delete-cell-content-tan90d4d2a40/mac) | Typed cell content |
| 46 | [Table snapshot](https://support.apple.com/guide/numbers/create-a-snapshot-of-a-table-tandce4782b0/mac) | Snapshot of a table |
| 47 | [Numeric and date display](https://support.apple.com/guide/numbers/format-dates-currency-and-more-tan23393f3a/mac) | Number, date, time, currency, duration and fraction formats |
| 48 | [Custom display patterns](https://support.apple.com/guide/numbers/create-a-custom-cell-format-tan090042718/mac) | Custom cell formats |
| 49 | [Interactive cell controls](https://support.apple.com/guide/numbers/add-checkboxes-and-other-controls-to-cells-tan2a2aa073d/mac) | Checkboxes, sliders, steppers, star ratings and pop-up menus |
| 50 | [Bidirectional grids](https://support.apple.com/guide/numbers/format-tables-for-bidirectional-text-tanacc0af5e4/mac) | Language, locale, bidirectional and vertical writing |
| 51 | [Line wrapping](https://support.apple.com/guide/numbers/wrap-text-to-fit-in-a-cell-tan772215ed9/mac) | Cell text appearance, wrap and alignment |
| 52 | [Conditional highlighting](https://support.apple.com/guide/numbers/highlight-cells-tan93f5de5c3/mac) | Conditional highlighting |
| 53 | [Visibility filters](https://support.apple.com/guide/numbers/filter-data-tan28bd63a8a/mac) | Filters |
| 54 | [Sorting keys](https://support.apple.com/guide/numbers/alphabetize-or-sort-data-in-a-table-tanb46cee2b1/mac) | Sorting |
| 55 | [Category basics](https://support.apple.com/guide/numbers/intro-to-categories-tan7e3e9a388/mac) | Categories and group calculations |
| 56 | [Category definitions](https://support.apple.com/guide/numbers/add-edit-or-delete-categories-tanb8d90f744/mac) | Categories and group calculations |
| 57 | [Group editing](https://support.apple.com/guide/numbers/change-category-groups-tan7cfc99b73/mac) | Categories and group calculations |
| 58 | [Group summaries](https://support.apple.com/guide/numbers/add-calculations-to-summarize-group-data-tan3ec8281cf/mac) | Categories and group calculations |
| 59 | [Pivot basics](https://support.apple.com/guide/numbers/intro-to-pivot-tables-tan7ce76e776/mac) | Pivot table source and fields |
| 60 | [Pivot creation](https://support.apple.com/guide/numbers/create-a-pivot-table-tan7f62056cf/mac) | Pivot table source and fields |
| 61 | [Pivot fields](https://support.apple.com/guide/numbers/add-and-arrange-pivot-table-data-tanab792c2e4/mac) | Pivot table source and fields |
| 62 | [Pivot organization](https://support.apple.com/guide/numbers/change-pivot-table-data-sorted-grouped-tan60cc92dcc/mac) | Pivot sorting, grouping and source details |
| 63 | [Pivot cache refresh](https://support.apple.com/guide/numbers/refresh-a-pivot-table-tanaac8c7972/mac) | Pivot refresh |
| 64 | [Pivot drill-down](https://support.apple.com/guide/numbers/view-the-source-data-for-a-pivot-table-value-tan5420e3caa/mac) | Pivot sorting, grouping and source details |
| 65 | [Quick totals](https://support.apple.com/guide/numbers/quickly-calculate-a-sum-average-and-more-tan64d39ee67/mac) | Quick statistics for a selection |
| 66 | [Formula inputs and references](https://support.apple.com/guide/numbers/calculate-values-using-data-in-table-cells-tan727173a8/mac) | Formulas, operators, references, ranges, anchors, errors and names |
| 67 | [Function documentation](https://support.apple.com/guide/numbers/use-the-formulas-and-functions-help-tana56212d7c/mac) | Function reference and syntax |
| 68 | [Chart source selection](https://support.apple.com/guide/numbers/select-data-to-make-a-chart-tan1c3c6123b/mac) | Data-linked charts |
| 69 | [Categorical chart families](https://support.apple.com/guide/numbers/add-column-bar-line-area-pie-donut-radar-tan727160fa/mac) | Data-linked charts |
| 70 | [XY chart families](https://support.apple.com/guide/numbers/add-scatter-and-bubble-charts-tanfe5f394b/mac) | Scatter, bubble, interactive and other chart families |
| 71 | [Interactive chart playback](https://support.apple.com/guide/numbers/interactive-charts-tanc8e2eb44e/mac) | Scatter, bubble, interactive and other chart families |
| 72 | [Chart removal](https://support.apple.com/guide/numbers/delete-a-chart-tand1d4624b7/mac) | Chart removal and type conversion |
| 73 | [Chart type replacement](https://support.apple.com/guide/numbers/change-a-charts-type-tane43b4e3z/mac) | Chart removal and type conversion |
| 74 | [Series range changes](https://support.apple.com/guide/numbers/modify-chart-data-tan72719392/mac) | Data-linked charts |
| 75 | [Chart bounds](https://support.apple.com/guide/numbers/move-and-resize-charts-tanfe856a974/mac) | Chart position, size and appearance |
| 76 | [Series design](https://support.apple.com/guide/numbers/change-the-look-of-data-series-tand0842863c/mac) | Chart position, size and appearance |
| 77 | [Legends and gridlines](https://support.apple.com/guide/numbers/add-a-legend-gridlines-and-other-markings-tan7b4b0c56/mac) | Chart position, size and appearance |
| 78 | [Chart typography](https://support.apple.com/guide/numbers/change-the-look-of-chart-text-and-labels-tand8f630b4b/mac) | Chart position, size and appearance |
| 79 | [Chart frame](https://support.apple.com/guide/numbers/add-a-chart-border-and-background-tan79508122d/mac) | Chart position, size and appearance |
| 80 | [Chart presets](https://support.apple.com/guide/numbers/use-chart-styles-tan8b5e4e1a5/mac) | Chart position, size and appearance |
| 81 | [Text selection](https://support.apple.com/guide/numbers/select-text-tan84fe9b723/mac) | View, selection and keyboard |
| 82 | [Text entry](https://support.apple.com/guide/numbers/add-text-tana1a324f3c/mac) | Shapes and text boxes |
| 83 | [Clipboard operations](https://support.apple.com/guide/numbers/copy-and-paste-text-tanb27f0a039/mac) | Rich text, equations and writing tools |
| 84 | [Speech input](https://support.apple.com/guide/numbers/use-dictation-to-enter-text-tand45f0f352/mac) | Rich text, equations and writing tools |
| 85 | [Special characters](https://support.apple.com/guide/numbers/use-accents-and-special-characters-tan4f0853c39/mac) | Typed cell content |
| 86 | [Workbook localization](https://support.apple.com/guide/numbers/format-a-spreadsheet-for-another-language-tan3013d2eb5/mac) | Language, locale, bidirectional and vertical writing |
| 87 | [Phonetic hints](https://support.apple.com/guide/numbers/use-phonetic-guides-tanacf04781d/mac) | Language, locale, bidirectional and vertical writing |
| 88 | [Bidirectional writing](https://support.apple.com/guide/numbers/use-bidirectional-text-tan695edb679/mac) | Language, locale, bidirectional and vertical writing |
| 89 | [Vertical layout](https://support.apple.com/guide/numbers/use-vertical-text-tan8df4783ea/mac) | Language, locale, bidirectional and vertical writing |
| 90 | [Typeface and size](https://support.apple.com/guide/numbers/change-the-font-or-font-size-tan7b8dd62c2/mac) | Cell text appearance, wrap and alignment |
| 91 | [Text emphasis](https://support.apple.com/guide/numbers/bold-italic-underline-and-strikethrough-tan19868a8d0/mac) | Cell text appearance, wrap and alignment |
| 92 | [Font color](https://support.apple.com/guide/numbers/change-the-color-of-text-tan30702c872/mac) | Cell text appearance, wrap and alignment |
| 93 | [Capitalization](https://support.apple.com/guide/numbers/change-text-capitalization-tandfba1c680/mac) | Rich text, equations and writing tools |
| 94 | [Character outlines](https://support.apple.com/guide/numbers/add-a-shadow-or-outline-to-text-tan26d9c285e/mac) | Rich text, equations and writing tools |
| 95 | [Paragraph style basics](https://support.apple.com/guide/numbers/intro-to-paragraph-styles-tanb0194e47b/mac) | Rich text, equations and writing tools |
| 96 | [Paragraph styling](https://support.apple.com/guide/numbers/apply-a-paragraph-style-tan24039c59e/mac) | Rich text, equations and writing tools |
| 97 | [Paragraph style management](https://support.apple.com/guide/numbers/create-rename-or-delete-paragraph-styles-tan3507f9d6d/mac) | Rich text, equations and writing tools |
| 98 | [Paragraph style resets](https://support.apple.com/guide/numbers/update-or-revert-a-paragraph-style-tan49346dc4b/mac) | Rich text, equations and writing tools |
| 99 | [Style shortcuts](https://support.apple.com/guide/numbers/use-a-keyboard-shortcut-to-apply-a-style-tan2328cae32/mac) | Rich text, equations and writing tools |
| 100 | [Tracking](https://support.apple.com/guide/numbers/adjust-character-spacing-tan3c6c0b2ab/mac) | Rich text, equations and writing tools |
| 101 | [Initial capitals](https://support.apple.com/guide/numbers/add-drop-caps-tanf9f01d302/mac) | Rich text, equations and writing tools |
| 102 | [Superscripts and subscripts](https://support.apple.com/guide/numbers/raise-and-lower-characters-and-text-tan85f58c5f3/mac) | Rich text, equations and writing tools |
| 103 | [Fraction substitutions](https://support.apple.com/guide/numbers/format-fractions-automatically-tand097cb93f/mac) | Rich text, equations and writing tools |
| 104 | [Character presets](https://support.apple.com/guide/numbers/create-and-use-character-styles-tan7aaef6765/mac) | Rich text, equations and writing tools |
| 105 | [Smart punctuation](https://support.apple.com/guide/numbers/format-dashes-and-quotation-marks-tane7f9690fb/mac) | Rich text, equations and writing tools |
| 106 | [East Asian scripts](https://support.apple.com/guide/numbers/format-chinese-japanese-or-korean-text-tanf37856e0c/mac) | Language, locale, bidirectional and vertical writing |
| 107 | [Tab positions](https://support.apple.com/guide/numbers/set-tab-stops-tan1b4061876/mac) | Rich text, equations and writing tools |
| 108 | [Text alignment](https://support.apple.com/guide/numbers/align-text-tan7ae54832c/mac) | Cell text appearance, wrap and alignment |
| 109 | [Text columns](https://support.apple.com/guide/numbers/format-text-into-columns-tan638f0caae/mac) | Rich text, equations and writing tools |
| 110 | [Leading](https://support.apple.com/guide/numbers/adjust-line-spacing-tanc1407ead3/mac) | Rich text, equations and writing tools |
| 111 | [List layout](https://support.apple.com/guide/numbers/format-lists-tanf5151d179/mac) | Rich text, equations and writing tools |
| 112 | [Mathematical typesetting](https://support.apple.com/guide/numbers/add-and-edit-equations-tanc4ea80a51/mac) | Rich text, equations and writing tools |
| 113 | [Text effect](https://support.apple.com/guide/numbers/add-a-highlight-effect-to-text-tan2246b3397/mac) | Rich text, equations and writing tools |
| 114 | [Hyperlinks](https://support.apple.com/guide/numbers/add-links-tan38c68b48b/mac) | Links |
| 115 | [Paragraph rules](https://support.apple.com/guide/numbers/add-borders-and-rules-lines-to-separate-text-tan4887291b0/mac) | Rich text, equations and writing tools |
| 116 | [Raster images](https://support.apple.com/guide/numbers/add-an-image-tan006229d77/mac) | PNG images |
| 117 | [Image galleries](https://support.apple.com/guide/numbers/add-an-image-gallery-tan1aba25ae7/mac) | Image editing, galleries, video, audio and 3D objects |
| 118 | [Image adjustments](https://support.apple.com/guide/numbers/edit-an-image-tan8e7a04c41/mac) | Image editing, galleries, video, audio and 3D objects |
| 119 | [Shape geometry](https://support.apple.com/guide/numbers/add-and-edit-a-shape-tan1a3d942c9/mac) | Shapes and text boxes |
| 120 | [Boolean shape operations](https://support.apple.com/guide/numbers/combine-or-break-apart-shapes-tan19969c3e5/mac) | Custom paths, diagrams and shape library |
| 121 | [Freeform paths](https://support.apple.com/guide/numbers/draw-a-shape-tana1f067dfc/mac) | Custom paths, diagrams and shape library |
| 122 | [Shape library](https://support.apple.com/guide/numbers/save-a-shape-to-the-shapes-library-tan00cfbf686/mac) | Custom paths, diagrams and shape library |
| 123 | [Shape labels](https://support.apple.com/guide/numbers/add-and-align-text-inside-a-shape-tanc0d6d00ef/mac) | Shapes and text boxes |
| 124 | [3D models](https://support.apple.com/guide/numbers/add-3d-objects-tan43258c0f6/mac) | Image editing, galleries, video, audio and 3D objects |
| 125 | [Connectors and arrows](https://support.apple.com/guide/numbers/add-lines-and-arrows-tand35e56a2a/mac) | Custom paths, diagrams and shape library |
| 126 | [Drawing playback](https://support.apple.com/guide/numbers/animate-share-or-save-drawings-tanfd0ff84ac/mac) | Image editing, galleries, video, audio and 3D objects |
| 127 | [Video and audio placement](https://support.apple.com/guide/numbers/add-video-and-audio-tan6e4f57f0d/mac) | Image editing, galleries, video, audio and 3D objects |
| 128 | [Microphone capture](https://support.apple.com/guide/numbers/record-audio-tane3306afd7/mac) | Image editing, galleries, video, audio and 3D objects |
| 129 | [Media trims](https://support.apple.com/guide/numbers/edit-video-and-audio-tan6278fc4be/mac) | Image editing, galleries, video, audio and 3D objects |
| 130 | [Media encodings](https://support.apple.com/guide/numbers/set-movie-and-image-formats-tan0ce808cec/mac) | Image editing, galleries, video, audio and 3D objects |
| 131 | [Rulers](https://support.apple.com/guide/numbers/use-rulers-tan21ae46cd3/mac) | Guides, nested shapes, captions and effects |
| 132 | [Object coordinates](https://support.apple.com/guide/numbers/position-and-align-objects-tanecc6f7f80/mac) | Canvas placement, fill, size and locking |
| 133 | [Alignment guides](https://support.apple.com/guide/numbers/use-alignment-guides-tanfa193c667/mac) | Guides, nested shapes, captions and effects |
| 134 | [Nested objects](https://support.apple.com/guide/numbers/place-objects-inside-a-text-box-or-shape-tanc76a1ca33/mac) | Guides, nested shapes, captions and effects |
| 135 | [Stacking, groups and locks](https://support.apple.com/guide/numbers/layer-group-and-lock-objects-tan7fb86b731/mac) | Canvas placement, fill, size and locking |
| 136 | [Opacity](https://support.apple.com/guide/numbers/change-object-transparency-tana55a67f72/mac) | Guides, nested shapes, captions and effects |
| 137 | [Shape and text fills](https://support.apple.com/guide/numbers/fill-shapes-text-boxes-color-image-tand33c795b2/mac) | Canvas placement, fill, size and locking |
| 138 | [Outlines](https://support.apple.com/guide/numbers/add-a-border-to-an-object-or-sheet-tan51538dd20/mac) | Guides, nested shapes, captions and effects |
| 139 | [Object titles and captions](https://support.apple.com/guide/numbers/add-a-caption-or-title-tan826e27a78/mac) | Guides, nested shapes, captions and effects |
| 140 | [Shadows and reflections](https://support.apple.com/guide/numbers/add-a-reflection-or-shadow-tan59034ffa8/mac) | Guides, nested shapes, captions and effects |
| 141 | [Style presets](https://support.apple.com/guide/numbers/use-object-styles-tan2ba523e09/mac) | Guides, nested shapes, captions and effects |
| 142 | [Transforms](https://support.apple.com/guide/numbers/resize-rotate-and-flip-objects-tan05e0da5e3/mac) | Canvas placement, fill, size and locking |
| 143 | [Dictionary lookup](https://support.apple.com/guide/numbers/look-up-words-tan6400d7330/mac) | Rich text, equations and writing tools |
| 144 | [Search and replace](https://support.apple.com/guide/numbers/find-and-replace-text-tan71c6a7a38/mac) | Rich text, equations and writing tools |
| 145 | [Substitution preferences](https://support.apple.com/guide/numbers/replace-text-automatically-tan217572f42/mac) | Rich text, equations and writing tools |
| 146 | [Spelling](https://support.apple.com/guide/numbers/check-spelling-tana7834ae05/mac) | Rich text, equations and writing tools |
| 147 | [Comment identity](https://support.apple.com/guide/numbers/set-author-name-and-comment-color-tan49b5ea3f1/mac) | Preferences and author identity |
| 148 | [Highlights in text](https://support.apple.com/guide/numbers/highlight-text-tandfd2b2060/mac) | Rich text, equations and writing tools |
| 149 | [Comments and printing](https://support.apple.com/guide/numbers/add-and-print-comments-tan9cb3153b0/mac) | Comments |
| 150 | [File delivery](https://support.apple.com/guide/numbers/send-a-spreadsheet-tan368d49f8b/mac) | Sharing and collaboration |
| 151 | [Collaboration overview](https://support.apple.com/guide/numbers/intro-to-collaboration-tan0bbbf4c04/mac) | Sharing and collaboration |
| 152 | [Invitations](https://support.apple.com/guide/numbers/invite-others-to-collaborate-tan4a984ab42/mac) | Sharing and collaboration |
| 153 | [Shared editing](https://support.apple.com/guide/numbers/collaborate-on-a-shared-spreadsheet-tan294143e8d/mac) | Sharing and collaboration |
| 154 | [Activity tracking](https://support.apple.com/guide/numbers/latest-activity-a-shared-spreadsheet-tan3e78b14d5/mac) | Sharing and collaboration |
| 155 | [Sharing permissions](https://support.apple.com/guide/numbers/change-a-shared-spreadsheets-settings-tan63d7bc583/mac) | Sharing and collaboration |
| 156 | [Revoking access](https://support.apple.com/guide/numbers/stop-sharing-a-spreadsheet-tan202575ead/mac) | Sharing and collaboration |
| 157 | [Shared folders](https://support.apple.com/guide/numbers/shared-folders-and-collaboration-tane54cc43f0/mac) | Sharing and collaboration |
| 158 | [Box integration](https://support.apple.com/guide/numbers/use-box-to-collaborate-tanac03e4598/mac) | Sharing and collaboration |
| 159 | [iCloud storage](https://support.apple.com/guide/numbers/use-icloud-with-numbers-tan79be8e93/mac) | Sharing and collaboration |
| 160 | [Text and Excel import](https://support.apple.com/guide/numbers/import-an-excel-or-text-file-tan9f3c54bdc/mac) | External import |
| 161 | [Alternative export formats](https://support.apple.com/guide/numbers/export-to-excel-or-another-file-format-tan3b922d4ad/mac) | Excel, CSV and other exports |
| 162 | [Size reduction](https://support.apple.com/guide/numbers/reduce-the-spreadsheet-file-size-tan0936d8988/mac) | Compaction and package layout |
| 163 | [Package directories](https://support.apple.com/guide/numbers/save-a-large-spreadsheet-as-a-package-file-tan5337edcfb/mac) | Compaction and package layout |
| 164 | [Revision recovery](https://support.apple.com/guide/numbers/restore-an-earlier-version-of-a-spreadsheet-tan7f1de6ec5/mac) | Original file management, transfer, locking and passwords |
| 165 | [Document relocation](https://support.apple.com/guide/numbers/move-a-spreadsheet-tan319971cbf/mac) | Original file management, transfer, locking and passwords |
| 166 | [Document lock](https://support.apple.com/guide/numbers/lock-a-spreadsheet-tan4c21a4c1c/mac) | Original file management, transfer, locking and passwords |
| 167 | [Encryption](https://support.apple.com/guide/numbers/password-protect-a-spreadsheet-tan42502bf11/mac) | Original file management, transfer, locking and passwords |
| 168 | [Custom template library](https://support.apple.com/guide/numbers/create-and-manage-custom-templates-tan57e4f9f9c/mac) | Templates and personalization |
| 169 | [AirDrop transfers](https://support.apple.com/guide/numbers/transfer-spreadsheets-with-airdrop-tan783faa336/mac) | Original file management, transfer, locking and passwords |
| 170 | [Handoff continuity](https://support.apple.com/guide/numbers/transfer-spreadsheets-with-handoff-tana6996ed85/mac) | Original file management, transfer, locking and passwords |
| 171 | [Finder transfers](https://support.apple.com/guide/numbers/transfer-spreadsheets-with-the-finder-tan33125c726/mac) | Original file management, transfer, locking and passwords |
| 172 | [Keyboard commands](https://support.apple.com/guide/numbers/keyboard-shortcuts-tana45192591/mac) | View, selection and keyboard |
| 173 | [Shortcut notation](https://support.apple.com/guide/numbers/keyboard-shortcut-symbols-tan6f3e4ba25/mac) | View, selection and keyboard |
| 174 | [Legal information](https://support.apple.com/guide/numbers/copyright-tana34daa50/mac) | Version and help |
