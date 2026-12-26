"""Render a portable local reference from the actual CLI routing and trial data."""

import argparse
import json
import os
from base64 import b64encode
from hashlib import sha256
from html import escape as e
from pathlib import Path

from numbers_lab import __version__, features, formulas, reference
from numbers_lab.util import require

HERE = Path(__file__).resolve().parent
ACTIONS = ("Inspect", "Create", "Edit", "Retain", "App")


def lines(items):
    return "\n".join(items)


def human(code):
    return dict(D="Direct", V="Verified", P="Partial", U="Untested", X="Excluded", G="Guide", E="Trial")[code]


def matrix():
    rows = features.topics()
    groups = features.search()["groups"]
    yield "# Numbers feature map"
    yield ""
    yield 'Use the [searchable local guide](Guide.html) or `python3 -m numbers_lab capabilities "pivot" --tasks` for individual links. Each short label below is local. The source is the [Apple Numbers guide for Mac](https://support.apple.com/guide/numbers/welcome/mac).'
    yield ""
    yield "Read across each row. Inspect describes extraction, Create describes a new workbook, Edit describes a change to a copy, and Retain describes preservation through a supported transaction. App records what was observed in Numbers. A row covers only the named action in its scope. Native observation on one control does not cover every related command. IDs refer to private synthetic control files in the lab."
    yield ""
    for k, v in features.LEVELS.items():
        yield "- **" + k + "**  " + v
    yield ""
    yield "| Topic group | Inspect | Create | Edit | Retain | App | Scope and control IDs |"
    yield "|---|:---:|:---:|:---:|:---:|:---:|---|"
    for g in groups:
        status = " | ".join(g[k] for k in features.ACTIONS)
        proof = " · " + ", ".join(g["controls"]) if g["controls"] else ""
        yield f"| {g['area']} | {status} | {g['scope']}{proof} |"
    yield ""
    yield "## Individual topics"
    yield ""
    yield "| ID | Apple help | Local group |"
    yield "|---|---|---|"
    for r in rows:
        yield f"| {r['n']} | [{r['topic']}]({r['url']}) | {r['area']} |"


STYLE = """
:root{color-scheme:light;--paper:#f6f5f0;--ink:#102b3c;--muted:#466070;--teal:#087067;--faint:#e1f2ee;--edge:#d8dfdf;--ochre:#7a4e06}
*{box-sizing:border-box}
body{margin:0;background:var(--paper);color:var(--ink);font:16px/1.5 -apple-system,BlinkMacSystemFont,system-ui,sans-serif}
header{background:var(--ink);color:#fff;padding:35px 0 30px}
.frame{max-width:1100px;width:92%;margin:auto}
.kicker{display:flex;align-items:center;gap:11px;font-weight:650;font-size:13px;letter-spacing:1.3px;text-transform:uppercase;color:#9fe0d0}
.kicker:before{content:"";display:block;width:25px;height:22px;background:linear-gradient(90deg,#9fe0d0 25%,transparent 25% 37%,#9fe0d0 37% 62%,transparent 62% 75%,#9fe0d0 75%);clip-path:polygon(0 61%,34% 61%,34% 34%,69% 34%,69% 0,100% 0,100% 100%,0 100%)}
h1{font-family:Georgia,serif;font-size:clamp(2.15rem,5vw,3.5rem);font-weight:400;line-height:1.1;letter-spacing:-.8px;margin:.42em 0 .28em}
header p{color:#d4e6e9;max-width:73ch;margin:.4em 0 .8em}
h2{font:normal 28px/1.25 Georgia,serif;margin:1em 0 .45em}
a{color:var(--teal);text-underline-offset:3px}header a{color:#c6f0e4}
nav{display:flex;gap:8px 22px;flex-wrap:wrap;font-size:14px;font-weight:550}
.tools{padding:18px 0 10px}
.filters{display:grid;grid-template-columns:1fr minmax(190px,26%) auto;align-items:end;gap:12px}
label{font-size:13px;letter-spacing:.2px;color:var(--muted);font-weight:600}
input,select,button{border-radius:8px;padding:9px 10px;min-height:44px;line-height:1.2;border:1px solid #9dafb4;background:white;color:var(--ink);width:100%;font-family:inherit;font-size:16px;font-weight:450;display:block;margin:4px 0 0}
input:focus-visible,select:focus-visible,button:focus-visible,a:focus-visible,summary:focus-visible{outline:3px solid #b97411;outline-offset:3px}
button{cursor:pointer;background:var(--teal);border-color:var(--teal);color:white;width:auto;padding-inline:20px}
#count,.small{font-size:14px;color:var(--muted);margin:.7em 0}
details{background:#fff;border:1px solid var(--edge);border-radius:10px;margin:6px 0}
summary{cursor:pointer;padding:13px 16px;list-style:none;display:grid;grid-template-columns:18px 1fr auto;gap:6px;align-items:center;font-weight:630}
summary:before{content:"+";color:var(--teal);font-size:20px;line-height:1;width:16px}
summary::-webkit-details-marker{display:none}
details[open] summary:before{content:"−"}
details[open] summary{border-bottom:1px solid var(--edge)}
summary:hover{background:#f7fbfa;border-radius:10px}
details .body{padding:0 18px 8px 40px;overflow-wrap:anywhere}
.body p{max-width:88ch;margin:.75em 0}
.badge{display:inline-block;border-radius:5px;padding:3px 8px;background:#edf1f3;font-weight:550;font-size:13px;white-space:nowrap;color:var(--muted)}
.D,.V{color:#075850;background:var(--faint)}.P,.E{color:var(--ochre);background:#fff2d7}
dl{display:flex;gap:1em 2em;flex-wrap:wrap;margin:.8em 0}dl div{min-width:68px}
dt,dd{margin:0}dt{font-size:13px;color:var(--muted);margin-bottom:3px}
code{font:14px/1.45 ui-monospace,Menlo,monospace;overflow-wrap:anywhere}
pre{background:#f1f6f6;border-radius:6px;white-space:pre-wrap;padding:11px;margin:.5em 0}
section>p{color:var(--muted);max-width:80ch;margin-top:.4em}
footer{margin:3em 0 0;padding:18px 0 28px;border-top:1px solid var(--edge);font-size:14px;color:var(--muted)}
[hidden]{display:none!important}
@media(max-width:680px){.filters{grid-template-columns:1fr auto}.filters label:first-child{grid-column:1/-1}summary{font-size:15px;padding:12px 10px}details .body{padding-left:14px}summary .badge{font-size:11px}.frame{width:93%}dl{gap:8px 15px}}
@media print{.tools,button{display:none}details{break-inside:avoid}header{padding-top:0}body,header,header p,header a{background:#fff;color:#000}}
"""
JS = """
const q=document.querySelector('#q'), mode=document.querySelector('#scope'), count=document.querySelector('#count');
const sections=[...document.querySelectorAll('section')];
const index=sections.map(group=>[group,[...group.querySelectorAll('details')].map(el=>[el,el.textContent.toLowerCase()])]);
function search(){
 let total=0;
 let words=q.value.trim().toLowerCase().split(/\\s+/);
 for(const [group,pairs] of index){
   let n=0;
   for(const [el,text] of pairs){
     const ok=(!mode.value || el.dataset.kind===mode.value || (mode.value==='functions' && group.id==='functions'))
       && words.every(w=>text.includes(w));
     el.hidden=!ok;
     if(ok)n++;
   }
   group.hidden=!n;total+=n;
 }
 count.textContent=total===0?'No matches. Try a shorter name or clear the filters.':total.toLocaleString()+(total===1?' result':' results');
}
q.addEventListener('input',search);
mode.addEventListener('change',search);
document.querySelector('#clear').addEventListener('click',()=>{q.value='';mode.value='';search();q.focus()});
search();
"""


def anchor(t, url):
    require(url.startswith("https://support.apple.com/guide/"), "expected Apple help")
    return f'<a href="{e(url)}" rel="noreferrer noopener" target="_blank">{e(t)}</a>'


def badge(code, message):
    return f'<span class="badge {code}">{e(message)}</span>'


def card(kind, name, chip, content):
    return f'<details data-kind="{kind}"><summary><span>{e(name)}</span>{chip}</summary><div class="body">{content}</div></details>'


def html():
    tested = len(formulas.PROVEN)
    count = len(reference.HELP)
    sh = b64encode(sha256(JS.encode()).digest()).decode()
    yield f"""<!doctype html>
<html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; script-src 'sha256-{sh}'; style-src 'unsafe-inline'; base-uri 'none'; form-action 'none'">
<meta name="referrer" content="no-referrer">
<title>Numbers Native · Local field guide</title>
<style>{STYLE}</style>
<header><div class="frame"><div class="kicker">Numbers Native · v{__version__}</div>
<h1>What can I build in Numbers?</h1>
<p>Look up a feature or formula. Each entry separates what the local writer can create from what was checked in Apple Numbers 16.0 on a Mac.</p>
<nav><a href="#features">174 guide topics</a><a href="#functions">{count} functions</a><a href="#concepts">Formula help</a><a href="AUTHORING.md">Plan syntax</a><a href="REPORT.md">Test report</a></nav></div></header>
<main class="frame">
<div class="tools"><div class="filters">
<label>Find a topic, function or example<input type="search" id="q" placeholder="Try SUMIFS, pivot, currency or movement" autocomplete="off" spellcheck="false"></label>
<label>Show<select id="scope"><option value="">Everything</option><option value="feature">Workbook features</option><option value="functions">All functions</option><option value="tested">Native examples</option><option value="manual">App-only functions</option><option value="concept">Formula help</option></select></label>
<button type="button" id="clear">Reset</button></div>
<p id="count" role="status"></p><noscript>Open any entry to see details. Local filtering needs JavaScript.</noscript></div>
<section id="features"><h2>Workbook features</h2><p>Inspect, create and edit refer to the CLI. Retain means the feature survived a supported change. App covers the cited native trial. The details give its limits and the IDs of the local test files.</p>"""
    rows = features.topics()
    for group in features.search()["groups"]:
        topics = [z for z in rows if z["area"] == group["area"]]
        links = " · ".join(anchor(z["topic"], z["url"]) for z in topics)
        proof = ", ".join(group["controls"])
        terms = "".join(
            f"<div><dt>{title}</dt><dd>{badge(group[k], human(group[k]))}</dd></div>"
            for title, k in zip(ACTIONS, features.ACTIONS, strict=True)
        )
        content = f'<dl>{terms}</dl><p>{e(group["scope"])}</p><p class="small">{links}</p>'
        if proof:
            content += f'<p class="small">Controls {proof}</p>'
        yield card(
            "feature", group["area"], badge(group["author"], "Create · " + human(group["author"])), content
        )
    yield f"""</section><section id="functions"><h2>Function index</h2><p>{tested} names have at least one verified example. A passing example covers its argument shape only. The other {count - tested} names have help links. Run <code>python3 -m numbers_lab functions SUMIFS --examples</code> for all native examples and the installed signature.</p>"""
    cases = reference.trials()["cases"]
    for name, url in sorted(reference.HELP.items()):
        match = [c for c in cases if name in c["functions"]]
        tested = bool(match)
        require(tested == (name in formulas.PROVEN), "trial index mismatch")
        content = ""
        if note := reference.advisory(name):
            content += f"<p>{e(note)}</p>"
        if tested:
            item = min(
                match, key=lambda x: (not x["expression"].startswith("=" + name + "("), len(x["expression"]))
            )
            vals = [e(json.dumps(item[k], ensure_ascii=False)) for k in ("before", "after")]
            arity = ", ".join(map(str, reference.trials()["function_arities"][name]))
            content += f"<p>Argument counts seen in Numbers · {arity}</p><pre><code>{e(item['expression'])}</code></pre>"
            content += f"<p>Change <code>{e(item['input'])}</code> from 2 to 3. The saved result went from <code>{vals[0]}</code> to <code>{vals[1]}</code>.</p>"
            content += f'<p class="small">Fixture <a href="examples/{item["plan"]}.json">{item["plan"]}</a> · {e(item["sheet"])} / {e(item["table"])} / {item["cell"]}</p>'
        else:
            content += "<p>Use Numbers for this function. The compiler rejects it.</p>"
        content += f'<p class="small">{anchor("Apple help for " + name, url)}</p>'
        chip = badge("V", "Native example") if tested else badge("U", "App only")
        yield card("tested" if tested else "manual", name, chip, content)
    yield '</section><section id="concepts"><h2>Formula help</h2><p>Open the official Apple guide for syntax and argument conventions.</p>'
    for t, url in reference.data("concepts"):
        yield card("concept", t, badge("G", "Apple help"), "<p>" + anchor("Read this topic", url) + "</p>")
    yield f"""</section><footer>Search runs locally. Apple help opens in a new tab. Inspecting stored values alone cannot verify recalculation. Always edit an input, check the result and reopen the copy in Numbers.</footer></main>
<script>{JS}</script></html>"""


def outputs():
    return {"FEATURES.md": lines(matrix()) + "\n", "Guide.html": lines(html()) + "\n"}


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--check", action="store_true")
    args = cli.parse_args()
    for name, contents in outputs().items():
        dest = HERE / name
        require(not dest.is_symlink(), "unexpected symlink")
        if args.check:
            require(dest.read_text() == contents, "stale " + name)
        else:
            dest.write_text(contents, encoding="utf-8")
        print(name, len(contents.encode("utf-8")))


if __name__ == "__main__":
    os.umask(0o077)
    main()
