"""Numbers v5 expression compiler. No evaluation, network, scripting or external lookup.

The postfix primitives and sparse dependency records extend the earlier local
Pages measurements. A requested formula carries an independent prediction.
Numbers itself calculates with the workbook's references-to-dirty on opening.
"""

from __future__ import annotations

import re
import struct
import unicodedata
from dataclasses import dataclass
from decimal import Decimal
from hashlib import sha256
from uuid import UUID

from . import composed
from . import functionspec as spec
from .functionmap import FUNCTION_MAP
from .reference import HELP, IDS
from .util import require
from .wire import FormatError, ref
from .wire import Message as M
from .wire import field as f


def address(row, col):
    require(0 <= row < 1_000_000 and 0 <= col < 1024, "invalid Numbers cell coordinates")
    n = col + 1
    name = ""
    while n:
        n, i = divmod(n - 1, 26)
        name = chr(65 + i) + name
    return name + str(row + 1)


CELL = re.compile(r"(\$?)([A-Za-z]{1,3})(\$?)([1-9][0-9]{0,6})")


def parse_address(s):
    q = CELL.fullmatch(s) if isinstance(s, str) else None
    require(q and not (q[1] or q[3]), "expected an unanchored cell such as B2")
    col = 0
    for ch in q[2].upper():
        col = col * 26 + ord(ch) - 64
    pos = int(q[4]) - 1, col - 1
    address(*pos)
    return pos


def parse_range(s):
    require(isinstance(s, str) and s.count(":") == 1, "use a simple A1:B2 range")
    a, b = map(parse_address, s.split(":"))
    require(a[0] <= b[0] and a[1] <= b[1], "use a top-left to bottom-right range")
    return *a, *b


def num_bytes(v):
    d = Decimal(str(v))
    require(d.is_finite() and d.copy_abs() <= Decimal("1E100"), "unsupported decimal")
    sign, digits, exp = d.as_tuple()
    require(-100 <= exp <= 100 and len(digits) <= 34, "use at most 34 digits and exponent -100 to 100")
    coef = int("".join(str(x) for x in digits))
    return ((sign << 127) | ((exp + 6176) << 113) | coef).to_bytes(16, "little")


def decimal_value(raw):
    require(len(raw) == 16, "invalid decimal width")
    n = int.from_bytes(raw, "little")
    c = n & ((1 << 113) - 1)
    e = ((n >> 113) & 16383) - 6176
    require(e <= 6111 and c < 10**34, "special or noncanonical decimal")
    return Decimal((n >> 127, tuple(map(int, str(c))), e))


def signed(n):
    return n - (1 << 64) if n >> 63 else n


MASK = (1 << 64) - 1


def cf_uuid(uid):
    return b"".join(f(i, n) for i, n in enumerate(struct.unpack("<4I", UUID(uid).bytes), 2))


def from_cf(m):
    return str(UUID(bytes=struct.pack("<4I", *(m.get(i) for i in range(2, 6))))).upper()


def from_pair(m):
    return str(UUID(bytes=struct.pack("<QQ", m.get(1), m.get(2)))).upper()


def norm(x):
    return unicodedata.normalize("NFC", x).casefold()


def seq(a, b):
    return tuple(range(a, b + 1))


ARITY = {}
for names, counts in (
    (
        "ABS CLEAN COUNTBLANK DAY EXP INT ISBLANK ISERROR ISNUMBER ISTEXT LEN LOWER MONTH NOT PROPER SIGN SQRT TRIM UPPER VALUE YEAR",
        (1,),
    ),
    ("CEILING COUNTIF DAYS EXACT FLOOR IFERROR MOD POWER ROUND ROUNDDOWN ROUNDUP", (2,)),
    ("DATE IF MID MATCH", (3,)),
    ("FIND INDEX SUMIF AVERAGEIF", (2, 3)),
    ("LEFT RIGHT TRUNC", (1, 2)),
    ("SUBSTITUTE", (3, 4)),
    ("VLOOKUP", (4,)),
    ("AVERAGE COUNT COUNTA MAX MEDIAN MIN PRODUCT STDEV STDEVP SUM SUMPRODUCT", seq(1, 32)),
    ("AND OR CONCATENATE", seq(2, 32)),
    ("COUNTIFS", tuple(range(2, 31, 2))),
    ("SUMIFS AVERAGEIFS", tuple(range(3, 32, 2))),
):
    for name in names.split():
        ARITY[name] = counts
# Each of these has an independent native result in the 95-case control.
BASE_FUNCTIONS = frozenset(
    "ABS AND AVERAGE AVERAGEIF AVERAGEIFS CEILING CLEAN CONCATENATE COUNT COUNTA COUNTBLANK COUNTIF COUNTIFS DATE DAY DAYS EXACT EXP FIND FLOOR IF IFERROR INDEX INT ISBLANK ISERROR ISNUMBER ISTEXT LEFT LEN LOWER MATCH MAX MEDIAN MID MIN MOD MONTH NOT OR POWER PRODUCT PROPER RIGHT ROUND ROUNDDOWN ROUNDUP SIGN SQRT STDEV STDEVP SUBSTITUTE SUM SUMIF SUMIFS SUMPRODUCT TRIM TRUNC UPPER VALUE VLOOKUP YEAR".split()
)
PROVEN = BASE_FUNCTIONS | spec.LIVE | composed.LIVE
ARITY.update({k: composed.DECLARED[k] for k in composed.LIVE})
ARITY.update({k: spec.ADDITIONAL[k] for k in spec.LIVE})
OPS = {"+": 1, "-": 2, "*": 3, "/": 4, "^": 5, "&": 6, ">": 7, ">=": 8, "<": 9, "<=": 10, "=": 11, "<>": 12}
REV = {v: k for k, v in OPS.items()}
PREC = {k: 1 for k in (">", ">=", "<", "<=", "=", "<>")} | {"&": 2, "+": 3, "-": 3, "*": 4, "/": 4, "^": 5}
LITERAL = r"(?:0|[1-9][0-9]{0,14})(?:\.[0-9]{1,15})?"
PART = r"(?:'(?:[^'\r\n]|'')+'|[^\W\d][\w .]*?)::"
LEX = re.compile(
    r"\s*("
    + PART
    + r"|\$?[A-Za-z]{1,3}\$?[1-9][0-9]{0,6}(?![A-Za-z0-9.(])|"
    + LITERAL
    + r'|[A-Za-z][A-Za-z0-9_.]*|\$[A-Za-z]{1,3}|\$[1-9][0-9]{0,6}|\[\[[^\]\r\n]+\]\]|\[[^\]\r\n]+\]|"(?:[^"\x00-\x1f]|"")*"|<>|<=|>=|[-+*/^%&:<>=,()])'
)


def show_name(s):
    return s if re.fullmatch(r"[^\W\d][\w .]*", s) else "'" + s.replace("'", "''") + "'"


def qualified(t):
    return show_name(t.sheet) + "::" + show_name(t.name) + "::"


COLUMN = re.compile(r"(\$?)([A-Za-z]{1,3})")
ROW = re.compile(r"(\$?)([1-9][0-9]{0,6})")


def axis_name(i, n, fixed):
    return "$" * fixed + (str(n + 1) if i == 0 else address(0, n)[:-1])


def axis_span(t, i, first, last, fixed):
    """Promote a native span to its current body bounds only for validation."""
    if i == 1:
        a, b = (t.hr, first), (t.rows - t.fr - 1, last)
    else:
        a, b = (first, t.hc), (last, t.cols - 1)
    t.bound(a)
    t.bound(b)
    require(first <= last, "use ordered whole-axis references")
    require(i == 1 or first == last, "multi-row spans are read-only")
    locks = (fixed, 0) if i == 0 else (0, fixed)
    return Node("row" if i == 0 else "column", (t, a, locks, b, locks))


def anchored(pos, locks):
    r, c = pos
    name = address(r, c)[: -len(str(r + 1))]
    return "$" * locks[1] + name + "$" * locks[0] + str(r + 1)


@dataclass(frozen=True)
class Context:
    uid: str
    sheet: str
    name: str
    rows: int
    cols: int
    hr: int = 1
    hc: int = 0
    fr: int = 0
    labels: tuple = ()

    def bound(self, pos):
        require(
            0 <= pos[0] < self.rows and 0 <= pos[1] < self.cols,
            f"reference outside {self.sheet}::{self.name} ({self.rows} x {self.cols})",
        )


def resolve(host, tables, scope):
    if not scope:
        return host
    matches = [
        t
        for t in tables
        if norm(t.name) == norm(scope[-1]) and (len(scope) == 1 or norm(t.sheet) == norm(scope[0]))
    ]
    if len(scope) == 1:
        local = [t for t in matches if norm(t.sheet) == norm(host.sheet)]
        if local:
            matches = local
    require(len(matches) == 1, "missing or ambiguous sheet/table qualifier. Use Sheet::Table::A1")
    return matches[0]


@dataclass(frozen=True)
class Node:
    tag: str
    v: object
    args: tuple = ()

    def walk(self):
        yield self
        for child in self.args:
            yield from child.walk()

    def display(self, host):
        tag, v = self.tag, self.v
        if tag in ("column", "row"):
            t, a, locks, b, _ = v
            i = int(tag == "column")
            label = qualified(t) if t.uid != host.uid or i == 0 else ""
            label += axis_name(i, a[i], locks[i])
            if b[i] != a[i]:
                label += ":" + axis_name(i, b[i], locks[i])
            return label
        if tag == "ref":
            target, p, locks, q, end = v
            label = qualified(target) if target.uid != host.uid else ""
            label += anchored(p, locks)
            if q is not None:
                label += ":" + anchored(q, end)
            return label
        if tag == "number":
            return format(v, "f")
        if tag == "text":
            return '"' + v.replace('"', '""') + '"'
        if tag == "bool":
            return "TRUE" if v else "FALSE"
        args = [x.display(host) for x in self.args]
        if tag == "call":
            return v + "(" + ",".join(args) + ")"
        if tag == "group":
            return "(" + args[0] + ")"
        if tag == "neg":
            return "-" + args[0]
        if tag == "pct":
            return args[0] + "%"
        return v.join(args)

    def coordinates(self):
        for n in self.walk():
            if n.tag not in ("ref", "column", "row"):
                continue
            t, a, _, b, _ = n.v
            if b is None:
                yield t.uid, a
            else:
                require((b[0] - a[0] + 1) * (b[1] - a[1] + 1) <= 100_000, "range expansion limit")
                for r in range(a[0], b[0] + 1):
                    for c in range(a[1], b[1] + 1):
                        yield t.uid, (r, c)


def parse(source, host, tables):
    require(
        type(source) is str and source.startswith("=") and 1 < len(source) <= 1500,
        "use = followed by a bounded expression",
    )
    s = source[1:].strip()
    stream = []
    i = 0
    while i < len(s):
        m = LEX.match(s, i)
        require(
            m is not None and len(stream) < 180,
            f"unsupported syntax at character {i + 2}. Use English functions, . decimals, , separators and :: references",
        )
        stream.append(m[1])
        i = m.end()
    tokens = iter(stream)
    current = next(tokens, None)

    def take(expected=None):
        nonlocal current
        require(
            current and (expected is None or current == expected),
            "missing or unexpected formula operand or delimiter",
        )
        old = current
        current = next(tokens, None)
        return old

    def point(text, target):
        q = CELL.fullmatch(text)
        require(q, "use an A1 cell or a single bracketed header name")
        p = parse_address(q[2] + q[4])
        target.bound(p)
        return p, (int(bool(q[3])), int(bool(q[1])))

    def expr(prec=1, depth=0):
        require(depth <= 32, "formula nesting limit")
        v = take()
        if v == "(":
            left = Node("group", None, (expr(1, depth + 1),))
            take(")")
        elif v == "-":
            left = Node("neg", None, (expr(6, depth + 1),))
        elif current == "(" and re.fullmatch("[A-Za-z][A-Za-z0-9_.]*", v):
            name = v.upper()
            require(name in HELP, f"{name} is not in the Apple function catalog")
            require(name in ARITY and name in IDS, f"{name} is manual-only. See {HELP[name]}")
            take("(")
            args = [] if current == ")" else [expr(1, depth + 1)]
            while current == ",":
                take(",")
                args.append(expr(1, depth + 1))
            take(")")
            require(len(args) in ARITY[name], f"unsupported argument count for {name}")
            spec.check_call(name, args)
            left = Node("call", name, tuple(args))
        elif re.fullmatch(LITERAL, v):
            require(len(v.replace(".", "").lstrip("0")) <= 15, "at most 15 significant digits in constants")
            left = Node("number", Decimal(v))
        elif v.startswith('"'):
            left = Node("text", v[1:-1].replace('""', '"'))
        elif v.upper() in ("TRUE", "FALSE"):
            left = Node("bool", v.upper() == "TRUE")
        else:
            scope = []
            while v.endswith("::"):
                label = v[:-2]
                if label.startswith("'"):
                    label = label[1:-1].replace("''", "'")
                scope.append(label)
                require(len(scope) <= 2, "external workbook references are unsupported")
                v = take()
            t = resolve(host, tables, scope)
            if v.startswith("[["):
                matches = [
                    i for i, x in enumerate(t.labels) if isinstance(x, str) and norm(x) == norm(v[2:-2])
                ]
                require(len(matches) == 1 and t.hr, "use one unambiguous column header")
                left = axis_span(t, 1, matches[0], matches[0], 1)
            elif COLUMN.fullmatch(v) or scope and ROW.fullmatch(v):
                i = 1 if COLUMN.fullmatch(v) else 0
                pattern = COLUMN if i else ROW

                def axis_number(token):
                    m = pattern.fullmatch(token)
                    require(m, "invalid reference endpoint")
                    value = parse_address(m[2] + "1")[1] if i == 1 else int(m[2]) - 1
                    return value, int(bool(m[1]))

                first, fixed = axis_number(v)
                last = first
                if current == ":":
                    take(":")
                    last, other = axis_number(take())
                    require(
                        last > first and other == fixed, "use increasing whole axes with matching anchors"
                    )
                left = axis_span(t, i, first, last, fixed)
            elif v.startswith("["):
                matches = [
                    i for i, x in enumerate(t.labels) if isinstance(x, str) and norm(x) == norm(v[1:-1])
                ]
                require(
                    len(matches) == 1 and t.hr and t.rows - t.fr - t.hr >= 2,
                    "use a unique named body column with at least two rows",
                )
                a = (t.hr, matches[0])
                b = (t.rows - 1 - t.fr, matches[0])
                locks = end = (1, 1)
                left = Node("ref", (t, a, locks, b, end))
            else:
                a, locks = point(v, t)
                b = end = None
                if current == ":":
                    take(":")
                    b, end = point(take(), t)
                    require(
                        all(x <= y for x, y in zip(a, b)) and a != b,
                        "use an ordered two-cell or larger range",
                    )
                    require(
                        locks == end
                        or locks in ((0, 1), (1, 0))
                        and locks == end[::-1]
                        and all(x < y for x, y in zip(a, b)),
                        "unsupported endpoint locks. Use matching anchors or opposing mixed locks on a rectangle",
                    )
                left = Node("ref", (t, a, locks, b, end))
        if current == "%":
            take("%")
            left = Node("pct", None, (left,))
        while current in PREC and PREC[current] >= prec:
            op = take()
            if op == "^":
                require(
                    left.tag != "neg" and not (left.tag == "binary" and left.v == "^"),
                    "group chained or signed powers",
                )
            if PREC[op] == 1:
                require(left.tag != "binary" or PREC[left.v] != 1, "group comparisons explicitly")
            right = expr(PREC[op] + 1, depth + 1)
            left = Node("binary", op, (left, right))
        return left

    tree = expr()
    require(current is None, "trailing formula text")
    require(sum(1 for _ in tree.walk()) <= 120, "formula too complex")
    scalar_shape(tree)
    return tree


def scalar_shape(tree):
    # This compiler handles scalar results. Reject expressions that could directly spill a range.
    def inspect(n, allow=False, container=None, slot=None):
        if n.tag in ("ref", "row", "column"):
            require(allow or n.v[3] is None, "a range here could spill. Use an explicit scalar aggregate")
        elif n.tag == "call":
            if composed.inspect(n, inspect, container, slot):
                return
            for i, x in enumerate(n.args):
                raw = x
                while raw.tag == "group":
                    raw = raw.args[0]
                if raw.tag in ("row", "column"):
                    require(
                        n.v in spec.SPAN_CALLS,
                        n.v + " can interpret headers differently. Use a bounded A1:B2 range",
                    )
                inspect(x, spec.allow_range(n.v, len(n.args), i), n.v, i)
            if n.v == "INDEX":
                _, a, _, b, _ = n.args[0].v
                if len(n.args) == 2:
                    require(a[1] == b[1], "select a column in a two-dimensional INDEX")
                for i, value in enumerate(n.args[1:]):
                    if value.tag == "number":
                        require(
                            1 <= value.v <= b[i] - a[i] + 1 and int(value.v) == value.v,
                            "invalid or spilling INDEX",
                        )
                    else:
                        require(
                            value.tag == "call" and value.v in ("MATCH", "XMATCH"),
                            "use a fixed positive INDEX or a match function",
                        )
        elif n.tag == "group":
            inspect(n.args[0], allow)
        else:
            for x in n.args:
                inspect(x)

    inspect(tree)


def span_token(tag, v, host, pos):
    t, a, locks, b, end = v
    extra = b"" if host.uid == t.uid else f(28, f(1, cf_uuid(t.uid)))
    i = int(tag == "column")
    locked = locks[i]
    x = a[i] - (0 if locked else pos[i])
    y = b[i] - (0 if locked else pos[i])
    if x == y:
        return ref(36) + f(27 - i, ref((x << 1) ^ (x >> 63)) + f(2, locked)) + extra
    require(i == 1, "multi-row span")
    interval = ref(x & MASK) + f(2, y & MASK)
    sticky = b"".join(f(k, x) for k, x in enumerate(locks + end, 1))
    box = f(1 + locked * 2, interval) + f(4, ref(2147483647)) + f(5, 1)
    fixed = f(41, ref(0) + f(2, 1) + f(3, 0) + f(4, 0)) if locked else b""
    return ref(67) + extra + f(33, sticky) + f(40, box) + fixed


def ref_token(v, host, pos):
    t, p, locks, q, end = v
    extra = b"" if host.uid == t.uid else f(28, f(1, cf_uuid(t.uid)))
    if q is None:

        def axis(i):
            n = p[i] if locks[i] else p[i] - pos[i]
            return ref((n << 1) ^ (n >> 63)) + f(2, locks[i])

        return ref(36) + f(26, axis(1)) + f(27, axis(0)) + extra
    props = {}

    def interval(i, lock, start, stop):
        off = 0 if lock else pos[i]
        props[2 - i + 2 * lock] = ref((start - off) & MASK) + (
            f(2, (stop - off) & MASK) if start != stop else b""
        )

    for i in (0, 1):
        if locks[i] == end[i]:
            interval(i, locks[i], p[i], q[i])
        else:
            x = p[i] if locks[i] else q[i]
            interval(i, 1, x, x)
            interval(i, 0, p[i] + locks[i], q[i] - end[i])
    sticky = b"".join(f(k, x) for k, x in enumerate(locks + end, 1))
    box = b"".join(f(k, x) for k, x in sorted(props.items())) + f(5, 1)
    fixed = f(41, ref(end[0]) + f(2, end[1]) + f(3, 0) + f(4, 0)) if any(locks + end) else b""
    return ref(67) + extra + f(33, sticky) + f(40, box) + fixed


def encode(tree, host, pos):
    def emit(n):
        tag, v = n.tag, n.v
        if tag in ("row", "column"):
            yield span_token(tag, v, host, pos)
        elif tag == "ref":
            yield ref_token(v, host, pos)
        elif tag == "number":
            lo, hi = struct.unpack("<QQ", num_bytes(v))
            yield ref(17) + f(4, float(v), 1) + f(42, lo) + f(43, hi)
        elif tag == "text":
            yield ref(19) + f(6, v)
        elif tag == "bool":
            yield ref(18) + f(5, int(v))
        else:
            for i, child in enumerate(n.args):
                branch = tag == "call" and v in spec.BRANCHES and i > 0
                if branch:
                    yield ref(34)
                yield from emit(child)
                if branch:
                    yield ref(35)
            if tag == "call":
                yield ref(16) + f(2, IDS[v]) + f(3, len(n.args))
            elif tag == "group":
                yield ref(25) + f(13, 1)
            elif tag == "neg":
                yield ref(13)
            elif tag == "pct":
                yield ref(15)
            else:
                yield ref(OPS[v])

    return f(1, b"".join(f(1, x) for x in emit(tree)))


class _Term(str):
    """Retain binding strength while projecting a postfix program to readable A1."""

    def __new__(cls, value, strength):
        item = super().__new__(cls, value)
        item.strength = strength
        return item


def _operand(value, minimum):
    if isinstance(value, _Term) and value.strength < minimum:
        return "(" + value + ")"
    return value


def _infix(left, op, right):
    strength = PREC[op]
    # Preserve grouping when an imported program omits explicit list markers.
    # The writer forbids implicit comparison and power chains. A leading minus
    # as a base of a power needs its own parentheses as well.
    need_left = 7 if op == "^" else 2 if strength == 1 else strength
    return _Term(_operand(left, need_left) + op + _operand(right, strength + 1), strength)


def decode(raw, host, pos, tables):
    """Return normalized A1 syntax only for a well-formed postfix stack. Track exact re-encoding separately."""
    program = M(raw)
    tokens = list(map(M, program.sub(1).all(1)))
    result = {
        "program_sha256": sha256(raw).hexdigest(),
        "tokens": [t.get(1) for t in tokens],
        "functions": [FUNCTION_MAP.get(t.get(2), "?") for t in tokens if t.get(1) == 16],
        "canonical": False,
    }
    by_uid = {t.uid: t for t in tables}
    stack = []
    try:
        require(0 < len(tokens) <= 240, "token count")
        for t in tokens:
            k = t.get(1)
            if k in REV:
                b = stack.pop()
                a = stack.pop()
                stack.append(_infix(a, REV[k], b))
            elif k in (36, 67):
                target = by_uid[from_cf(t.sub(28, 1))] if t.get(28) else host
                lead = qualified(target) if target.uid != host.uid else ""
                if k == 36:
                    coords = []
                    fixed = []
                    for i in (0, 1):
                        m = t.sub(27 - i)
                        if not m.raw:
                            coords.append(None)
                            fixed.append(0)
                            continue
                        x = m.get(1)
                        v = (x >> 1) ^ -(x & 1)
                        lock = m.get(2, 0)
                        require(lock in (0, 1), "unknown point lock")
                        coords.append(v if lock else pos[i] + v)
                        fixed.append(lock)
                    r, c = coords
                    if r is None:
                        require(c is not None and 0 <= c < target.cols, "column reference outside table")
                        label = axis_name(1, c, fixed[1])
                    elif c is None:
                        require(0 <= r < target.rows, "row reference outside table")
                        lead = qualified(target)
                        label = axis_name(0, r, fixed[0])
                    else:
                        target.bound(coords)
                        label = anchored(coords, fixed)
                else:
                    flags = [t.sub(33).get(j, 0) for j in range(1, 5)]
                    require(all(x in (0, 1) for x in flags), "range flags")
                    if t.sub(40, 4).get(1) == 2147483647:
                        require(
                            flags[0] == flags[2] == 0 and flags[1] == flags[3], "unsupported spanning flags"
                        )
                        lock = flags[1]
                        m = t.sub(40, 1 + 2 * lock)
                        offset = 0 if lock else pos[1]
                        first = signed(m.get(1)) + offset
                        last = signed(m.get(2)) + offset
                        require(0 <= first < last < target.cols, "whole-column range out of bounds")
                        stack.append(lead + axis_name(1, first, lock) + ":" + axis_name(1, last, lock))
                        continue
                    parts = []
                    for side, locks in enumerate((flags[:2], flags[2:])):
                        point = []
                        for i in (0, 1):
                            idx = 2 - i + locks[i] * 2
                            require(len(t.sub(40).all(idx)) == 1, "unsupported disjoint range")
                            m = t.sub(40, idx)
                            point.append(signed(m.get(1 + side, m.get(1))) + (0 if locks[i] else pos[i]))
                        target.bound(point)
                        parts.append(anchored(point, locks))
                    label = ":".join(parts)
                stack.append(lead + label)
            elif k == 16:
                size = t.get(3)
                name = FUNCTION_MAP[t.get(2)]
                require(0 <= size <= len(stack), "arity")
                args = stack[len(stack) - size :]
                del stack[len(stack) - size :]
                stack.append(name + "(" + ",".join(args) + ")")
            elif k == 17:
                if t.get(42) is not None:
                    v = decimal_value(struct.pack("<QQ", t.get(42), t.get(43)))
                    require(abs(v.as_tuple().exponent) <= 100, "large constant")
                    stack.append(format(v, "f"))
                else:
                    stack.append(str(struct.unpack("<d", t.get(4))[0]))
            elif k == 18:
                stack.append("TRUE" if t.get(5) else "FALSE")
            elif k == 19:
                stack.append('"' + t.string(6).replace('"', '""') + '"')
            elif k == 25 and t.get(13) == 1:
                stack.append("(" + stack.pop() + ")")
            elif k == 13:
                stack.append(_Term("-" + _operand(stack.pop(), 6), 6))
            elif k == 15:
                stack.append(_Term(_operand(stack.pop(), 8) + "%", 7))
            elif k == 29:
                b = stack.pop()
                a = stack.pop()
                require(not isinstance(a, _Term) and not isinstance(b, _Term), "compound range operand")
                if "::" in a and a.rpartition("::")[0] == b.rpartition("::")[0]:
                    b = b.rpartition("::")[2]
                stack.append(a + ":" + b)
            elif k in (34, 35, 32, 33):
                continue
            elif k in (30, 46):
                stack.append("#REF!")
            else:
                raise FormatError("unmodeled token")
            require(sum(map(len, stack)) <= 16384, "long formula")
        require(len(stack) == 1, "unbalanced stack")
        result["expression"] = "=" + stack[0]
        node = parse(result["expression"], host, tables)
        result["canonical"] = encode(node, host, pos) == raw
    except (ValueError, KeyError, TypeError, IndexError, ArithmeticError, struct.error, AttributeError):
        result["unmodeled"] = True
        if 66 in result["tokens"]:
            result["limitation"] = "category reference"
        elif 68 in result["tokens"]:
            result["limitation"] = "view reference"
        elif 70 in result["tokens"]:
            result["limitation"] = "spill reference"
    return result


def dependencies(node, host):
    """Exact local/external point arrays and ordered range references."""
    points = set()
    certain = set()
    ranges = []

    def visit(n, conditional=False):
        if n.tag == "ref":
            t, a, _, b, _ = n.v
            if b is None:
                points.add((t.uid, *a))
                if not conditional:
                    certain.add((t.uid, *a))
            else:
                ranges.append((t.uid, *a, *b))
        else:
            for i, ch in enumerate(n.args):
                visit(ch, conditional or (n.tag == "call" and n.v in spec.BRANCHES and i > 0))

    visit(node)
    return (
        sorted(points, key=lambda x: (x[0], x[2], x[1])),
        list(dict.fromkeys(ranges)),
        bool(points - certain),
    )


def validate_graph(trees):
    """Check cycles without recursion or order-dependent depth failures.

    An explicit stack holds each active expression and its remaining inputs.
    No formula results are computed here.
    """
    seen = set()
    busy = set()
    count = 0
    for key in trees:
        if key in seen:
            continue
        busy.add(key)
        stack = [(key, trees[key].coordinates())]
        while stack:
            owner, inputs = stack[-1]
            try:
                dep = next(inputs)
            except StopIteration:
                stack.pop()
                busy.remove(owner)
                seen.add(owner)
                continue
            count += 1
            require(count <= 2_000_000, "dependency expansion exceeds limit")
            if dep in seen or dep not in trees:
                continue
            if dep in busy:
                raise FormatError("circular reference involving " + address(*dep[1]))
            busy.add(dep)
            stack.append((dep, trees[dep].coordinates()))
    return count
