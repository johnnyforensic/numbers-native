"""Guarded replacement of a single plain, unlocked canvas label."""

from . import check, read
from .archive import Document
from .calculation import one
from .graph import Transaction
from .snapshot import fingerprint
from .util import fields, num, require, string


def patch(source, spec, dest):
    keys = {"source_sha256", "sheet", "id", "story", "expect", "text"}
    fields(spec, keys, keys)
    for n in ("text", "expect"):
        require("\t" not in string(spec[n], limit=2048), "plain text only")
    require(spec["text"] != spec["expect"], "unchanged text")
    before = fingerprint(source)
    require(before["sha256"] == spec["source_sha256"], "source fingerprint mismatch")
    oid = num(spec["id"], 1, 2**63 - 1, integer=True)
    story = num(spec["story"], 1, 2**63 - 1, integer=True)
    with Document(source) as d:
        tx = Transaction(d)
        require(tx.before == before, "source changed during opening")
        check.structural(d)
        book = read.project(d, hashes=True)
        sheet = one((s for s in book["sheets"] if s.get("name") == string(spec["sheet"])), "sheet")
        shape = one((item for item in sheet["objects"] if item["id"] == oid), "object on that sheet")
        require(
            not sheet.get("hidden")
            and not shape.get("locked")
            and shape.get("story") == story
            and shape.get("text") == spec["expect"]
            and not shape.get("comment_id"),
            "ineligible object or text mismatch",
        )
        body = tx.body(oid, 2011)
        require(
            body.rid(2) == story == body.rid(4) and not body.rid(3) and body.sub(1, 1).rid(2) == sheet["id"],
            "requires a standalone text shape",
        )
        refs = [r.oid for r in d.objects.values() if any(story in q.packed(5) for q in r.infos)]
        require(refs == [oid], "shared text is read-only")
        content = tx.body(story, 2001)
        runs = {5, 6, 7, 14, 19, 24, 28}
        require(
            all(x.n in runs | {2, 3, 10} for x in content.fields)
            and len(content.all(3)) == 1
            and content.get(10) == 1
            and content.rid(2) == tx.body(1, 1).rid(4)
            and all(
                not content.get(n)
                or len(content.all(n)) == 1
                and len(content.sub(n).all(1)) == 1
                and content.sub(n, 1).get(1) == 0
                and all(x.n == 1 for x in content.sub(n).fields)
                for n in runs
            ),
            "only an unannotated single paragraph with uniform style is editable",
        )
        tx.update(story, content.put(3, spec["text"]))
        shape["text"] = spec["text"]

        def validate(candidate):
            check.structural(candidate)
            require(read.project(candidate, hashes=True) == book, "unexpected changes outside shape text")

        info = tx.save(dest, validate)
        return dict(
            info,
            edited_object=oid,
            edited_story=story,
            native_verified=False,
            next_check="Review the new text, wrapping, clipping and links on a disposable copy in Numbers.",
        )
