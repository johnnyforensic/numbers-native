"""Guarded IWA transactions for Numbers. Unknown records are opaque, never schema-normalized."""

from __future__ import annotations

import plistlib
from collections import defaultdict
from pathlib import Path
from uuid import uuid4

from .snapshot import fingerprint
from .util import require
from .wire import Message as M
from .wire import Record, encode_records, field, ref, uvar

PREVIEWS = {"preview" + size + ext for size in ("", "-micro", "-web") for ext in (".jpg", ".png")}


def packed(info, tag, items):
    raw = b"".join(uvar(n) for n in dict.fromkeys(items))
    return info.replace(tag, [raw] if raw else [], 2)


def uuid_pair(b):
    return ref(int.from_bytes(b[:8], "little")) + field(2, int.from_bytes(b[8:], "little"))


def uid():
    return str(uuid4()).upper()


def identity(d):
    p = plistlib.loads(d.read("Metadata/Properties.plist"))
    identifier = d.read("Metadata/DocumentIdentifier").decode("ascii")
    require(
        identifier == p.get("documentUUID") and d.body(2, 11006).sub(2).string(2) == p.get("versionUUID"),
        "inconsistent document identity",
    )
    return p


def add(m, tag, *values):
    return m.replace(tag, m.all(tag) + list(values))


def changed(r, m, refs=None, data=None, oid=None):
    info = r.infos[0]
    if refs is not None:
        info = packed(info, 5, refs)
    if data is not None:
        info = packed(info, 6, data)
    return r.changed(m, oid=oid, info=info)


def record(kind, m, oid, refs=(), version=b"\x01\x00\x05"):
    raw = bytes(m)
    info = packed(M(ref(kind) + field(2, version) + field(3, len(raw))), 5, refs)
    return Record(M(ref(oid) + field(2, info)), (raw,))


class Transaction:
    """Preserve exact bytes of untouched records and verify them before publishing."""

    def __init__(self, d, *, created=False):
        self.d = d
        self.created = created
        self.before = fingerprint(d.path)
        require(
            not d.opaque and not d.lzfse and not any("OperationStorage" in n for n in d.source),
            "opaque history or operation storage: read only",
        )
        self.props = identity(d)
        require(
            not self.props.get("hasUnmaterializedRemoteData")
            and not self.props.get("hasExternalReferenceOrMissingData"),
            "unmaterialized or external resources",
        )
        require(not any(r.body.get(1) for r in d.of_kind(11011)), "collaboration metadata is read only")
        self.meta = d.body(2, 11006)
        self.high = self.meta.get(1)
        require(isinstance(self.high, int) and self.high >= max(d.objects), "unrecognized ID counter")
        self.parts = {p.get(1): p for p in map(M, self.meta.all(3))}
        require(len(self.parts) == len(self.meta.all(3)), "duplicate component")
        self.location = d.location.copy()
        self.changed = {}
        self.new = defaultdict(list)
        self.drop = set()
        self.omit = set(d.source) & PREVIEWS
        self.extras = {}

    def get(self, oid):
        require(oid in self.changed or oid in self.d.objects, f"unknown object {oid}")
        return self.changed.get(oid, self.d.objects.get(oid))

    def body(self, oid, kind=None):
        r = self.get(oid)
        require(kind is None or kind == r.kind, f"unexpected record kind at {oid}")
        return r.body

    def refs(self, oid):
        return self.get(oid).infos[0].packed(5)

    def update(self, oid, m, *, refs=None, data=None):
        require(oid not in self.drop and self.location[oid] not in self.omit, "update of removed object")
        r = self.get(oid)
        if m.raw != r.payloads[0] or refs is not None or data is not None:
            self.changed[oid] = changed(r, m, refs=refs, data=data)
        return oid

    def alloc(self):
        self.high += 1
        require(self.high < 2**63, "ID overflow")
        return self.high

    def insert(self, kind, m, owner, *, proto=None, refs=(), assign_uuid=False, oid=None, data=()):
        oid = oid or self.alloc()
        require(oid not in self.location and oid <= self.high, "unallocated ID")
        if proto is None:
            require(kind in (4009, 4010, 6206) and not data, "prototype required")
            item = record(kind, m, oid, refs)
        else:
            require(
                proto.kind == kind and (len(proto.payloads) == 1 or kind == 5021), "prototype kind mismatch"
            )
            item = changed(proto, m, oid=oid, refs=refs, data=data)
        self.location[oid] = self.location[owner]
        self.changed[oid] = item
        self.new[self.location[owner]].append(oid)
        if assign_uuid:
            (part,) = [k for k in self.parts if self.location.get(k) == self.location[owner]]
            self.parts[part] = add(self.parts[part], 11, ref(oid) + field(2, uuid_pair(uuid4().bytes)))
        return oid

    def drop_view(self):
        require(self.created, "view reset only for synthetic seeds")
        root = self.body(1, 1)
        vid = root.sub(8).rid(5)
        if vid is None:
            return
        require(self.get(vid).kind == 210 and self.parts[vid].string(2) == "ViewState", "unrecognized view")
        self.omit.add(self.location[vid])
        self.parts.pop(vid)
        self.parts[1] = self.parts[1].replace(6, [x for x in self.parts[1].all(6) if M(x).get(1) != vid])
        self.update(
            1, root.within((8,), lambda s: s.replace(5, [])), refs=[i for i in self.refs(1) if i != vid]
        )

    def finalize(self):
        owners = {self.location[k]: k for k in self.parts if k in self.location}
        extra = defaultdict(set)
        for oid, r in self.changed.items():
            path = self.location[oid]
            for info in r.infos:
                for target in info.packed(5):
                    require(
                        target in self.location
                        and target not in self.drop
                        and self.location[target] not in self.omit,
                        "dangling reference",
                    )
                    if self.location[target] != path:
                        p = owners[self.location[target]]
                        extra[owners[path]].add((p, target))
        for k, links in extra.items():
            part = self.parts[k]
            old = {(e.get(1), e.get(2, e.get(1))) for e in map(M, part.all(6))}
            if links - old:
                self.parts[k] = add(
                    part, 6, *(ref(c) + (field(2, t) if c != t else b"") for c, t in sorted(links - old))
                )
        if self.drop:
            for k, part in list(self.parts.items()):
                require(
                    not any(M(s).get(2) in self.drop for s in part.all(6)), "externally referenced object"
                )
                self.parts[k] = part.replace(11, [x for x in part.all(11) if M(x).get(1) not in self.drop])
        p = self.props.copy()
        doc, version = uid(), uid()
        for key in ("documentUUID", "shareUUID", "stableDocumentUUID"):
            if key in p:
                p[key] = doc
        if "privateUUID" in p:
            p["privateUUID"] = uid()
        p["revision"] = "0::" + version
        p["versionUUID"] = version
        self.extras["Metadata/Properties.plist"] = plistlib.dumps(p, fmt=plistlib.FMT_BINARY, sort_keys=False)
        self.extras["Metadata/DocumentIdentifier"] = doc.encode()
        meta = (
            self.meta.put(1, self.high)
            .replace(3, self.parts.values())
            .within((2,), lambda x: x.put(2, version))
        )
        if self.meta.sub(10).get(1) == self.meta.get(1):
            meta = meta.within((10,), lambda x: x.put(1, self.high))
        self.update(2, meta)

    def save(self, dest, verify=None):
        self.finalize()
        d = self.d
        updates = self.extras.copy()
        expected = {}
        touched = {self.location[k] for k in self.changed.keys() | self.drop}
        for path in set(d.components).union(self.new) - self.omit:
            entries = [self.get(r.oid) for r in d.components.get(path, []) if r.oid not in self.drop]
            entries.extend(self.get(i) for i in self.new.get(path, []))
            expected.update((r.oid, r) for r in entries)
            if path in touched:
                updates[path] = encode_records(entries)

        def check(candidate):
            require(candidate.objects.keys() == expected.keys(), "candidate record set changed")
            require(
                all(candidate.objects[i].encode() == v.encode() for i, v in expected.items()), "record drift"
            )
            require(
                all(
                    candidate.read(n) == d.read(n)
                    for n in d.source
                    if n not in updates and n not in self.omit
                ),
                "untouched member drift",
            )
            require(
                all(i in expected for r in expected.values() for q in r.infos for i in q.packed(5)),
                "unresolved reference",
            )
            require(
                identity(candidate)["documentUUID"] != self.props["documentUUID"], "output identity collision"
            )
            if verify:
                verify(candidate)
            require(fingerprint(d.path) == self.before, "source changed during transaction")
            return dict(
                records=len(expected),
                byte_identical_records=sum(
                    i in d.objects and r.encode() == d.objects[i].encode() for i, r in expected.items()
                ),
                new_records=len(expected.keys() - d.objects.keys()),
                removed_records=len(d.objects.keys() - expected.keys()),
                source_sha256=self.before["sha256"],
                sha256=fingerprint(candidate.path)["sha256"],
                path=str(Path(dest).absolute()),
            )

        return d.save(dest, updates, omit=self.omit, validate=check)
