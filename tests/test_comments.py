"""Thread shape, opt-in message bodies and absence of author traversal."""

from types import SimpleNamespace
from unittest import TestCase, skipUnless

from numbers_lab import comments, read
from numbers_lab.archive import Document
from numbers_lab.wire import FormatError, field, ref
from numbers_lab.wire import Message as M
from tests.test_workbooks import ROOT, TempLab


class Mock:
    def __init__(self):
        self.objects = {1: SimpleNamespace(kind=3056), 2: SimpleNamespace(kind=3056)}
        self.parts = {
            1: M(field(1, "question") + field(3, ref(3)) + field(4, ref(2))),
            2: M(field(1, "answer") + field(3, ref(3))),
        }

    def body(self, oid, kind):
        if oid == 3:
            raise AssertionError("author access")
        return self.parts[oid]


class Threads(TestCase):
    def test_default_redacted(self):
        result = comments.thread(Mock(), 1)
        self.assertEqual(result, [dict(id=1, reply_to=None, replies=1), dict(id=2, reply_to=1, replies=0)])

    def test_explicit_text(self):
        self.assertEqual([x["text"] for x in comments.thread(Mock(), 1, text=True)], ["question", "answer"])

    def test_no_loop(self):
        d = Mock()
        d.parts[2] = d.parts[2].put(4, ref(1))
        with self.assertRaises(FormatError):
            comments.thread(d, 1)

    def test_unknown_storage(self):
        d = Mock()
        d.objects[2].kind = 6001
        with self.assertRaises(FormatError):
            comments.thread(d, 1)


FILE = ROOT / "research/references/test-comments.numbers"


@skipUnless(FILE.is_file(), "Public read-only research fixture unavailable")
class PublicRead(TempLab):
    def args(self):
        with Document(FILE) as doc:
            sheet = read.project(doc)["sheets"][0]
            return ["comments", FILE, "--sheet", sheet["name"], "--table", sheet["tables"][0]["name"]]

    def test_counts_and_range(self):
        summary = self.cli(*self.args())
        self.assertEqual((summary["thread_count"], summary["message_count"]), (4, 8))
        self.assertFalse(summary["text_included"])
        self.assertFalse(any("text" in m for t in summary["threads"] for m in t["messages"]))
        self.assertEqual(self.cli(*self.args(), "--range", "C2:C3")["message_count"], 0)
        one = self.cli(*self.args(), "--range", "A1", "--text")
        self.assertEqual((one["thread_count"], one["message_count"]), (1, 3))
        self.assertTrue(
            all(set(m) == {"id", "text", "reply_to", "replies"} for m in one["threads"][0]["messages"])
        )

    def test_other_fixtures(self):
        from research.public_fixtures import verify

        items = verify()["results"]
        self.assertEqual(len(items), 10)
        self.assertEqual(sum(v["cells"] for v in items.values()), 1108)
        self.assertEqual(sum(v["formulas"] for v in items.values()), 411)
        self.assertEqual(sum(v["opaque_formulas"] for v in items.values()), 44)
