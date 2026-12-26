"""The reusable package has an explicit allowlist and no captured documents."""

from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from zipfile import ZipFile

import release
from numbers_lab.wire import FormatError


class SourceRelease(TestCase):
    def test_allowlist(self):
        files = release.names()
        self.assertIn("licenses/numbers-parser.rst", files)
        self.assertIn("skill/numbers-native/SKILL.md", files)
        self.assertIn("examples/pivots/Records.json", files)
        self.assertIn("numbers_lab/trials.json", files)
        self.assertTrue({"LICENSE", "NOTICE.md", "TESTED.md"} <= set(files))
        self.assertTrue({
            "V1.1.md",
            "examples/Signals.json",
            "examples/SignalsAfter.json",
            "examples/expect/Signals.json",
            "examples/expect/SignalsAfter.json",
            "examples/expect/SignalsPrint.json",
            "examples/series.py",
        } <= set(files))
        self.assertEqual(
            {n for n in files if n.endswith(".png")},
            {"examples/canvas/Pattern.png", "docs/images/production-costs.png"},
        )
        self.assertFalse(
            any(
                set(Path(n).parts)
                & {"native", "private", "evidence", "scratch", "research", "__pycache__", ".git"}
                for n in files
            )
        )
        self.assertFalse(
            any(n.endswith((".numbers", ".pdf", ".xlsx", ".pyc", ".iwa", ".whl")) for n in files)
        )

    def test_sources_complete(self):
        files = release.names()
        for directory in ("numbers_lab", "tests"):
            for path in (release.ROOT / directory).glob("*.py"):
                self.assertIn(path.relative_to(release.ROOT).as_posix(), files)

    def test_pack_and_verify(self):
        with TemporaryDirectory() as folder:
            dest = Path(folder) / "Source.zip"
            first = release.prepare(dest)
            self.assertTrue(first["ok"])
            self.assertGreater(first["local_links"], 20)
            self.assertEqual(first, release.prepare(dest, check=True))
            with ZipFile(dest) as doc:
                self.assertEqual(len(doc.infolist()), len(release.names()) + 1)
                self.assertIn(release.BASE + "/SHA256SUMS", doc.namelist())
            with self.assertRaises(FileExistsError):
                release.prepare(dest)
            self.assertEqual(release.prepare()["sha256"], first["sha256"])

    def test_detect_extra_or_changed_member(self):
        original = {"a.txt": b"test"}
        with self.assertRaises(FormatError):
            release.verify(release.archive({**original, "extra.txt": b"more"}), original)
        with self.assertRaises(FormatError):
            release.verify(release.archive({"a.txt": b"rest"}), original)

    def test_private_link_rejected(self):
        with self.assertRaises(FormatError):
            release.verify_links({"README.md": b"[log](private/PROGRESS.md)"})
        with self.assertRaises(FormatError):
            release.verify_links({"Guide.html": b'<a href="file:///tmp/Example">link</a>'})
