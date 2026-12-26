# Numbers 16 native storage notes

An implementation notebook for build 7052.0.68. These are measured structures and conservative recognition rules. Apple can change the format. Numeric kinds identify a payload class. A decimal path like `6001.4.3` means field 3 inside field 4 of a kind-6001 message. An archive object ID, a calculation owner number, a local dictionary key and a table UUID are separate namespaces.

## 1. Container and records

`archive.Document` opens an unencrypted ZIP or package, optionally with `Index.zip`. The logical view combines the index with the other members without extracting arbitrary paths. A duplicate index, unsafe names, normalization collisions, symlinks, special files, oversized members, duplicate IDs or a bad record abort the read. Limits include 30,000 members, 256 MiB per member, 1 GiB of logical content, 128 MiB per inflated IWA stream and 256 MiB of total inflated index data. These are project limits.

- A typical `Index/*.iwa` uses a sequence of chunks. Byte 0 is the chunk type, followed by a three-byte little-endian compressed length. A type-zero chunk contains a raw Snappy block with an uncompressed-size varint. Backreferences can overlap. The decoder bounds expansion and validates the resulting size. The normal encoder uses literal blocks. `package --compact` attempts smaller blocks, decodes every candidate and keeps only improvements. Selected LZFSE streams can be read through the macOS compression framework. Content edits reject LZFSE and operation history.
- Inflated records have a varint header length, a protobuf ArchiveInfo and one or more payloads. ArchiveInfo field 1 is the object ID. Field 2 repeats the MessageInfo descriptor. Descriptor fields 1, 2, 3, 5 and 6 carry the type, version payload, length, referenced object IDs and data IDs. Slice payloads by their own lengths.
- `wire.Message` keeps the original bytes of every field and its position. Wire types 0, 1, 2 and 5 are supported. Replacing a path rewrites the selected field and necessary envelope lengths. Unknown fields survive ordinary path changes. Rebuilding a derived dictionary or graph requires a recognized shape. Multiple payloads are read-only except the measured secondary type fallbacks on radar and donut chart records.
- The document metadata object is ID 2, kind 11006. Check its version against `Metadata/Properties.plist` and the document UUID against `Metadata/DocumentIdentifier`. The allocation high-water mark, component membership, UUID mappings and intercomponent links must remain coherent. New content derivatives receive independent document and version identities. Stale preview members are omitted. The app can regenerate them. Repackaging instead preserves logical content and identity.

`graph.Transaction` stages changes against a source digest. It rejects unsupported collaboration markers, incomplete external data, opaque history and unexpected graph shapes. Before exclusive publication to a new path it reopens the candidate, checks the complete expected record set and bytes, compares unmodified member data, tests references and identity, calls operation-specific checks and verifies that the original still matches. Byte preservation is strongest for untouched payloads and member contents. A different ZIP header or a Numbers resave can change whole-file bytes.

## 2. Sheets and independent tables

| Record | Observed fields |
|---|---|
| 1, document at ID 1 | Field 1 is ordered sheet references. Field 5 leads to the sidebar tree |
| 2, sheet | 1 name, 2 ordered drawables, 3 portrait flag, 6 and 7 automatic or explicit print scale, 22 sheet style, 25 hidden |
| 205 | Sidebar branches and leaves. Children are field 2, represented object is field 3 |
| 6000 | Table drawable. Parent sheet in 1.2, geometry in 1.1, model reference in 2. Pivot-specific shadow link in 15 |
| 6001 | Table model. 1 UUID, 4 data store, 6 and 7 dimensions, 8 name, 9–11 header and footer counts, 12–13 freezing, 22 title, 29 and 32 print repetition |
| 6267 | Model field 46 refers to stable axis identities. Columns use field 1 and rows field 4 |
| 6305 | Model field 49 refers to related bounds. Fields 2 and 3 are column and row counts |
| 12050 | Sheet style. The supported overrides are flat background and tab colors |

A table's cell addresses are local. Two B2 cells on one sheet can refer to completely different data. Resolve document → visible sheet → drawable → table model first. Walking all physical models as if each were a user table also returns pivot internals.

Creation starts with an independently pinned local Blank control with one sheet for each requested table. `create.arrange` assigns existing table slots to the requested sheets, synchronizes sidebar and parent links, removes redundant sheet-only objects and the seed view cache and adjusts weak links. `write_table` updates the model, both axes, headers, bounds, grid, sizes and drawable. Object IDs are local to the seed. Never rely on a particular numeric table ID.

## 3. Sparse data and cached values

The store at `6001.4` references a tile store at field 3. Each entry identifies a tile index and a 6002 record. Use the recorded row stride, normally 256, when deriving absolute row numbers. Model bounds, tile indices, row counts and offsets are checked. For a plain table the direct writer can emit 16 blocks of 256 rows each, up to 128 columns. Only the initial block and blocks with stored rows need entries. A table with entries 0, 3 and 4 can legitimately omit blocks 1 and 2. The row index in an entry is local. Never infer the block from its position in the list.

Each added tile needs an unused object ID, its own `Index/Tables/Tile-ID.iwa` component and an entry in the component metadata. Use a matching build profile, generation and version from the first tile. Keep the sorted tile IDs in the model's references, with directory and component ownership in sync. An edit may touch several blocks and update global header counts. Verify all untouched tiles byte for byte. Unknown strides, order, row offsets, segmented axes and extended models are outside this edit path. Long tables allow guarded literal changes. Use the app for rewriting formulas in a multi-block workbook. The 6002 storage blocks are independent of the smaller 4009 calculation buckets.

In the long-table trial (controls 147–153), adding B513 to the sparse model changed its indices from [0, 3, 4] to [0, 2, 3, 4]. The accompanying edit to B4095 in a second table changed the last block. Seven existing records changed, one was added, and 1,013 remained identical. Numbers recomputed thirteen stale results on opening the derivative. All 8,204 program digests persisted across the six long-workbook states.

Each tile has repeated rows at field 5. A v5 row carries its local index at 1, stored-cell count at 2, compatibility data and offsets at 3 and 4, version at 5, cell bytes at 6 and 16-bit little-endian offsets at 7. The missing-column marker is 65535. Field 8 selects offsets in four-byte units. A missing entry and an explicitly formatted blank can both look empty.

A v5 cell starts with a 12-byte header. Byte 1 identifies the type. A little-endian mask at byte 8 selects packed slots in ascending bit order. Recognized types include 0 blank, 1 covered, 2 number, 3 text, 5 date, 6 Boolean, 7 duration, 8 error, 9 rich text and 10 currency. A formula can coexist with any supported result kind. Never infer its absence from the displayed value.

- Bit 0 stores the 16-byte decimal. The measured finite representation uses a 113-bit coefficient, a biased exponent with offset 6176 and a sign bit. Use Decimal for comparisons. Preserve a trailing zero or exact input with an explicit number string where needed. Dates use a double measured from 2001-01-01. Durations use seconds. Percentages are numeric fractions with a display format.
- Shared data-list records are kind 6005. Keys are local. Store fields 4, 5 and 6 contain text, styles and formulas. Other lists hold rich text, highlights, comments, controls and formats. Formula bit 9 selects the formula entry's field 5. A cell can retain inactive formats. Distinguish the active format from the original style and the typed value.
- A guarded edit checks the dictionary references and usage counts. It appends or reuses entries, adjusts affected counts and retains unaffected key numbers. A segmented or extended list can be readable but unsafe to mutate. Unsupported layouts are reported or refused. Ordinary edits are deliberately stricter than ordinary reads.

An explicit zero-length result is encoded as text with a shared string entry of length zero. The cell still references its formula program in bit 9. A missing cell, a numeric zero and a stored error follow different paths. The writer requires an explicit forecast and retains the pending calculation state for every new formula.

## 4. Formula programs and the calculation graph

`formulas.py` parses an English expression into an explicit tree with typed literals and resolved table identities. It emits postfix tokens in an enclosing list. Operators 1–12 represent arithmetic, concatenation and comparisons. Unary minus is 13 and percent is 15. Token 16 holds a function ID in field 2 and an argument count in 3. Literals use 17, 18 and 19. Grouping uses 25. The tested branching calls need 34 and 35 wrappers around later arguments. Some numeric tokens contain both a floating approximation and the exact decimal halves.

- A point reference uses token 36. Fields 26 and 27 hold the column and row. Each scalar axis uses a signed zigzag value and a lock flag. An unlocked component is relative to the formula cell. A locked component is absolute. Field 28 identifies an external table. Omission of one axis supports measured whole-row or whole-column forms.
- A rectangle uses token 67. Sticky flags are in 33 and the relative and absolute intervals in 40. Fixed references can also require 41. A whole-column span uses a special row extent. A bounded alias is resolved at compile time. A dynamic alias becomes a native whole-column reference. A displayed name can resolve to the same program as its coordinate.
- The decoder reports a normalized expression when recognized and tracks the program digest. Canonical means the compiler can reconstruct the measured program. A valid expression can be noncanonical after native insert/delete history. Preserve its original bytes and avoid program rewrites.
- `check` separates ordinary programs into canonical, inspection-only and opaque counts. Inspection-only means readable normalized syntax without byte-for-byte re-encoding. The reader reconstructs necessary parentheses from the stored postfix order, even when explicit grouping markers are missing. Tokens 66, 68 and 70 mark unsupported category, view and spill references.
- `trace.py` reads ordinary canonical programs, expands point and bounded range references and computes shortest paths by table UUID and cell position. A formula remains a candidate even if a condition, lookup or inactive branch makes its current value insensitive to the input. Charts and pivots are reported separately by source table. `replay` requires a static path for each asserted changed result.

A program alone cannot ensure recalculation. Keep these layers consistent.

| Kind | Role |
|---|---|
| 4000 | Calculation engine. Owner set, node total, cross-table references in 7, pending-state reference in 15, locale and time zone |
| 4008 | Owner matching a UUID, numeric owner ID and role. Ordinary tables use role 1, chart owners 2, merge owners 5. Additional owners serve labels and other features |
| 4009 | Tiled cell dependencies, bucketed in 32 columns × 128 rows. These must agree with the expanded owner nodes |
| 4010 | Range dependency records grouped by target owner |
| 4011 | Pending recalculation. Field 2 contains the owner-indexed sets of column and row intervals to recompute |

`calculation.py` synchronizes point edges, local and external ranges, header maps, whole-axis spans, UUID maps and global reverse references. A fresh formula receives the plan's independently predicted result as a provisional cache. The writer marks affected programs pending. Existing unrecognized pending state is rejected. Numbers can specialize lookup dependencies after calculation, so compare stable formula programs and real outcomes across a native save. An empty pending set says nothing about pivot freshness.

Moving an axis item permutes its stable UUIDs, position-dependent metadata, cells and sizes. Remap formula hosts and targets, reconstruct offsets and rebuild the graph. Both fixed and relative references can follow a moved item. Reject a range split into disconnected fragments. A sort can keep the original coordinates and point at different labels. Insertion and deletion can leave range-history extensions after a visually identical restoration.

## 5. Workbook features

- **Merges and filters.** Measured merge rules live at 6001.47.2 with a separate calculation owner. A merge cannot discard data or cover referenced cells. Quick Filters have both a compatibility representation in 6220 and an active representation beneath model field 70. Inspect axis UUIDs for hidden and filtered positions. A stale numeric count alone is unreliable.
- **Highlighting and controls.** Cell bit 7 selects a rule set with separate 6010, cell-style and paragraph-style records. Inspect the rule definition and the currently winning rule. Bit 10 selects a control specification. Input type, range, step size and menu choices must agree with the underlying cell.
- **Charts.** A 5021 drawable combines its style references, chart type, labels, point grid and data mediator. The mediator contains table-bound programs for categories, titles and series. A chart owner carries distinct point and range edges. The constructor remaps local style objects and identities before connecting the mediator. A chart can have old on-disk points even after its live source changes. Test the editable link in Numbers.
- **Pivots.** The regular model points at a 6370 owner through field 85. Inspect its shadow source separately. In the tested empty shell, fields 3 and 5 contain row and aggregate descriptors. The sum code is 2. Bind stable source column UUIDs and new rule IDs. Preserve whole-source definition 17 and refresh UUID 18. Change the configuration IDs at 19 and 20. Keep the empty indication until a real Refresh. The displayed grand total may have no ordinary physical row.
- **Text, media and comments.** Standalone shapes use 2011, text stories 2001, images 3005, links 2032 and plain cell comment threads 3056. Text and label edits require an identified uniform story. Embedded PNGs are bound explicitly by checksum. Preserve media IDs and data relationships. Cell comment roots use bit 19 and replies follow field 4. No author lookup is necessary.

### Conditional formula results and linked ranges

The writer resolves predicted scalar values before it chooses an initial highlight. It retains the original formula and keeps the role-3 conditional owner separate from the role-1 cell calculation. The result cell stores the program link in bit 9 and the conditional group and current winner in bits 7 and 8. The no-match marker is 15. After a save the reader checks the recognized rule list and selected style against the stored value. Input edits preserve these records and mark the relevant calculations pending.

Chart owners store point links in 32-column by 128-row dependency buckets. The sentinel at column 255, row 0 belongs to the bucket starting at column 224, row 0. List buckets in ascending row order and then column order. In a 366-point line chart, column-first ordering caused Numbers to duplicate the sentinel on save. Row-first ordering preserved every dependency coordinate through both endpoint edits and three native saves. Each category and each row-oriented series needs the correct bucket across boundaries 128 and 256. The CLI compares the complete point grid, labels, matching table identity and the ordered series, category and title programs. It hashes length-prefixed program bytes with a field tag so omissions, replacements and reordering are visible even when counts agree.

### Building a two-sheet pivot workbook

`pivot_create.py` starts with one verified, never-configured synthetic pivot. It rebuilds a literal source and its invisible model. Source and shadow share the ordered row and column UUIDs and 6305 extents. The shadow carries sequential field 90 values for text (3), ordinary numbers (2) or money (10). Its compact 6002 rows use four-byte offsets, a width equal to the real column count and compatibility markers taken from the seed. A formatted blank on the visible source can be omitted from this unstyled copy.

The type 100 calculation owner bounds the shadow. The type 205 grouping owner links column A through 4009 points and a 4010 range. A 6373 record and its related 6382 and 6383 records repeat boundary information for the first column. Keep its ordered row IDs, count, first and last label and range synchronized. The procedure rebuilds the visible header name registry and occupied dimensions, refreshes field identities and verifies all source and shadow values. It leaves the previous refresh identity, timestamp and the empty state intact. It cannot generate fresh pivot results.

Controls 138 and 155 are native references of different shapes. Trial 156 and the CLI cases 158, 159, 164 and 165 used control 138. Saves 157, 160, 161, 166 and 167 followed real Refresh actions. On the first save, Numbers can eliminate explicit bold settings already supplied by a style parent. When comparing an initial fill, the verifier requires the same cell bytes, a byte-identical parent, the same inherited setting and the exact removal of one matching bold property with its count adjustment. Later refreshes require an unchanged source table. Visible order can be alphabetical even when stored order follows the source.

## 6. Change discipline

Use paired minimal captures and vary one property at a time. Compare the model, data lists, engine, owner maps, drawable and native UI. Guard the observed shape before writing. Include a deliberate failure probe and a held-out result. Check the change in Numbers after a real edit, refresh as necessary, save, close and reopen. Preserve the first counterexample when tightening a guard. [The report](REPORT.md) identifies the controls behind each claim. [Verification](VERIFY.md) explains how to replay them.
