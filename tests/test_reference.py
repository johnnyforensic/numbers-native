"""Portable checks of the help links, route coverage and offline search."""

import json
import shutil
import subprocess
from base64 import b64encode
from hashlib import sha256
from html.parser import HTMLParser
from unittest import TestCase, skipUnless

import build_reference as guide
from numbers_lab import features, reference
from tests.test_workbooks import TempLab


class Cards(HTMLParser):
    def __init__(self):
        super().__init__()
        self.groups = []
        self.links = []
        self.scripts = []
        self.in_script = False
        self.card = None

    def handle_starttag(self, tag, attrs):
        attr = dict(attrs)
        if tag == "script":
            self.in_script = True
            self.scripts.append("")
        if tag == "a":
            self.links.append(attr["href"])
        if tag == "section":
            self.groups.append(dict(id=attr["id"], children=[]))
        if tag == "details":
            self.card = dict(dataset={"kind": attr["data-kind"]}, textContent="")
            self.groups[-1]["children"].append(self.card)

    def handle_endtag(self, tag):
        if tag == "details":
            self.card = None
        if tag == "script":
            self.in_script = False

    def handle_data(self, data):
        if self.card:
            self.card["textContent"] += data
        if self.in_script:
            self.scripts[-1] += data


class OfflineGuide(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.html = (guide.HERE / "Guide.html").read_text()
        cls.cards = Cards()
        cls.cards.feed(cls.html)

    def test_regenerate(self):
        for name, data in guide.outputs().items():
            self.assertEqual(
                sha256(data.encode()).digest(), sha256((guide.HERE / name).read_bytes()).digest(), name
            )

    def test_script_integrity(self):
        self.assertEqual(self.cards.scripts, [guide.JS])
        digest = b64encode(sha256(guide.JS.encode()).digest()).decode()
        self.assertIn("script-src 'sha256-" + digest + "'", self.html)
        self.assertIn("default-src 'none'", self.html)

    def test_guide_links(self):
        required = set(reference.HELP.values()) | {
            u for name in ("guide", "concepts") for _, u in reference.data(name)
        }
        urls = [u for u in self.cards.links if "://" in u]
        self.assertEqual(len(urls), 174 + 16 + 355)
        self.assertEqual(set(urls), required)
        self.assertTrue(all(u.startswith("https://support.apple.com/guide/") for u in urls))
        self.assertFalse(any("file:" in u or "/Users/" in u for u in self.cards.links))

    def test_example_links(self):
        paths = {u for u in self.cards.links if u.startswith("examples/")}
        self.assertEqual(paths, {"examples/" + s["plan"] + ".json" for s in reference.trials()["cases"]})
        self.assertTrue(all((guide.HERE / u).is_file() for u in paths))

    def test_counts(self):
        n = [len(s["children"]) for s in self.cards.groups]
        self.assertEqual(n, [len(features.GROUPS), 355, 16])
        self.assertEqual(sum(z["dataset"]["kind"] == "tested" for z in self.cards.groups[1]["children"]), 331)

    def test_every_native_claim_has_control(self):
        for row in features.topics():
            if any(row[k] == "V" for k in features.ACTIONS):
                self.assertTrue(row["controls"], row["topic"])

    @skipUnless(shutil.which("node"), "Optional Node runtime for the search logic check")
    def test_search_logic(self):
        # Pure JavaScript smoke test of the embedded filter. No browser and no network.
        sample = (
            """
const sectionsForTest=JSON.parse(require('fs').readFileSync(0,'utf8'));
const assert=require('assert').strict;
for(const group of sectionsForTest)group.querySelectorAll=s=>group.children;
const fields={};
for(const k of ['#q','#count','#scope','#clear'])fields[k]={value:'',addEventListener(event,fn){this[event]=fn},focus(){this.focused=true}};
const document={querySelectorAll:s=>sectionsForTest,querySelector:s=>fields[s]};
"""
            + guide.JS
            + """
function check(input,kind){
 q.value=input;mode.value=kind;q.input();mode.change();
 return sections.flatMap(g=>g.children.filter(el=>!el.hidden));
}
assert.equal(check('','functions').length,355);
assert.equal(check('','manual').length,24);
assert.equal(check('','tested').length,331);
assert.equal(check('SUMIfS','tested').some(row=>row.textContent.startsWith('SUMIFS')),true);
assert.equal(check('refresh pivot','feature').some(row=>row.textContent.includes('Pivot cache refresh')),true);
assert.equal(check('no-result-tt999','').length,0);
assert.equal(count.textContent.startsWith('No matches'),true);
fields['#clear'].click();
assert.equal(q.focused,true);
assert.equal(sections.some(s=>s.hidden),false);
"""
        )
        result = subprocess.run(
            [shutil.which("node"), "-e", sample],
            input=json.dumps(self.cards.groups).encode(),
            capture_output=True,
            timeout=10,
        )
        self.assertEqual(result.returncode, 0, result.stderr[:500])


class FunctionCLI(TempLab):
    def test_concepts(self):
        self.assertEqual(self.cli("functions", "--concepts")["count"], 16)
        self.assertEqual(
            self.cli("functions", "--concepts", "refer")["topics"][0]["topic"], "Cell references"
        )
        self.assertFalse(self.cli("functions", "--concepts", "--manual-only", expected=2)["ok"])

    def test_function_name_and_filters(self):
        self.assertEqual(self.cli("functions", "sumifs", "--examples")["native_trial_arity"], [5])
        self.assertEqual(self.cli("functions", "--manual-only")["count"], 24)
        self.assertEqual(self.cli("functions", "--writable")["count"], 331)

    def test_capabilities(self):
        singular = self.cli("capabilities", "pivot", "--tasks")
        plural = self.cli("capabilities", "pivots", "--tasks")
        self.assertEqual(singular, plural)
        self.assertEqual([row["n"] for row in plural["tasks"]], [59, 60, 61, 62, 63, 64, 66])
        self.assertEqual(plural["matches"], 7)
        self.assertIn("trace", plural["tasks"][-1]["scope"])
        self.assertEqual(self.cli("capabilities", "quick totals", "--tasks")["tasks"][0]["app"], "G")
        self.assertEqual(self.cli("capabilities", "png", "--tasks")["tasks"][0]["n"], 116)
        self.assertEqual(self.cli("capabilities", "movement", "--tasks")["tasks"][0]["n"], 32)
