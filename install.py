"""Install only the small discoverable skill. The implementation remains in this lab."""

from __future__ import annotations

import argparse
import os
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory

from numbers_lab.packing import _publish_folder
from numbers_lab.snapshot import digest_file
from numbers_lab.util import dump, load, require

ROOT = Path(__file__).resolve().parent
TEMPLATE = ROOT / "skill" / "numbers-native"
HOME = Path.home() / ".codex" / "skills"
FILES = ("SKILL.md", "agents/openai.yaml")
MARK = ".numbers-native-install.json"


def inputs():
    src = {k: (TEMPLATE / k).read_bytes() for k in FILES}
    require(
        b"\nname: numbers-native\n" in src["SKILL.md"] and b"$numbers-native" in src[FILES[1]],
        "invalid skill metadata",
    )
    require("\n" not in str(ROOT), "install from a conventional path")
    src["lab.txt"] = (str(ROOT) + "\n").encode()
    hashes = {k: sha256(b).hexdigest() for k, b in src.items()}
    src[MARK] = dump({"installer": "numbers-native-1", "files": hashes})
    return src


def install(home=HOME, *, update=False, check=False):
    home = Path(home)
    target = home / "numbers-native"
    src = inputs()
    require(not target.is_symlink(), "refusing a linked target")
    if not check:
        home.mkdir(mode=0o700, parents=True, exist_ok=True)
    status = "verified" if check else "already installed"
    if target.exists():
        require(
            target.is_dir() and not (target / "agents").is_symlink(), "refusing a linked or unrelated target"
        )
        paths = sorted(p.relative_to(target).as_posix() for p in target.rglob("*"))
        require(
            paths == sorted([*src, "agents"])
            and all((target / k).is_file() and not (target / k).is_symlink() for k in src),
            "existing skill has custom contents. Leaving it unchanged",
        )
        marker = load(target / MARK)
        require(
            marker.get("installer") == "numbers-native-1"
            and marker.get("files") == {k: digest_file(target / k) for k in src if k != MARK},
            "local changes in existing skill. Leaving it unchanged",
        )
        changed = [k for k, v in src.items() if v != (target / k).read_bytes()]
        if changed:
            require(
                update and not check, "different managed version. Use --update only for the intended same lab"
            )
            require((target / "lab.txt").read_bytes() == src["lab.txt"], "different lab registered")
            with TemporaryDirectory(dir=home, prefix=".numbers-") as tmp:
                tmp = Path(tmp)
                (tmp / "agents").mkdir()
                for k in changed:
                    (tmp / k).write_bytes(src[k])
                for k in changed:
                    os.replace(tmp / k, target / k)
            status = "updated"
    else:
        require(not check, "skill missing")
        with TemporaryDirectory(dir=home, prefix=".numbers-") as tmp:
            staging = Path(tmp) / "pending"
            (staging / "agents").mkdir(parents=True)
            for k, v in src.items():
                (staging / k).write_bytes(v)
            _publish_folder(staging, target)
        status = "installed"
    require(all((target / k).read_bytes() == v for k, v in src.items()), "installed skill byte mismatch")
    return dict(ok=True, status=status, skill=str(target), lab=str(ROOT), matched_files=len(src))


if __name__ == "__main__":
    os.umask(0o077)
    a = argparse.ArgumentParser(description=__doc__)
    group = a.add_mutually_exclusive_group()
    group.add_argument("--update", action="store_true")
    group.add_argument("--check", action="store_true")
    options = a.parse_args()
    try:
        print(dump(install(**vars(options))).decode(), end="")
    except (OSError, ValueError, TypeError, AttributeError) as exc:
        a.error(str(exc))
