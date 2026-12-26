from __future__ import annotations

import random
from decimal import Decimal
from io import BytesIO
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from zipfile import ZipFile

from numbers_lab import archive, cells, formulas, graph, packing, snapshot, util
from numbers_lab import cell_formats as fmt
from numbers_lab import wire as w
from numbers_lab.wire import FormatError, ref
from numbers_lab.wire import Message as M
from numbers_lab.wire import field as f


class Binary(TestCase):
    def test_varints(self):
        for v in (0, 1, 127, 128, 255, 256, 2**32 - 1, 2**48, 2**64 - 1):
            b = w.uvar(v)
            self.assertEqual((v, len(b)), w.readvar(b))

    def test_bad_varints(self):
        for v in (-1, 2**64, None):
            with self.assertRaises(FormatError):
                w.uvar(v)
        for data in (b"", b"\x80", b"\xff" * 10, b"\xff" * 9 + b"\x02"):
            with self.assertRaises(FormatError):
                w.readvar(data)

    def test_preserve_unknown(self):
        tail = b"\xf8\x06\x81\x00" + f(112, b"\0\xff")
        x = M(f(1, ref(7)) + tail)
        self.assertEqual(x.within((1,), lambda m: m.put(1, 8)).raw, f(1, ref(8)) + tail)

    def test_duplicate_put(self):
        m = M(ref(0) + ref(1))
        with self.assertRaises(FormatError):
            m.put(1, 2)
        self.assertEqual(m.replace(1, [3, 4, 5]).packed(1), [3, 4, 5])

    def test_invalid_wire(self):
        for buf in (b"\0", b"\xff", b"\x09\0", b"\x0c", b"\x0a\x03AB", b"\x0d\x01"):
            with self.assertRaises(FormatError):
                M(buf)

    def test_record_size_updates(self):
        r = graph.record(6004, M(ref(1)), 5, [4, 7])
        new = r.changed(r.body.put(4, "グリッド"))
        (item,) = w.records(w.inflate(w.encode_records([new])))
        self.assertEqual(item.infos[0].get(3), len(item.body.raw))
        self.assertEqual(item.infos[0].packed(5), [4, 7])
        self.assertEqual(item.body.string(4), "グリッド")

    def test_multiple_payload_rejected(self):
        r = graph.record(4009, M(ref(1)), 5)
        x = w.Record(r.header.replace(2, r.header.all(2) * 2), r.payloads * 2)
        with self.assertRaises(FormatError):
            x.changed(M())

    def test_snappy_frames(self):
        rnd = random.Random(7214)
        for size in (1, 2, 5, 59, 60, 61, 128, 255, 256, 257, 2048, 32768, 65538):
            for data in (rnd.randbytes(size), (b"Numbers" + b"\0" * 17) * size):
                for encode in (w.frame, packing.compress_iwa):
                    self.assertEqual(data, w.inflate(encode(data)))

    def test_copy_overlap(self):
        for n in range(4, 180):
            data = b"a" * n
            self.assertEqual(w.inflate_raw(packing.compress_raw(data)), data)

    def test_bad_snappy(self):
        for bad in (
            b"\x04\x01\x00",
            b"\x04\x02\x00\x00",
            b"\x08\x03",
            b"\x02\x00a",
            b"\x02\x04a",
            b"\x01\0bb",
        ):
            with self.assertRaises(FormatError):
                w.inflate_raw(bad)

    def test_limits(self):
        with self.assertRaises(FormatError):
            w.inflate(w.frame(b"a" * 3), 2)
        with self.assertRaises(FormatError):
            packing.compress_raw(bytes(32769))

    def test_invalid_record(self):
        for b in (b"\0", w.uvar(10) + b"x", graph.record(6000, M(ref(9)), 2).encode()[:-1]):
            with self.assertRaises(FormatError):
                list(w.records(b))

    def test_decimal_roundtrips(self):
        for v in (
            "0.000",
            "-0.00",
            "1.105",
            "-0.1234567890123456789012345678901234",
            "1E+100",
            "1E-100",
            "9999999999999999999999999999999999",
        ):
            self.assertEqual(formulas.decimal_value(formulas.num_bytes(v)).as_tuple(), Decimal(v).as_tuple())

    def test_large_decimals(self):
        for v in ("12345678901234567890123456789012345", "1E101", "1E-101", "NaN", "Infinity"):
            with self.assertRaises(ValueError):
                formulas.num_bytes(v)

    def test_row_offsets(self):
        raw = b"\x05" + bytes(11)
        row = cells.packed_row(3, {0: raw, 2: raw, 127: raw})
        self.assertEqual(dict(cells.chunks(row, 128)), {0: raw, 2: raw, 127: raw})
        for broken in (row.put(2, 2), row.put(5, 4), row.put(7, b"\x01\0"), row.put(6, b"")):
            with self.assertRaises(FormatError):
                dict(cells.chunks(broken, 128))

    def test_cell_slots(self):
        bits = {0: b"a" * 16, 1: b"b" * 8, 2: b"c" * 8, 12: b"d" * 4, 19: b"e" * 4}
        data = fmt.pack_cell(b"\x05" + bytes(7), bits)
        self.assertEqual(bits, fmt.unpack(data))
        for raw in (data[1:], data[:-1], data + b"\xff", b"\x05" + bytes(7) + b"\xff" * 4):
            with self.assertRaises(FormatError):
                fmt.unpack(raw)

    def test_calendar(self):
        self.assertEqual(fmt.date_number("2001-01-01"), 0)
        self.assertEqual(fmt.date_number("2000-12-31T23:59:59"), -1)
        for value in ("2100-02-29", "1500-01-01", "2024-02-29Z", "2025-01-01T10:10:10+01:00"):
            with self.assertRaises(FormatError):
                fmt.date_number(value)

    def test_durations(self):
        self.assertEqual(fmt.duration_number(-13.125), -13.125)
        for n in (True, 1.0005, 3600 * 24 * 365 * 110):
            with self.assertRaises(FormatError):
                fmt.duration_number(n)

    def test_formats(self):
        for spec in (
            dict(kind="date", pattern="yyyy-MM-dd"),
            dict(kind="percentage", decimals=1),
            dict(kind="currency", currency="JPY", decimals=0),
            dict(kind="numeral", base=16),
            dict(kind="duration", style="digital", largest="hours", smallest="milliseconds"),
            dict(kind="fraction", accuracy="halves"),
        ):
            self.assertEqual(fmt.encode(fmt.decode(fmt.encode(spec))), fmt.encode(spec))
        self.assertEqual(fmt.decode(ref(9999))["kind"], "unmodeled")

    def test_bad_formats(self):
        for spec in (
            None,
            "wrong",
            dict(kind="percentage", decimals=14),
            dict(kind="currency", currency="ZZZ"),
            dict(kind="numeral", base=1),
            dict(kind="duration", largest="seconds", smallest="weeks"),
            dict(kind="date", pattern="MM no"),
        ):
            with self.assertRaises(FormatError):
                fmt.encode(spec)

    def test_unknown_control_characters(self):
        for text in ("", "A\0", "\ufffc", "\u2029", "\ud800"):
            with self.assertRaises(FormatError):
                cells.literal(text)


class Boundaries(TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)

    def test_malicious_zip_names(self):
        for name in ("../secret", "/unsafe", "Index/../x", "C:x", "x\\foo", "Index//x", "./a", "a\0b"):
            with self.assertRaises(FormatError):
                archive.guard_name(name)

    def test_unicode_duplicate(self):
        for a, b in [("É", "e\u0301"), ("Sheet", "SHEET"), ("a", "a/")]:
            with self.assertRaises(FormatError):
                archive.unique([a, b])

    def test_archive_collisions(self):
        for pair in (("A", "a/b"), ("a/b", "a"), ("Case/a", "case/b")):
            with self.assertRaises(FormatError):
                packing._validate_names(pair)

    def test_rejected_archive(self):
        file = self.root / "Work.numbers"
        with ZipFile(file, "x") as z:
            z.writestr("../p", b"no")
        with self.assertRaises(FormatError):
            archive.Document(file)
        self.assertFalse((self.root / "p").exists())

    def test_non_numbers(self):
        file = self.root / "Work.numbers"
        with ZipFile(file, "x") as z:
            z.writestr("Index/Document.iwa", w.encode_records([graph.record(42, M(), 1)]))
        with self.assertRaises(FormatError):
            archive.Document(file)

    def test_duplicate_id(self):
        file = self.root / "Work.numbers"
        with ZipFile(file, "x") as z:
            z.writestr("Index/Document.iwa", w.encode_records([graph.record(1, M(), 1)] * 2))
        with self.assertRaises(FormatError):
            archive.Document(file)

    def test_nested_index_duplicate(self):
        file = self.root / "Work.numbers"
        buf = BytesIO()
        with ZipFile(buf, "w") as z:
            z.writestr("Index/Document.iwa", b"")
        with ZipFile(file, "x") as z:
            z.writestr("Index/Document.iwa", b"")
            z.writestr("Index.zip", buf.getvalue())
        with self.assertRaises(FormatError):
            archive.Document(file)

    def test_linked_input_rejected(self):
        f = self.root / "Workbook.numbers"
        f.write_bytes(b"abc")
        link = self.root / "link.numbers"
        link.symlink_to(f)
        for fn in (archive.Document, snapshot.fingerprint, util.load):
            with self.assertRaises(FormatError):
                fn(link)

    def test_symlink_package(self):
        root = self.root / "abc.numbers"
        root.mkdir()
        (root / "link").symlink_to(self.root)
        with self.assertRaises(FormatError):
            snapshot.fingerprint(root)
        with self.assertRaises(FormatError):
            archive.Document(root)

    def test_private_snapshot(self):
        src = self.root / "Sample.numbers"
        src.mkdir()
        (src / ".metadata").write_bytes(b"private")
        out = self.root / "sealed"
        snapshot.snapshot(src, out)
        self.assertTrue(snapshot.snapshot(src, out, verify=True)["verified"])
        (out / "source.numbers/.metadata").write_bytes(b"changed")
        with self.assertRaises(FormatError):
            snapshot.snapshot(src, out, verify=True)
        self.assertEqual((src / ".metadata").read_bytes(), b"private")

    def test_modified_manifest(self):
        src = self.root / "Sample.numbers"
        src.write_bytes(b"A")
        out = self.root / "sealed"
        snapshot.snapshot(src, out)
        (out / "manifest.json").write_bytes(b"{}")
        with self.assertRaises(FormatError):
            snapshot.snapshot(src, out, verify=True)

    def test_json_guards(self):
        path = self.root / "input.json"
        for data in ('{"a":1,"a":2}', "[NaN]", "[-Infinity]", "[1e309]"):
            path.write_text(data)
            with self.assertRaises(FormatError):
                util.load(path)

    def test_destination_race(self):
        dst = self.root / "new.numbers"
        with self.assertRaises(FileExistsError):
            with archive.fresh_output(dst) as temp:
                temp.write_bytes(b"staged")
                dst.write_bytes(b"concurrent")
        self.assertEqual(dst.read_bytes(), b"concurrent")

    def test_destination_inside_package(self):
        package = self.root / "real.numbers"
        package.mkdir()
        with self.assertRaises(FormatError):
            archive.write_new(package / "nested.numbers", b"x")
        with self.assertRaises(FormatError):
            snapshot.snapshot(package, package / "copy")

    def test_fail_closed(self):
        dst = self.root / "new.numbers"
        with self.assertRaises(RuntimeError):
            with archive.fresh_output(dst) as tmp:
                tmp.write_bytes(b"candidate")
                raise RuntimeError()
        self.assertFalse(dst.exists())
