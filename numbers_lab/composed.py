"""Constrained array producers allowed strictly inside tested scalar consumers."""

from .util import require

# Every row is eligible for native tests. The public allowlist is independent.
GROUPS = (
    ("PHI FORMULATEXT", (1,)),
    ("REFERENCE.NAME", (3,)),
    ("SUBTOTAL", (2,)),
    ("ARRAYTOTEXT", (1, 2)),
    ("REGEX", (1, 2)),
    ("REGEX.EXTRACT", (2, 3)),
    ("PERMUT PERMUTATIONA", (2,)),
    ("PROB", (3, 4)),
    ("ACCRINT PRICE YIELD", (7,)),
    ("ACCRINTM DISC INTRATE PRICEDISC RECEIVED YIELDDISC", (5,)),
    ("BONDDURATION BONDMDURATION PRICEMAT YIELDMAT", (6,)),
    ("COUPDAYBS COUPDAYS COUPDAYSNC COUPNUM", (4,)),
    ("CHOOSECOLS CHOOSEROWS", tuple(range(2, 10))),
    ("DROP TAKE FILTER SORTBY WRAPCOLS WRAPROWS", (2, 3)),
    ("EXPAND", (4,)),
    ("FREQUENCY HSTACK INTERSECT.RANGES MMULT VSTACK", (2,)),
    ("MUNIT MINVERSE TRANSPOSE", (1,)),
    ("SORT SEQUENCE", (1, 2, 3, 4)),
    ("TEXTSPLIT", (2,)),
    ("TOCOL TOROW UNIQUE", (1, 2, 3)),
    ("UNION.RANGES", (3,)),
    ("LINEST", (4,)),
)
DECLARED = {name: arities for names, arities in GROUPS for name in names.split()}
ARRAYS = frozenset(
    "CHOOSECOLS CHOOSEROWS DROP TAKE FILTER SORTBY WRAPCOLS WRAPROWS EXPAND FREQUENCY HSTACK INTERSECT.RANGES MMULT VSTACK MUNIT MINVERSE TRANSPOSE SORT SEQUENCE TEXTSPLIT TOCOL TOROW UNIQUE UNION.RANGES LINEST".split()
)
CONSUMERS = frozenset("SUM MIN MAX AVERAGE COUNT COUNTA PRODUCT TEXTJOIN ARRAYTOTEXT".split())
LIVE = frozenset(DECLARED)  # The 064–066 suite verifies one or more calls for each name.


def integer(z, lo=1, hi=256):
    sign = 1
    if z.tag == "neg":
        sign = -1
        z = z.args[0]
    require(
        z.tag == "number" and int(z.v) == z.v and lo <= sign * z.v <= hi,
        "use a fixed integer within the supported bounds",
    )
    return sign * int(z.v)


def shape(z):
    require(z.tag == "ref" and z.v[3] is not None, "use a bounded range, such as B2:B5")
    t, a, _, b, _ = z.v
    h, w = b[0] - a[0] + 1, b[1] - a[1] + 1
    require(h * w <= 4096, "array source is too large")
    return h, w


def point(z):
    require(z.tag == "ref" and z.v[3] is None, "use an explicit single cell")


def text(z, limit=200):
    require(z.tag == "text" and 0 < len(z.v) <= limit, "use a short literal string")
    return z.v


def pattern(z):
    value = text(z, 96)
    require(
        not set(value) & set("(){}|\\")
        and not any(a in value for a in ["**", "++", "+*", "*+", "??", "?+", "+?", "?*", "*?"]),
        "use a simple bounded pattern. Grouping, alternation, escapes and chained quantifiers are outside this compiler",
    )


def inspect(node, recurse, container=None, slot=None):
    name = node.v
    args = node.args
    if name in ("REFERENCE.NAME", "FORMULATEXT"):
        point(args[0])
        if name == "REFERENCE.NAME":
            integer(args[1], 0, 2)
            integer(args[2], 0, 1)
        return True
    if name == "SUBTOTAL":
        fn = integer(args[0], 1, 111)
        require(fn <= 11 or fn >= 101, "unsupported subtotal mode")
        shape(args[1])
        return True
    if name == "REGEX":
        require(
            container in ("COUNTIF", "SUMIF", "AVERAGEIF") and slot == 1,
            "use REGEX only as a tested criterion",
        )
        pattern(args[0])
        if len(args) > 1:
            require(args[1].tag == "bool", "use TRUE or FALSE for sensitivity")
        return True
    if name == "REGEX.EXTRACT":
        recurse(args[0])
        pattern(args[1])
        if len(args) == 3:
            require(integer(args[2], -128, 128) != 0, "occurrence zero spills")
        return True
    if name == "ARRAYTOTEXT":
        if args[0].tag == "ref":
            shape(args[0])
        else:
            recurse(args[0], False, name, 0)
        if len(args) == 2:
            integer(args[1], 0, 1)
        return True
    if name == "PROB":
        require(shape(args[0]) == shape(args[1]), "probability ranges must align")
        for arg in args[2:]:
            recurse(arg)
        return True
    if name not in ARRAYS:
        return False
    require(
        container in CONSUMERS and (container != "TEXTJOIN" or slot >= 2),
        name
        + " must feed a scalar aggregate, TEXTJOIN or ARRAYTOTEXT. Direct spills are outside this writer",
    )
    if name in ("MUNIT", "SEQUENCE"):
        rows = integer(args[0], 1, 16 if name == "MUNIT" else 256)
        cols = integer(args[1], 1, 128) if len(args) > 1 else 1
        require(rows * cols <= 4096, "array size limit")
        for arg in args[2:]:
            recurse(arg)
        return True
    if name == "TEXTSPLIT":
        if args[0].tag == "ref":
            point(args[0])
        else:
            text(args[0], 1024)
        text(args[1], 32)
        return True
    if name == "UNION.RANGES":
        require(args[0].tag == "bool", "choose a Boolean packing direction")
        shape(args[1])
        shape(args[2])
        return True
    h, w = shape(args[0])
    if name in ("MINVERSE", "MMULT"):
        require(max(h, w) <= 16, "matrix dimensions are limited to 16")
        if name == "MINVERSE":
            require(h == w, "the matrix must be square")
        else:
            h2, w2 = shape(args[1])
            require(h2 == w and w2 <= 16, "matrix dimensions do not align")
    elif name in ("HSTACK", "VSTACK", "FREQUENCY", "SORTBY", "LINEST", "INTERSECT.RANGES"):
        h2, w2 = shape(args[1])
        if name == "VSTACK":
            require(w == w2, "align stacked columns")
        if name == "HSTACK":
            require(h == h2, "align stacked rows")
        if name == "FREQUENCY":
            require(w == w2 == 1, "use columns for data and bin edges")
        if name == "SORTBY":
            require(h == h2 and w2 == 1, "use a matching column as the sort key")
        if name == "INTERSECT.RANGES":
            a, b = args[:2]
            require(
                a.v[0].uid == b.v[0].uid
                and all(max(a.v[1][i], b.v[1][i]) <= min(a.v[3][i], b.v[3][i]) for i in (0, 1)),
                "intersect two overlapping rectangles in one table",
            )
        if name == "LINEST":
            require(
                h == h2 and w == w2 == 1 and all(z.tag == "bool" for z in args[2:]),
                "use paired columns and Boolean options",
            )
        if name == "SORTBY" and len(args) > 2:
            require(integer(args[2], -1, 1) != 0, "sort direction is 1 or -1")
    elif name in ("CHOOSECOLS", "CHOOSEROWS"):
        limit = h if name == "CHOOSEROWS" else w
        for v in args[1:]:
            require(integer(v, -limit, limit) != 0, "selection index must be nonzero")
    elif name in ("WRAPCOLS", "WRAPROWS"):
        require(1 in (h, w), "wrap only a single column or row")
        integer(args[1], 1, 128)
        if len(args) == 3:
            recurse(args[2])
    elif name == "EXPAND":
        rows = integer(args[1], h, 256)
        cols = integer(args[2], w, 128)
        require(rows * cols <= 4096, "expanded array size limit")
        recurse(args[3])
    elif name in ("DROP", "TAKE"):
        for z, limit in zip(args[1:], (h, w)):
            m = integer(z, -limit, limit)
            if name == "DROP":
                require(abs(m) < limit, "cannot drop every row or column")
            else:
                require(m != 0, "take at least one row or column")
    elif name == "FILTER":
        predicate = args[1]
        require(
            predicate.tag == "binary" and predicate.v in ("=", "<>", ">", "<", ">=", "<="),
            "use a single comparison to filter",
        )
        require(shape(predicate.args[0]) == (h, 1), "use a matching criterion column")
        recurse(predicate.args[1])
        if len(args) == 3:
            recurse(args[2])
    elif name == "SORT":
        if len(args) > 3:
            require(args[3].tag == "bool", "use a Boolean for sort-by")
        if len(args) > 1:
            integer(args[1], 1, h if len(args) > 3 and args[3].v else w)
        if len(args) > 2:
            require(integer(args[2], -1, 1) != 0, "sort direction is 1 or -1")
    elif name in ("UNIQUE", "TOCOL", "TOROW"):
        if name == "UNIQUE":
            require(all(z.tag == "bool" for z in args[1:]), "use Boolean unique options")
        else:
            if len(args) > 1:
                integer(args[1], 0, 3)
            if len(args) > 2:
                require(args[2].tag == "bool", "use a Boolean scan order")
    else:
        require(name == "TRANSPOSE", "unknown array function")
    return True
