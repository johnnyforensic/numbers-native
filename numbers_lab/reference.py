"""Fast offline Apple Help lookup with an optional version-specific local cross-check."""

import html
import json
import re
from functools import lru_cache
from pathlib import Path

from .functionmap import FUNCTION_MAP
from .util import require

APP = next(
    (
        p
        for p in (Path("/Applications/Numbers Creator Studio.app"), Path("/Applications/Numbers.app"))
        if p.is_dir()
    ),
    Path("/Applications/Numbers Creator Studio.app"),
)


def data(name):
    return json.loads(Path(__file__).with_name(name + ".json").read_text(encoding="utf-8"))


HELP = data("help")
IDS = {v: k for k, v in FUNCTION_MAP.items()}


@lru_cache(maxsize=4)
def installed(language="en"):
    require(re.fullmatch("[A-Za-z_]{2,12}", language), "invalid language code")
    root = APP / "Contents/Resources/FunctionHelp.bundle/Contents/Resources" / (language + ".lproj")
    result = {}
    if root.is_dir():
        for p in root.glob("*.html"):
            if p.is_symlink() or p.stat().st_size > 1024**2:
                continue
            text = p.read_text(encoding="utf8")
            name = re.search("<title>([^<]+)</title>", text)
            match = re.search(r'<div class="HIStrings"><p>(.*?)</p>', text, flags=re.S)
            if not name:
                continue
            signature = None
            if match:
                signature = html.unescape(re.sub(r"<[^>]+>", "", match[1])).strip()
                signature = " ".join(signature.split())
                if "(" not in signature or len(signature) > 450:
                    signature = None
            result[p.stem] = (html.unescape(name[1]), signature)
    return result


@lru_cache(maxsize=1)
def trials():
    return data("trials")


def advisory(name):
    from .composed import ARRAYS

    if name in ARRAYS:
        return "Use inside a supported scalar consumer. Standalone array results and arbitrary nesting are excluded."
    if name == "REGEX":
        return "Use a bounded literal pattern in COUNTIF, SUMIF or AVERAGEIF."
    if name == "REGEX.EXTRACT":
        return "Use a bounded literal pattern. Omit the occurrence or select a single nonzero occurrence."
    if name == "MONTHNAME":
        return "Pass a month number. For a date in B2 use MONTHNAME(MONTH(B2))."
    if name == "DAYNAME":
        return "The displayed day name follows the spreadsheet locale."
    if name == "INDEX":
        return "Use bounded ranges. INDEX(B,1) can select a header. A return index of zero can spill."
    if name in ("XLOOKUP", "XMATCH", "LOOKUP", "MATCH"):
        return "Use a single search column or row. Align the return range. Verify the match and search modes."
    if name in ("VLOOKUP", "HLOOKUP"):
        return "Use a bounded range and a fixed positive return index. Specify the match mode."
    if name == "SUBTOTAL":
        return "Use a single bounded range. Verify filtered or hidden rows separately."
    if name in ("FORMULATEXT", "REFERENCE.NAME"):
        return "Use a point reference. The rendered text can depend on header names and local settings."
    if name in ("BASETONUM", "NUMTOBASE") or re.fullmatch("(BIN|OCT|DEC|HEX)2(BIN|OCT|DEC|HEX)", name):
        return "Compare the numeric result and the displayed numeral base separately."
    if name in ("CURRENCY", "CURRENCYCONVERT", "CURRENCYH", "STOCK", "STOCKH"):
        return "Remote data. Do not fetch or simulate quotes through this writer."
    if name in ("OFFSET", "INDIRECT"):
        return "Dynamic references require separate dependency handling. Use the app."
    if name == "GETPIVOTDATA":
        return "Check the actual pivot definition in Numbers. Refresh the pivot separately."


def function_info(name, language="en", *, examples=False):
    from .formulas import ARITY, PROVEN

    name = name.upper()
    require(name in HELP, "function not found in Apple Formulas and Functions Help")
    url = HELP[name]
    stem = url.split("/")[-2].split("-")[-1]
    local = installed(language).get(stem)
    status = "tested" if name in PROVEN else "experimental" if name in ARITY else "reference only"
    record = {"name": name, "apple": url, "local_help": bool(local), "direct_writer": status}
    if name in IDS:
        record["wire_id"] = IDS[name]
    if name in ARITY:
        record["writer_arity"] = list(ARITY[name])
    if name in PROVEN:
        record["native_trial_arity"] = trials()["function_arities"][name]
        record["claim"] = (
            "One or more native examples passed. Argument shapes and combinations still require a live test."
        )
    if note := advisory(name):
        record["note"] = note
    if examples:
        record["input_change"] = [2, 3]
        record["examples"] = [c for c in trials()["cases"] if name in c["functions"]]
    if local:
        record.update(local_name=local[0], syntax=local[1])
    return record


def catalog(query="", language="en", writable=False, *, examples=False, manual=False):
    q = query.upper()
    require(not (writable and manual), "choose one filter")
    require(
        not examples or q in HELP and not (writable or manual), "--examples requires one exact English name"
    )
    if q in HELP and not (writable or manual):
        return function_info(q, language, examples=examples)
    items = [function_info(n, language) for n in sorted(HELP) if q in n]
    if writable:
        items = [r for r in items if r["direct_writer"] != "reference only"]
    if manual:
        items = [r for r in items if r["direct_writer"] == "reference only"]
    return dict(count=len(items), functions=items)


def concepts(query=""):
    items = [
        dict(topic=label, apple=url)
        for label, url in data("concepts")
        if all(
            word in (label + " " + url.split("/")[-2].replace("-", " ")).casefold()
            for word in query.casefold().split()
        )
    ]
    return dict(count=len(items), topics=items)


def summary():
    items = catalog()["functions"]
    return dict(
        apple_help=len(items),
        installed_matches=sum(x.get("local_name") == x["name"] for x in items),
        local_signatures=sum(bool(x.get("syntax")) for x in items),
        with_wire_id=sum("wire_id" in x for x in items),
        directly_tested=sum(x["direct_writer"] == "tested" for x in items),
        experimental=sum(x["direct_writer"] == "experimental" for x in items),
    )
