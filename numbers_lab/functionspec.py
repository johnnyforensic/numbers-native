"""Scalar call layout. Bound arguments before emitting a single byte of a formula."""

from .util import require

BRANCHES = frozenset("IF IFERROR IFS SWITCH CHOOSE".split())
ADDITIONAL = {}


def group(names, *counts):
    for n in names.split():
        require(n not in ADDITIONAL, "duplicate function " + n)
        ADDITIONAL[n] = counts


group("PI TRUE FALSE", 0)
group(
    "ACOS ACOSH ACOT ACOTH ASIN ASINH ATAN ATANH CHAR CODE COS COSH COT COTH CSC CSCH DATEVALUE "
    "DAYNAME DEGREES DUR2DAYS DUR2HOURS DUR2MILLISECONDS DUR2MINUTES DUR2SECONDS DUR2WEEKS ERFC "
    "EVEN FACT FACTDOUBLE FISHER FISHERINV GAMMA GAMMALN HOUR ISDATE ISEVEN ISNUMBERORDATE ISODD "
    "ISOWEEKNUM LN LOG10 MINUTE MONTHNAME NORMSDIST NORMSINV ODD PLAINTEXT RADIANS SEC SECH SECOND "
    "SIN SINH SQRTPI STRIPDURATION T TAN TANH TIMEVALUE ROW COLUMN MDETERM AREAS CURRENCYCODE",
    1,
)
group(
    "BIN2DEC BIN2HEX BIN2OCT DEC2BIN DEC2HEX DEC2OCT HEX2BIN HEX2DEC HEX2OCT OCT2BIN OCT2DEC OCT2HEX "
    "DELTA DOLLAR ERF GESTEP LOG ROMAN WEEKDAY WEEKNUM ROWS COLUMNS IRR",
    1,
    2,
)
group(
    "ATAN2 BASETONUM BESSELJ BESSELY BITAND BITLSHIFT BITOR BITRSHIFT BITXOR CHIDIST CHIINV CHITEST COMBIN COMBINA "
    "CORREL COUNTMATCHES COVAR EDATE EFFECT EOMONTH INTERCEPT LARGE MROUND NOMINAL PEARSON PERCENTILE "
    "QUARTILE QUOTIENT POLYNOMIAL REPT RSQ SLOPE SMALL SUMX2MY2 SUMX2PY2 SUMXMY2 TINV",
    2,
)
group("FIXED NETWORKDAYS NUMTOBASE PERCENTRANK RANK SEARCH TEXTAFTER TEXTBEFORE WORKDAY YEARFRAC ZTEST", 2, 3)
group("XMATCH", 2, 3, 4)
group("ADDRESS", 2, 3, 4)
group(
    "CONFIDENCE CONVERT CRITBINOM DATEDIF EXPONDIST FDIST FINV FORECAST GAMMAINV LOGINV LOGNORMDIST LOOKUP "
    "MIRR NEGBINOMDIST NORMINV POISSON SLN STANDARDIZE TDIST TIME XNPV",
    3,
)
group("DAYS360 XIRR", 2, 3)
group("TEXTBETWEEN", 3, 4, 5)
group("BINOMDIST GAMMADIST HLOOKUP ISPMT NORMDIST REPLACE SERIESSUM SYD TTEST WEIBULL", 4)
group("XLOOKUP", 3, 4, 5, 6)
group("IPMT PPMT", 4, 5, 6)
group("DB DDB", 4, 5)
group("PV PMT FV NPER BETADIST BETAINV", 3, 4, 5)
group("RATE", 3, 4, 5, 6)
group("CUMIPMT CUMPRINC DURATION", 6)
group("VDB", 5, 6, 7)
group("XOR CONCAT GCD LCM NPV MULTINOMIAL", *range(2, 33))
group("CHOOSE SWITCH TEXTJOIN", *range(3, 33))
group("IFS", *range(2, 33, 2))
group("MINIFS MAXIFS", *range(3, 32, 2))
group(
    "AVEDEV AVERAGEA DEVSQ GEOMEAN HARMEAN MAXA MINA MODE STDEVA STDEVPA SUMSQ VAR VARA VARP VARPA",
    *range(1, 33),
)

# Only members with a pinned native trial and independently predicted outputs
# enter the public compiler. Extra entries stay reference-only until then.
LIVE = frozenset(ADDITIONAL)  # Frozen suite 055–057 covers these function names.

SPAN_CALLS = frozenset(
    (
        "SUM COUNT COUNTA COUNTBLANK AVERAGE MIN MAX PRODUCT SUMPRODUCT SUMIF COUNTIF AVERAGEIF "
        "SUMIFS COUNTIFS AVERAGEIFS MAXIFS MINIFS XLOOKUP"
    ).split()
)
REDUCERS = frozenset(
    (
        "AVERAGE COUNT COUNTA MAX MEDIAN MIN PRODUCT STDEV STDEVP SUM SUMPRODUCT AND OR CONCATENATE "
        "AVEDEV AVERAGEA DEVSQ GEOMEAN HARMEAN MAXA MINA MODE STDEVA STDEVPA SUMSQ VAR VARA VARP VARPA "
        "CONCAT GCD LCM MULTINOMIAL XOR"
    ).split()
)
PAIRS = frozenset(
    "CORREL COVAR INTERCEPT PEARSON RSQ SLOPE SUMX2MY2 SUMX2PY2 SUMXMY2 TTEST CHITEST XIRR".split()
)
FIRST = frozenset(
    "LARGE SMALL QUARTILE PERCENTILE PERCENTRANK ROWS COLUMNS COUNTBLANK COUNTIF INDEX AREAS MDETERM IRR MIRR ZTEST".split()
)
SECOND = frozenset("MATCH VLOOKUP HLOOKUP XMATCH RANK POLYNOMIAL".split())
VECTOR = frozenset("MATCH XMATCH XLOOKUP LOOKUP IRR MIRR XIRR XNPV".split())
MULTI = frozenset("SUMIFS COUNTIFS AVERAGEIFS MAXIFS MINIFS".split())


def range_slots(name, n):
    if name in MULTI:
        return tuple(range(0, n, 2)) if name == "COUNTIFS" else (0, *range(1, n, 2))
    if name == "SUMPRODUCT":
        return tuple(range(n))
    if name in ("SUMIF", "AVERAGEIF"):
        return (0, 2) if n == 3 else (0,)
    if name in PAIRS:
        return (0, 1)
    if name in ("XLOOKUP", "LOOKUP", "FORECAST", "XNPV"):
        return (1, 2)
    if name in FIRST:
        return (0,)
    if name in SECOND:
        return (1,)
    if name == "SERIESSUM":
        return (3,)
    return ()


def check_call(name, args):
    n = len(args)
    slots = range_slots(name, n)
    shapes = set()
    for k in slots:
        v = args[k]
        require(
            v.tag in ("ref", "column", "row") and v.v[3] is not None,
            f"{name} expects a bounded range in argument {k + 1}",
        )
        _, p, _, q, _ = v.v
        height, width = q[0] - p[0] + 1, q[1] - p[1] + 1
        shapes.add((height, width))
        if name in VECTOR:
            require(height == 1 or width == 1, name + " needs a single row or column")
        if name == "MDETERM":
            require(height == width and height <= 16, "use a square matrix of order 16 or less")
        if name in ("VLOOKUP", "HLOOKUP"):
            limit = width if name == "VLOOKUP" else height
            index = args[2]
            require(
                index.tag == "number" and int(index.v) == index.v and 1 <= index.v <= limit,
                "lookup requires a positive return index in the source range",
            )
    require(len(shapes) <= 1, "criterion and result ranges have different sizes")
    if name in ("ROW", "COLUMN"):
        require(args[0].tag == "ref" and args[0].v[3] is None, "use a single-cell reference")
    if name == "REPT":
        require(
            args[1].tag == "number" and 0 <= args[1].v <= 128 and int(args[1].v) == args[1].v,
            "use a small fixed repetition count",
        )


def allow_range(name, n, i):
    return (
        name in REDUCERS
        or i in range_slots(name, n)
        or (name == "TEXTJOIN" and i >= 2)
        or (name == "NPV" and i >= 1)
        or (name in ("WORKDAY", "NETWORKDAYS") and i == 2)
    )
