"""Portable setup, guarded drawing writes and post-save checks."""

from struct import pack
from unittest import TestCase, skipUnless
from zlib import compress, crc32

from numbers_lab import canvas, create, raster, read, relabel, snapshot, util
from numbers_lab.archive import Document
from numbers_lab.wire import FormatError
from tests.test_workbooks import HAVE_SEEDS, ROOT, TempLab, examples, plan, workbook

PNG = examples / "canvas/Pattern.png"
SPEC = examples / "canvas/Objects.json"


def png(w=1, h=1, pixels=b"\0\xcc\x11\x22\xff", other=None):
    def chunk(tag, payload):
        return pack(">I", len(payload)) + tag + payload + pack(">I", crc32(tag + payload))

    head = chunk(b"IHDR", pack(">IIBBBBB", w, h, 8, 6, 0, 0, 0))
    return (
        raster.SIGNATURE
        + head
        + (chunk(*other) if other else b"")
        + chunk(b"IDAT", compress(pixels))
        + chunk(b"IEND", b"")
    )


class Plain(TestCase):
    def test_local_pattern(self):
        v = raster.load(PNG)
        self.assertEqual((v.width, v.height), (240, 120))
        self.assertEqual(v.sha256, util.load(SPEC)["sheets"][0]["objects"][-1]["sha256"])

    def test_rgba_image(self):
        self.assertEqual(raster.inspect(png()).width, 1)

    def test_signature_and_crc(self):
        v = png()
        for q in (v[:-1], b"", b"\xff\xd8\xff", v + b"!", v[:20] + b"\xff" + v[21:], raster.SIGNATURE):
            with self.subTest(q=len(q)), self.assertRaises(FormatError):
                raster.inspect(q)

    def test_raster_bounds(self):
        for v in [
            png(5000),
            png(1, 9000),
            png(4096, 4096),
            png(0),
            png(pixels=b"\0" * 10000),
            png(pixels=b"\xff" * 5),
        ]:
            with self.assertRaises(FormatError):
                raster.inspect(v)

    def test_metadata_and_unknown_chunks(self):
        for tag in (b"iTXt", b"tEXt", b"eXIf", b"fill", b"acTL", b"iCCP", b"IHDR"):
            with self.subTest(tag=tag), self.assertRaises(FormatError):
                raster.inspect(png(other=(tag, b"no")))

    def test_untrusted_links(self):
        spec = dict(kind="text", text="Example", box=[0, 0, 99, 30])
        for x in (
            "https://example.invalid?token",
            "https://a:b@" "example.invalid",
            "file:///private",
            "/tmp/file",
            "https://example.invalid\n",
            "http://example.invalid",
            "javascript:foo",
            "https://example.invalid\\@login",
        ):
            with self.subTest(x=x), self.assertRaises(FormatError):
                canvas.validate(dict(spec, link=x))

    def test_unknown_object_and_style(self):
        for item in [
            dict(kind="movie"),
            dict(kind="image", asset="/tmp/file"),
            dict(kind="text", text="x\ny"),
            dict(kind="rounded", radius=50),
            dict(kind="ellipse", fill="red"),
            dict(kind="ellipse", size=10),
        ]:
            with self.subTest(item), self.assertRaises(FormatError):
                canvas.validate(item | {"box": [0, 0, 50, 30]})

    def test_bound_asset_names(self):
        for items in (["one=abc", "one=x"], ["../b=x"], ["/abc.png"], [".one=x"]):
            with self.assertRaises(FormatError):
                util.bindings(items)


@skipUnless(HAVE_SEEDS, "Requires the private Blank controls")
class Builds(TempLab):
    def test_compile_and_check(self):
        binding = "pattern=" + str(PNG)
        self.assertTrue(self.cli("lint", SPEC, "--asset", binding)["ok"])
        info = self.cli("create", SPEC, self.src, "--asset", binding)
        self.assertEqual(info["objects"], 6)
        self.assertTrue(self.cli("check", self.src, "--spec", SPEC, "--strict")["ok"])
        with Document(self.src) as d:
            b = read.project(d)
            o = b["sheets"][0]["objects"]
            self.assertEqual(o[-1]["embedded_sha256"], snapshot.digest_file(PNG))
            self.assertEqual(o[2]["fill"], "#F9D46B")
            self.assertEqual(o[3]["link"], "https://example.invalid/reference")
            self.assertTrue(o[4]["locked"])
            self.assertEqual(d.read(b["media"][0]["member"]), PNG.read_bytes())
            self.assertNotIn("Pattern.png", b["media"][0]["member"])
            for obj in o:
                self.assertIn(obj["id"], d.body(b["sheets"][0]["id"]).refs(2))

    def test_restricted_scoped_read(self):
        create.create(util.load(SPEC), self.src, assets={"pattern": PNG})
        b = self.cli("read", self.src, "--sheet", "Proof", "--table", "Inputs", "--range", "B2")
        self.assertEqual(b["sheets"][0]["objects"], [])
        self.assertNotIn("media", b)
        self.assertNotIn(b"https://example.invalid", util.dump(b))
        self.assertEqual(len(b["sheets"][0]["tables"][0]["cells"]), 1)

    def test_missing_or_extra_asset(self):
        p = util.load(SPEC)
        for opts in ({}, {"pattern": PNG, "other": PNG}, {"other": PNG}):
            with self.assertRaises(FormatError):
                create.create(p, self.src, assets=opts)
        self.assertFalse(self.src.exists())

    def test_no_implicit_file_or_url(self):
        p = util.load(SPEC)
        p["sheets"][0]["objects"][-1]["asset"] = str(PNG)
        with self.assertRaises(FormatError):
            create.create(p, self.src)
        self.assertFalse(self.src.exists())

    def test_hash_and_aspect(self):
        for changes in ({"sha256": "9" * 64}, {"box": [0, 360, 120, 120]}):
            p = util.load(SPEC)
            p["sheets"][0]["objects"][-1].update(changes)
            with self.assertRaises(FormatError):
                create.create(p, self.src, assets={"pattern": PNG})
        self.assertFalse(self.src.exists())

    def test_symlink(self):
        link = self.base / "linked.png"
        link.symlink_to(PNG)
        with self.assertRaises(FormatError):
            create.create(util.load(SPEC), self.src, assets={"pattern": link})

    def test_reject_overlap(self):
        p = plan("Annotations")
        s = p["sheets"][0]
        for box in ([0, 0, 100, 40], [12, 176, 70, 42]):
            s["objects"][2]["box"] = box
            with self.assertRaisesRegex(FormatError, "overlap"):
                create.create(p, self.src)
        self.assertFalse(self.src.exists())

    def test_plain_label_editor(self):
        info = create.create(plan("Annotations"), self.src)
        o = workbook(self.src)["sheets"][0]["objects"][0]
        spec = dict(
            source_sha256=info["sha256"],
            sheet="Proof",
            id=o["id"],
            story=o["story"],
            expect="Stock on hand",
            text="Updated",
        )
        path = self.base / "request.json"
        path.write_bytes(util.dump(spec))
        r = self.cli("relabel", self.src, path, self.out)
        self.assertEqual(r["byte_identical_records"], r["records"] - 2)
        self.assertEqual(workbook(self.out)["sheets"][0]["objects"][0]["text"], "Updated")
        self.assertEqual(snapshot.fingerprint(self.src)["sha256"], info["sha256"])

    def test_text_preconditions(self):
        info = create.create(plan("Annotations"), self.src)
        objects = workbook(self.src)["sheets"][0]["objects"]
        for i, override in [
            (4, {}),
            (0, {"story": objects[2]["story"]}),
            (0, {"expect": "not old"}),
            (0, {"text": "a\nb"}),
            (0, {"source_sha256": "0" * 64}),
            (0, {"sheet": "bad"}),
        ]:
            o = objects[i]
            spec = dict(
                source_sha256=info["sha256"],
                sheet="Proof",
                id=o["id"],
                story=o["story"],
                expect=o["text"],
                text="Updated",
            )
            with self.subTest(override), self.assertRaises(FormatError):
                relabel.patch(self.src, spec | override, self.out)
        self.assertFalse(self.out.exists())


@skipUnless((ROOT / "research/controls/manifest.jsonl").is_file(), "Native controls are private to the lab")
class Native(TestCase):
    def path(self, k):
        return next((ROOT / "research/controls").glob(str(k) + "-*.numbers"))

    def test_actual_image(self):
        book = workbook(self.path(123))
        self.assertEqual(book["sheets"][0]["objects"][0]["embedded_sha256"], snapshot.digest_file(PNG))

    def test_shapes_and_plainbox(self):
        items = workbook(self.path(121))["sheets"][0]["objects"]
        self.assertEqual(len(items), 3)
        self.assertEqual(items[2]["radius"], 15)
        self.assertEqual(workbook(self.path(122))["sheets"][0]["objects"][0]["text"], "Archive proof")

    def test_strict_reopen(self):
        for k, v, amount in (
            (124, 2.4, 4),
            (125, 2.4, 4),
            (127, 5.4, 4),
            (128, 6.4, 8),
            (135, 6.4, 8),
            (136, 6.4, 8),
        ):
            with self.subTest(k=k):
                p = util.load(SPEC)
                s = p["sheets"][0]
                if k != 124:
                    s["objects"][0]["text"] = (
                        "Materials on hand"
                        if k == 135
                        else "Inventory report"
                        if k == 136
                        else "Inventory in stock"
                    )
                s["tables"][0]["rows"][1][1] = v
                s["tables"][0]["rows"][3][1]["expected"] = amount
                b = workbook(self.path(k))
                self.assertEqual(read.verify_plan(b, p, strict=True)["verified_formulas"], 1)
                self.assertEqual(b["pending_recalculation"], k in (124, 127))

    def test_preservation(self):
        with Document(self.path(125)) as a, Document(self.path(127)) as b:
            changed = [r.kind for k, r in a.objects.items() if r.encode() != b.objects[k].encode()]
            self.assertEqual(sorted(changed), [4011, 6002, 11006])
            for key in a.source:
                if key.startswith("Data/"):
                    self.assertEqual(a.read(key), b.read(key))
