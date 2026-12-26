"""Prepare and register small Numbers-created chart controls local to this Mac."""

from pathlib import Path
from tempfile import TemporaryDirectory

from . import check, create, linked, read, seed_setup, snapshot
from .archive import Document
from .graph import identity
from .packing import _publish_folder
from .util import dump, require

SHAPES = {
    "column": 1,
    "bar": 2,
    "line": 3,
    "scatter": 2,
    "bubble": 3,
    "pie": 1,
    "donut": 1,
    "area": 2,
    "radar": 3,
    "mixed": 2,
    "2-axis": 2,
    "stacked bar": 2,
    "stacked area": 2,
    "stacked column": 2,
    "3D column": 2,
    "3D stacked column": 2,
    "3D bar": 2,
    "3D stacked bar": 2,
    "3D line": 2,
    "3D area": 2,
    "3D stacked area": 2,
    "3D pie": 1,
    "interactive column": 2,
    "interactive bar": 2,
    "interactive scatter": 3,
    "interactive bubble": 3,
}
KINDS = seed_setup.KINDS | {11008, 5025, 5027, 5029, 12006, 4010, 5021, 5023}


def plan(kind):
    n = SHAPES[kind]
    if kind in linked.XY:
        vals = [["Distance", "Time", "Weight"], [10, 4, 5], [20, 10, 15], [30, 6, 8], [40, 15, 7]]
        table = dict(
            name="Coordinates",
            rows=[r[:n] for r in vals],
            header_columns=0,
            column_widths=[126] * n,
            row_height=30,
        )
    else:
        grid = [
            ["Quarter", "Sales", "Units", "Hours"],
            ["Winter", 10, 18, 7],
            ["Spring", 20, 15, 6],
            ["Summer", 30, 12, 5],
            ["Fall", 40, 9, 4],
        ]
        table = dict(
            name="Values", rows=[r[: n + 1] for r in grid], column_widths=[126] + [96] * n, row_height=30
        )
    return dict(sheets=[dict(name="Series", tables=[table])])


def demo(kind):
    spec = plan(kind)
    sh = spec["sheets"][0]
    sh["charts"] = [
        dict(type=kind, table=sh["tables"][0]["name"], box=[60, 275, 360, 360 if kind in linked.ONE else 220])
    ]
    return spec


def prepare(folder):
    dest = Path(folder)
    require(not dest.exists() and not dest.is_symlink(), "use a new private folder")
    with TemporaryDirectory(prefix="chart-inputs-", dir=dest.parent) as tmp:
        root = Path(tmp) / "controls"
        root.mkdir(mode=0o700)
        for kind in SHAPES:
            create.create(plan(kind), root / (kind + ".numbers"))
        _publish_folder(root, dest)
    return dict(
        folder=str(dest),
        action="Use separate scratch copies of these synthetic files. Select the whole table, add the corresponding default chart, then save and close in Numbers.",
        types=list(SHAPES),
    )


def validate(path, kind):
    with Document(path) as d:
        identity(d)
        require(
            not d.opaque
            and not d.lzfse
            and all(r.kind in KINDS for r in d.objects.values())
            and all(k in seed_setup.AUX or k in d.components and k.startswith("Index/") for k in d.source),
            "unrecognized records in chart control",
        )
        result = check.structural(d)
        require(
            not result["pending_recalculation"]
            and not result["stored_formulas"]
            and not result["stored_errors"],
            "unexpected chart control cells",
        )
        b = read.project(d)
        require(
            b["locale"] == "en_US"
            and not b["media"]
            and not b["custom_formats"]
            and len(b["sheets"]) == 1
            and len(b["sheets"][0]["objects"]) == 1,
            "expected one synthetic chart with no other content",
        )
        read.verify_plan(b, demo(kind))
        return dict(type=kind, table=b["sheets"][0]["tables"][0]["name"], code=linked.CODES[kind])


def register(folder, *, check_only=False, destination=None):
    folder = Path(folder)
    dest = linked.DIR if destination is None else Path(destination)
    require(folder.is_dir() and not folder.is_symlink(), "expected local controls directory")
    if not check_only:
        require(
            not dest.exists() and not dest.is_symlink(),
            "control set already exists. Use --check-only to test another set",
        )
        require(not dest.parent.is_symlink(), "linked control folder")
        dest.parent.mkdir(parents=True, mode=0o700, exist_ok=True)
    manifest = {}
    metadata = []
    with TemporaryDirectory(prefix="numbers-charts-", dir=None if check_only else dest.parent) as tmp:
        root = Path(tmp) / "validated"
        root.mkdir(mode=0o700)
        for kind in SHAPES:
            name = kind + ".numbers"
            p = folder / name
            out = root / name
            require(
                p.is_file() and not p.is_symlink() and p.stat().st_size <= 5000000,
                "missing, linked or oversized chart control " + name,
            )
            snapshot.copy_file(p, out)
            digest = snapshot.digest_file(out)
            require(digest == snapshot.digest_file(p), "source changed during copy")
            metadata.append(validate(out, kind))
            manifest[name] = digest
            out.chmod(0o400)
        (root / "manifest.json").write_bytes(dump(manifest))
        (root / "manifest.json").chmod(0o400)
        for kind in SHAPES:
            trial = Path(tmp) / ("Trial-" + kind + ".numbers")
            create.create(demo(kind), trial, _chart_root=root)
            with Document(trial) as d:
                st = check.structural(d)
                require(not st["notes"] and st["tables"] == 1, "chart trial structure needs review")
                read.verify_plan(read.project(d), demo(kind), strict=True)
        if not check_only:
            _publish_folder(root, dest)
    return dict(
        ok=True,
        installed=not check_only,
        controls=metadata,
        trial_builds=len(metadata),
        native_verification="Repeat native editing trials before relying on a new chart set.",
    )
