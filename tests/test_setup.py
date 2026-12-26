import sys
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase, skipUnless

import install
from numbers_lab import create, seed_setup
from numbers_lab.wire import FormatError


class Setup(TestCase):
    def setUp(self):
        t = TemporaryDirectory()
        self.addCleanup(t.cleanup)
        self.base = Path(t.name)

    @skipUnless(sys.platform == "darwin", "Exclusive skill publication uses macOS")
    def test_fresh_and_verify(self):
        r = install.install(self.base)
        self.assertEqual(r["status"], "installed")
        self.assertEqual(install.install(self.base, check=True)["status"], "verified")
        self.assertEqual(install.install(self.base)["status"], "already installed")
        entry = self.base / "numbers-native/SKILL.md"
        entry.write_text("Custom")
        with self.assertRaises(FormatError):
            install.install(self.base, update=True)
        self.assertEqual(entry.read_text(), "Custom")

    def test_existing_folder(self):
        root = self.base / "numbers-native"
        root.mkdir()
        (root / "Important").write_text("Preserve")
        with self.assertRaises(FormatError):
            install.install(self.base, update=True)
        self.assertEqual((root / "Important").read_text(), "Preserve")

    def test_existing_link(self):
        (self.base / "numbers-native").symlink_to(self.base, target_is_directory=True)
        with self.assertRaises(FormatError):
            install.install(self.base, update=True)

    def test_missing_seeds(self):
        with self.assertRaises(FileNotFoundError):
            seed_setup.register(self.base, check_only=True)

    @skipUnless((create.SEED_DIR / "manifest.json").is_file(), "Local controls required")
    def test_invalid_seed_identity(self):
        with self.assertRaises(FormatError):
            seed_setup.validate_control(create.SEED_DIR / "tables-01.numbers", 2)

    @skipUnless(
        (create.SEED_DIR / "manifest.json").is_file() and sys.platform == "darwin", "Local controls needed"
    )
    def test_all_seeds(self):
        target = self.base / "new"
        r = seed_setup.register(create.SEED_DIR, destination=target)
        self.assertEqual(r["trial_builds"], 10)
        self.assertTrue(r["installed"])
        with self.assertRaises(FormatError):
            seed_setup.register(create.SEED_DIR, destination=target)
        for i in range(1, 11):
            with create.seed(i, target):
                pass

    def test_one_control_local_files_only(self):
        from numbers_lab.util import load

        plan = load(Path(__file__).parents[1] / "examples/Timber.json")
        seed = self.base / "control.numbers"
        with seed.open("wb") as f:
            f.truncate(5_000_001)
        link = self.base / "linked.numbers"
        link.symlink_to(seed)
        for source in (seed, link, self.base, self.base / "missing.numbers"):
            with self.subTest(source=source), self.assertRaises(FormatError):
                with seed_setup.for_plan(source, plan):
                    self.fail("unexpected control")

    @skipUnless((create.SEED_DIR / "manifest.json").is_file(), "Local controls required")
    def test_one_control_rejects_wrong_count(self):
        from numbers_lab.util import load

        plan = load(Path(__file__).parents[1] / "examples/Timber.json")
        with self.assertRaisesRegex(FormatError, "wrong synthetic structure"):
            with seed_setup.for_plan(create.SEED_DIR / "tables-02.numbers", plan):
                self.fail("incorrect table count")

    @skipUnless((create.SEED_DIR / "manifest.json").is_file(), "Local controls required")
    def test_one_control_without_registration(self):
        from unittest.mock import patch
        from numbers_lab import __main__ as cli, snapshot

        source = create.SEED_DIR / "tables-01.numbers"
        digest = snapshot.digest_file(source)
        target = self.base / "output.numbers"
        plan = Path(__file__).parents[1] / "examples/Timber.json"
        missing = self.base / "unregistered"
        with patch.object(create, "SEED_DIR", missing):
            def run(*args):
                return cli.run(cli.parser().parse_args(list(map(str, args))))
            lint = run("lint", plan, "--programs", "--control", source)
            self.assertEqual(lint["function_calls"], {"SUM": 1})
            self.assertTrue(run("create", plan, target, "--control", source)["created"])
            results = run("check", target, "--strict", "--spec", plan)
            self.assertEqual(results["plan"]["verified_cells"], 8)
            self.assertFalse(missing.exists())
            self.assertEqual(digest, snapshot.digest_file(source))
