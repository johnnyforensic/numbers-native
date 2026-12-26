"""Validate locally produced synthetic control files without distributing them."""

from __future__ import annotations

from contextlib import contextmanager
from pathlib import Path
from tempfile import TemporaryDirectory

from . import check, create, read, snapshot
from .archive import Document
from .graph import PREVIEWS, identity
from .packing import _publish_folder
from .util import dump, require

# Blank table styles and app records observed in the tested build.
KINDS = set(
    map(
        int,
        (
            "1 2 205 210 213 219 222 401 601 2001 2021 2022 2023 2025 2043 3016 3045 3047 "
            "3061 3091 3097 4000 4003 4004 4008 4009 4011 5020 5022 5024 5026 5028 5030 6000 6001 6002 6003 "
            "6004 6005 6006 6008 6030 6204 6220 6247 6267 6305 6316 6317 6318 6365 6366 6372 6373 6383 10024 "
            "11006 11011 11014 11015 12009 12026 12028 12050"
        ).split(),
    )
)
AUX = PREVIEWS | {
    "Metadata/Properties.plist",
    "Metadata/DocumentIdentifier",
    "Metadata/BuildVersionHistory.plist",
}
SCALARS = {"A1": "Vendor", "B1": "Cash", "A2": "Render A", "B2": 2.4, "B3": 1.6}


def validate_control(source, count):
    """Refuse changes in the shell or any unexpected visible content. This is not a privacy scrubber."""
    require(
        source.is_file() and not source.is_symlink() and source.stat().st_size <= 5_000_000,
        "use only local synthetic single-file blank controls",
    )
    with Document(source) as d:
        require(
            not d.opaque and not d.lzfse and all(x.kind in KINDS for x in d.objects.values()),
            "unrecognized record in template",
        )
        require(
            all(k in AUX or k in d.components and k.startswith("Index/") for k in d.source),
            "additional material in template",
        )
        identity(d)
        st = check.structural(d)
        require(
            st["sheets"] == st["tables"] == count
            and st["stored_cells"] == 5
            and not any(
                st[k] for k in ("stored_formulas", "stored_errors", "opaque_cells", "pending_recalculation")
            ),
            "wrong synthetic structure",
        )
        b = read.project(d)
        require(
            b["locale"] == "en_US" and not b["media"] and not b["custom_formats"],
            "requires en_US Blank controls with no attachments or custom formats",
        )
        for i, s in enumerate(b["sheets"]):
            require(
                s["name"] == "Sheet " + str(i + 1)
                and not s["hidden"]
                and len(s["tables"]) == 1
                and not s["objects"],
                "expected visible default sheets, each with one table",
            )
            t = s["tables"][0]
            require(
                t["name"] == "Table 1"
                and t["header_rows"] == t["header_columns"] == 1
                and t["footer_rows"] == 0
                and t["tiles"] == 1
                and not any(
                    t.get(k)
                    for k in (
                        "filtered_rows",
                        "locked",
                        "categories",
                        "merge_ranges",
                        "hidden_columns",
                        "hidden_rows",
                        "pivot",
                        "sort_rules",
                        "highlight_specs",
                    )
                ),
                "use the default Blank table",
            )
            cells = read.values_by_address(t)
            values = SCALARS if i == 0 else {}
            require(
                cells.keys() == values.keys()
                and all(read.match_value(cells[k], v) for k, v in values.items()),
                "unexpected template cell or type",
            )
        return dict(tables=count, locale=b["locale"], timezone=b["timezone"])


@contextmanager
def for_plan(source, plan):
    """Use one matching local Blank for this command only, without changing registered controls."""
    if source is None:
        yield None
        return
    count = create.validate(plan)
    source = Path(source)
    require(
        source.suffix.lower() == ".numbers" and not source.is_symlink() and source.is_file()
        and source.stat().st_size <= 5_000_000,
        "use a local single-file synthetic Blank control as described in VERIFY.md",
    )
    name = f"tables-{count:02d}.numbers"
    with TemporaryDirectory(prefix="numbers-control-") as tmp:
        root = Path(tmp)
        copy = root / name
        snapshot.copy_file(source, copy)
        digest = snapshot.digest_file(copy)
        require(digest == snapshot.digest_file(source), "source changed while copying")
        validate_control(copy, count)
        copy.chmod(0o400)
        (root / "manifest.json").write_bytes(dump({name: digest}))
        yield root


def register(folder, *, check_only=False, destination=None):
    folder = Path(folder)
    dest = create.SEED_DIR if destination is None else Path(destination)
    require(folder.is_dir() and not folder.is_symlink(), "expected local controls directory")
    if not check_only:
        require(
            not dest.exists() and not dest.is_symlink(),
            "local seeds already exist. Use --check-only to test a set",
        )
        require(not dest.parent.is_symlink(), "linked control folder")
        dest.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    manifest = {}
    metadata = []
    with TemporaryDirectory(prefix="numbers-seeds-", dir=None if check_only else dest.parent) as tmp:
        root = Path(tmp) / "validated"
        root.mkdir(mode=0o700)
        for i in range(1, create.MAX_TABLES + 1):
            name = f"tables-{i:02d}.numbers"
            p = folder / name
            out = root / name
            require(p.stat().st_size <= 5_000_000, "oversize seed")
            snapshot.copy_file(p, out)
            digest = snapshot.digest_file(out)
            require(digest == snapshot.digest_file(p), "source changed while copying")
            metadata.append(validate_control(out, i))
            manifest[name] = digest
            out.chmod(0o400)
        require(len({m["timezone"] for m in metadata}) == 1, "mixed time zones")
        (root / "manifest.json").write_bytes(dump(manifest))
        (root / "manifest.json").chmod(0o400)
        for i in range(1, create.MAX_TABLES + 1):
            plan = {
                "sheets": [
                    dict(
                        name="Synthetic",
                        tables=[
                            dict(
                                name="Case " + str(j),
                                rows=[
                                    ["Label", "Value"],
                                    ["First", 2],
                                    ["Next", dict(formula="=B2+1", expected=3)],
                                ],
                            )
                            for j in range(i)
                        ],
                    )
                ]
            }
            trial = Path(tmp) / f"Case-{i}.numbers"
            create.create(plan, trial, _seed_root=root)
            with Document(trial) as d:
                st = check.structural(d)
                require(
                    st["stored_formulas"] == st["tables"] == i and st["pending_recalculation"],
                    "trial did not compile",
                )
        if not check_only:
            _publish_folder(root, dest)
    return dict(
        ok=True,
        installed=not check_only,
        controls=metadata,
        trial_builds=len(metadata),
        native_verification="Rerun the native entry-point trials for fresh controls or a changed build.",
    )
