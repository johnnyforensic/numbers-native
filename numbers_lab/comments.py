"""Read local, cell-scoped comment threads without traversing author records."""

from . import read
from .cell_formats import rectangle
from .formulas import address
from .util import require


def thread(doc, root, *, text=False):
    output = []
    seen = set()
    pending = [(root, None, 0)]
    while pending:
        oid, parent, depth = pending.pop()
        require(
            depth < 64 and oid not in seen and len(seen) < 4096,
            "ambiguous or excessively deep comment thread",
        )
        seen.add(oid)
        require(oid in doc.objects and doc.objects[oid].kind == 3056, "unsupported comment storage")
        body = doc.body(oid, 3056)
        require(len(body.all(1)) == 1 and len(body.get(1)) <= 1_000_000, "unsupported comment body")
        children = body.refs(4)
        item = dict(id=oid, reply_to=parent, replies=len(children))
        if text:
            item["text"] = body.string(1)
        output.append(item)
        pending.extend((v, oid, depth + 1) for v in reversed(children))
    return output


def inspect(doc, sheet, table, region=None, *, text=False):
    book = read.project(doc)
    table_data = read.find_table(book, sheet, table)
    targets = None
    if region is not None:
        bounds = table_data["rows"], table_data["columns"]
        targets = set()
        for pos in rectangle(region, bounds):
            targets.add(address(*pos))
            require(len(targets) <= 100_000, "comment range too large")
    threads = []
    count = 0
    size = 0
    for c in table_data["cells"]:
        if targets is not None and c["address"] not in targets:
            continue
        if "comment_id" not in c:
            continue
        messages = thread(doc, c["comment_id"], text=text)
        count += len(messages)
        size += sum(len(item.get("text", "")) for item in messages)
        require(count <= 50_000 and size <= 8_000_000, "comment read budget exceeded. Supply a smaller range")
        threads.append(dict(cell=c["address"], messages=messages))
    return dict(
        sheet=sheet,
        table=table,
        scope="recognized cell comment threads only",
        text_included=text,
        thread_count=len(threads),
        message_count=count,
        threads=threads,
    )
