"""salesforce-dev-docs スキルの抽出の関数の単体テスト。

SKILL.md の唯一の ````js のブロックを取り出し、偽の location・fetch・performance・document を置いた
node で動かす。developer.salesforce.com には接続しない（実際の通信は、作業文書の test-report に記録する）。
node がなければ失敗にする（CI の Linux のジョブにも node がある）。

実行: python3 -B claude/scripts/test-salesforce-dev-docs.py
"""
import json
import re
import shutil
import subprocess
import tempfile
import time
import unittest
from pathlib import Path

SKILL = Path(__file__).resolve().parent.parent / "skills" / "salesforce-dev-docs" / "SKILL.md"
BASE = "https://developer.salesforce.com/docs/platform/object-reference/references/standard-objects/"
USER_HTML = BASE + "object-user.html"
USER_MD = BASE + "object-user.md"
ROBOTS = "https://developer.salesforce.com/robots.txt"
MD_TYPE = {"content-type": "text/markdown; charset=utf-8", "last-modified": "Fri, 18 Dec 2026 12:46:27 GMT"}

HARNESS = r"""
const fs = require('fs');
const skill = fs.readFileSync(process.argv[2], 'utf8');
const input = JSON.parse(fs.readFileSync(0, 'utf8'));
const calls = [];
const define = (k, v) => Object.defineProperty(globalThis, k, { value: v, configurable: true, writable: true });
const loc = new URL(input.location || 'https://developer.salesforce.com/robots.txt');
define('location', { href: loc.href, hostname: loc.hostname, pathname: loc.pathname });
define('fetch', async (url, opts) => {
  calls.push({ url, credentials: opts.credentials, cache: opts.cache, signal: !!opts.signal });
  const f = input.fetch || {};
  if (f.throw) throw new TypeError(f.throw);
  if (f.hang) {
    return new Promise((_, rej) => opts.signal.addEventListener('abort', () => {
      const e = new Error('aborted'); e.name = 'AbortError'; rej(e);
    }));
  }
  const status = f.status === undefined ? 200 : f.status;
  const headers = Object.fromEntries(Object.entries(f.headers || {}).map(([k, v]) => [k.toLowerCase(), v]));
  return { status, ok: status >= 200 && status < 300, url: f.url || url,
    headers: { get: (k) => (k.toLowerCase() in headers ? headers[k.toLowerCase()] : null) },
    text: async () => (f.body === undefined ? '' : f.body) };
});
define('performance', { getEntriesByType: (t) => (t === 'navigation' && input.navStatus ? [{ responseStatus: input.navStatus }] : []) });
const kids = (n) => n.childNodes.filter((c) => c.nodeType === 1);
const descendants = (n) => kids(n).flatMap((c) => [c, ...descendants(c)]);
const matches = (el, sel) => {
  if (sel === '*') return true;
  const m = /^([a-z-]+)?(?:#([\w-]+))?(?:\[(\w+)="([^"]+)"\])?$/i.exec(sel);
  if (!m) throw new Error('unsupported selector ' + sel);
  return (!m[1] || el.tagName === m[1].toUpperCase()) && (!m[2] || el.id === m[2]) && (!m[3] || el.attrs[m[3]] === m[4]);
};
const queryable = (n) => Object.assign(n, {
  querySelector: (s) => descendants(n).find((e) => matches(e, s)) || null,
  querySelectorAll: (s) => descendants(n).filter((e) => matches(e, s)),
});
const text = (n) => (n.nodeType === 3 ? n.nodeValue : n.childNodes.map(text).join(''));
const mk = (spec) => {
  if (typeof spec === 'string') return { nodeType: 3, nodeValue: spec, childNodes: [] };
  const el = queryable({ nodeType: 1, tagName: spec.tag.toUpperCase(), id: spec.id || '', attrs: spec.attrs || {},
    childNodes: (spec.children || []).map(mk) });
  el.textContent = text(el);
  if (spec.shadow) el.shadowRoot = queryable({ nodeType: 11, childNodes: spec.shadow.map(mk) });
  if (spec.assigned) el.assignedNodes = () => spec.assigned.map(mk);
  return el;
};
define('document', queryable({ nodeType: 9, title: input.title || '', childNodes: [mk({ tag: 'body', children: input.dom || [] })] }));
const main = eval('(' + skill.replace('__REQ__', () => JSON.stringify(input.req)) + ')');
main().then(
  (result) => process.stdout.write(JSON.stringify({ result, calls })),
  (e) => { process.stdout.write(JSON.stringify({ error: String((e && e.stack) || e) })); process.exitCode = 1; },
);
"""

DOC = """# User

Represents a user in your organization.

## Fields

### UserType

- **Type:** picklist
- **Description:**

  - Standard: user license. Label is **Standard**.
  - CsnOnly: user whose access is limited to Chatter. Label is **Chatter Free**.
  - Guest: unauthenticated user. Label is **Guest**.

```apex
# not a heading inside a fence
```

### `Username`

- **Type:** string

### Closing ###

Closing text.

## Usage

Usage text.
"""

DUPLICATES = """# Object

## Fields

### Description

First description.

## Related

### Description

Second description.
"""


def extract_js():
    blocks = re.findall(r"^````js\n(.*?)\n````$", SKILL.read_text(encoding="utf-8"), re.M | re.S)
    if len(blocks) != 1:
        raise AssertionError(f"SKILL.md に ````js のブロックが {len(blocks)} 個ある（1 個にする）")
    return blocks[0]


def line_of(doc, heading):
    return doc.split("\n").index(heading) + 1


class ExtractTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.node = shutil.which("node")
        if not cls.node:
            raise AssertionError("node が見つからない。このテストには node が要る")
        cls.tmp = tempfile.TemporaryDirectory()
        tmp = Path(cls.tmp.name)
        cls.harness = tmp / "harness.js"
        cls.harness.write_text(HARNESS, encoding="utf-8")
        cls.skill_js = tmp / "skill.js"
        cls.skill_js.write_text(extract_js(), encoding="utf-8")

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def run_case(self, req, **case):
        case["req"] = req
        proc = subprocess.run([self.node, str(self.harness), str(self.skill_js)], input=json.dumps(case),
                              capture_output=True, text=True, timeout=60)
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        out = json.loads(proc.stdout)
        return out["result"], out["calls"]

    def md(self, req, body=DOC, **fetch):
        fetch.setdefault("headers", MD_TYPE)
        fetch.setdefault("body", body)
        return self.run_case(dict({"url": USER_HTML, "source": "md"}, **req), fetch=fetch)

    # --- section ---

    def test_section_exact(self):
        r, calls = self.md({"mode": "section", "names": ["UserType"]})
        self.assertEqual(r["status"], "ok")
        self.assertEqual(r["tool"], "sfdocs/1")
        s = r["sections"][0]
        self.assertTrue(s["found"])
        self.assertEqual(s["matchCount"], 1)
        m = s["matches"][0]
        self.assertEqual(m["heading"], f"{line_of(DOC, '### UserType')}: ### UserType")
        self.assertEqual(m["path"], "User > Fields")
        self.assertTrue(m["text"].startswith("### UserType\n"))
        self.assertIn("CsnOnly", m["text"])
        self.assertIn("# not a heading inside a fence", m["text"])
        self.assertNotIn("Username", m["text"])
        self.assertFalse(m["truncated"])
        self.assertNotIn("nextOffset", m)
        self.assertEqual(m["chars"], len(m["text"]))

    def test_section_case_insensitive_and_markup(self):
        r, _ = self.md({"mode": "section", "names": ["usertype", "Username", "closing"]})
        found = {s["name"]: s for s in r["sections"]}
        self.assertTrue(found["usertype"]["found"])
        self.assertEqual(found["Username"]["matches"][0]["heading"], f"{line_of(DOC, '### `Username`')}: ### `Username`")
        self.assertEqual(found["closing"]["matches"][0]["heading"], f"{line_of(DOC, '### Closing ###')}: ### Closing")

    def test_section_not_found_with_suggestions(self):
        r, _ = self.md({"mode": "section", "names": ["NoSuchField", "Type"]})
        missing, partial = r["sections"]
        self.assertEqual(r["status"], "ok")
        self.assertFalse(missing["found"])
        self.assertEqual(missing["suggestions"], [])
        self.assertFalse(partial["found"])
        self.assertEqual(partial["suggestions"], [f"{line_of(DOC, '### UserType')}: ### UserType"])

    def test_section_levels(self):
        r, _ = self.md({"mode": "section", "names": ["Fields", "User"]})
        fields, user = (s["matches"][0] for s in r["sections"])
        self.assertIn("### UserType", fields["text"])
        self.assertIn("Closing text.", fields["text"])
        self.assertNotIn("## Usage", fields["text"])
        self.assertEqual(user["path"], "")
        self.assertEqual(user["chars"], r["totalChars"])

    def test_section_duplicates(self):
        r, _ = self.md({"mode": "section", "names": ["Description"]}, body=DUPLICATES)
        s = r["sections"][0]
        self.assertEqual(s["matchCount"], 2)
        self.assertEqual([m["path"] for m in s["matches"]], ["Object > Fields", "Object > Related"])
        self.assertIn("First description.", s["matches"][0]["text"])
        self.assertNotIn("Second", s["matches"][0]["text"])

    def test_section_truncation_and_offset(self):
        long = "# Doc\n\n## Long\n\n" + "x" * 2500 + "\n\n## Next\n"
        req = {"mode": "section", "names": ["Long"], "maxChars": 1000}
        r, _ = self.md(req, body=long)
        m = r["sections"][0]["matches"][0]
        self.assertTrue(m["truncated"])
        self.assertEqual(len(m["text"]), 1000)
        self.assertEqual(m["nextOffset"], 1000)
        parts = [m["text"]]
        while m["truncated"]:
            r, _ = self.md(dict(req, offset=m["nextOffset"]), body=long)
            m = r["sections"][0]["matches"][0]
            parts.append(m["text"])
        self.assertEqual("".join(parts), "## Long\n\n" + "x" * 2500 + "\n")

    def test_section_budget_is_split_between_names(self):
        long = "# Doc\n\n## A\n\n" + "a" * 3000 + "\n\n## B\n\n" + "b" * 3000 + "\n"
        r, _ = self.md({"mode": "section", "names": ["A", "B"], "maxChars": 1000}, body=long)
        self.assertEqual([len(s["matches"][0]["text"]) for s in r["sections"]], [500, 500])

    def test_max_chars_is_clamped(self):
        long = "# Doc\n\n## Big\n\n" + "y" * 70000 + "\n"
        r, _ = self.md({"mode": "section", "names": ["Big"], "maxChars": 10 ** 9}, body=long)
        self.assertEqual(len(r["sections"][0]["matches"][0]["text"]), 60000)
        r, _ = self.md({"mode": "section", "names": ["Big"], "maxChars": 1}, body=long)
        self.assertEqual(len(r["sections"][0]["matches"][0]["text"]), 1000)

    # --- search / outline ---

    def test_search(self):
        r, _ = self.md({"mode": "search", "query": "csnonly"})
        self.assertEqual(r["totalHits"], 1)
        hit = r["hits"][0]
        self.assertEqual(hit["heading"], f"{line_of(DOC, '### UserType')}: ### UserType")
        self.assertTrue(hit["text"].startswith("- CsnOnly:"))
        self.assertEqual(DOC.split("\n")[hit["line"] - 1].strip(), hit["text"])
        r, _ = self.md({"mode": "search", "query": "AutomatedProcess"})
        self.assertEqual((r["status"], r["totalHits"], r["hits"]), ("ok", 0, []))

    def test_search_paging(self):
        body = "# Doc\n\n" + "\n".join(f"hit {i}" for i in range(120)) + "\n"
        r, _ = self.md({"mode": "search", "query": "hit"}, body=body)
        self.assertEqual((r["totalHits"], len(r["hits"]), r["truncated"], r["nextOffset"]), (120, 50, True, 50))
        r, _ = self.md({"mode": "search", "query": "hit", "offset": 100}, body=body)
        self.assertEqual((len(r["hits"]), r["truncated"]), (20, False))
        self.assertEqual(r["hits"][0]["text"], "hit 100")

    def test_outline_ignores_fences(self):
        r, _ = self.md({"mode": "outline", "depth": 2})
        self.assertEqual(r["outline"], [f"{line_of(DOC, h)}: {h}" for h in ("# User", "## Fields", "## Usage")])
        self.assertEqual(r["headingCount"], 6)
        self.assertEqual(r["title"], "User")
        r, _ = self.md({"mode": "outline"})
        self.assertNotIn("not a heading", json.dumps(r["outline"]))
        self.assertEqual(r["outlineCount"], 6)

    def test_fence_closes_only_with_enough_marks(self):
        body = "# Doc\n\n````md\n```\n# not a heading\n```\n````\n\n## Real\n\nText.\n"
        r, _ = self.md({"mode": "outline"}, body=body)
        self.assertEqual([x.split(": ", 1)[1] for x in r["outline"]], ["# Doc", "## Real"])
        body = "# Doc\n\n```js\n``` not a close\n# not a heading\n```\n\n## Real\n"
        r, _ = self.md({"mode": "outline"}, body=body)
        self.assertEqual([x.split(": ", 1)[1] for x in r["outline"]], ["# Doc", "## Real"])

    def test_search_excerpt_contains_match(self):
        line = "a" * 500 + " NEEDLE " + "b" * 300
        r, _ = self.md({"mode": "search", "query": "needle"}, body="# Doc\n\n" + line + "\n")
        hit = r["hits"][0]
        self.assertIn("NEEDLE", hit["text"])
        self.assertEqual(len(hit["text"]), 240)
        self.assertEqual(hit["lineChars"], len(line))
        self.assertEqual(line[hit["start"]:hit["start"] + 240], hit["text"])
        r, _ = self.md({"mode": "search", "query": "end"}, body="# Doc\n\n" + "c" * 400 + " end\n")
        self.assertTrue(r["hits"][0]["text"].endswith(" end"))

    def test_search_respects_max_chars(self):
        body = "# Doc\n\n" + "\n".join(f"hit {i:03d} " + "w" * 230 for i in range(30)) + "\n"
        r, _ = self.md({"mode": "search", "query": "hit", "maxChars": 1000}, body=body)
        self.assertLess(len(r["hits"]), 50)
        self.assertLessEqual(sum(len(json.dumps(h)) for h in r["hits"]), 1000)
        seen = list(r["hits"])
        while r["truncated"]:
            r, _ = self.md({"mode": "search", "query": "hit", "maxChars": 1000, "offset": r["nextOffset"]}, body=body)
            self.assertTrue(r["hits"])
            seen += r["hits"]
        self.assertEqual([h["line"] for h in seen], list(range(3, 33)))

    def test_paging_always_moves_forward(self):
        body = "# Doc\n\n## " + "h" * 1500 + "\n\n## Next\n"
        r, _ = self.md({"mode": "outline", "maxChars": 1000, "offset": 1}, body=body)
        self.assertEqual((len(r["outline"]), r["nextOffset"]), (1, 2))
        r, _ = self.md({"mode": "section", "names": [f"n{i}" for i in range(1500)] + ["Next"], "maxChars": 1000}, body=body)
        m = r["sections"][-1]["matches"][0]
        self.assertEqual((m["text"], m["nextOffset"]), ("#", 1))

    def test_outline_paging(self):
        body = "# Doc\n\n" + "\n\n".join(f"## Heading number {i:03d}" for i in range(200)) + "\n"
        r, _ = self.md({"mode": "outline", "maxChars": 1000}, body=body)
        self.assertTrue(r["truncated"])
        self.assertLessEqual(sum(len(x) + 1 for x in r["outline"]), 1000)
        seen = list(r["outline"])
        while r["truncated"]:
            r, _ = self.md({"mode": "outline", "maxChars": 1000, "offset": r["nextOffset"]}, body=body)
            seen += r["outline"]
        self.assertEqual(len(seen), 201)
        self.assertEqual(len(set(seen)), 201)

    # --- URL と取得 ---

    def test_md_url_and_fetch_options(self):
        cases = {
            USER_HTML: USER_MD,
            USER_HTML + "?q=1#UserType": USER_MD,
            USER_MD: USER_MD,
            "https://developer.salesforce.com/docs/atlas.en-us.api_rest.meta/api_rest/intro_rest.htm":
                "https://developer.salesforce.com/docs/atlas.en-us.api_rest.meta/api_rest/intro_rest.md",
        }
        for url, expected in cases.items():
            with self.subTest(url=url):
                r, calls = self.md({"url": url, "mode": "outline"})
                self.assertEqual(r["status"], "ok")
                self.assertEqual(r["mdUrl"], expected)
                self.assertEqual(calls, [{"url": expected, "credentials": "omit", "cache": "no-store", "signal": True}])
                self.assertEqual(r["contentType"], MD_TYPE["content-type"])
                self.assertEqual(r["lastModified"], MD_TYPE["last-modified"])

    def test_redirect_reports_final_url(self):
        final = "https://developer.salesforce.com/docs/platform/api-rest/guide/intro-rest.md"
        r, _ = self.md({"url": "https://developer.salesforce.com/docs/atlas.en-us.api_rest.meta/api_rest/intro_rest.htm",
                        "mode": "outline"}, url=final)
        self.assertEqual((r["status"], r["finalUrl"]), ("ok", final))

    def test_off_site_redirect_is_not_read(self):
        r, _ = self.md({"mode": "outline"}, url="https://docs.example.com/object-user.md")
        self.assertEqual((r["status"], r["finalUrl"]), ("off-site", "https://docs.example.com/object-user.md"))
        self.assertNotIn("outline", r)
        self.assertNotIn("totalChars", r)
        r, _ = self.md({"mode": "outline"}, url="http://developer.salesforce.com/x.md")
        self.assertEqual(r["status"], "off-site")

    def test_llms_index(self):
        url = "https://developer.salesforce.com/docs/llms-platform-apex.txt"
        body = "# Platform Apex\n\n- [Dynamic SOQL](https://developer.salesforce.com/docs/x/apex-dynamic-soql.md)\n"
        r, calls = self.md({"url": url, "mode": "search", "query": "dynamic soql"}, body=body,
                           headers={"content-type": "text/plain; charset=utf-8"})
        self.assertEqual((r["status"], r["totalHits"], calls[0]["url"]), ("ok", 1, url))
        r, _ = self.md({"url": url, "mode": "outline"}, headers={"content-type": "text/html"})
        self.assertEqual(r["status"], "no-markdown")

    def test_bad_urls_do_not_fetch(self):
        cases = {
            "https://help.salesforce.com/s/articleView?id=sf.x.htm": "bad-url",
            "http://developer.salesforce.com/docs/a.html": "bad-url",
            "https://developer.salesforce.com.example.com/docs/a.html": "bad-url",
            "https://developer.salesforce.com:8443/docs/a.html": "bad-url",
            "https://user@developer.salesforce.com/docs/a.html": "bad-url",
            "not a url": "bad-url",
            "https://developer.salesforce.com/docs/platform/lwc/guide": "no-md-url",
            "https://developer.salesforce.com/docs/a.pdf": "no-md-url",
        }
        for url, status in cases.items():
            with self.subTest(url=url):
                r, calls = self.md({"url": url, "mode": "outline"})
                self.assertEqual(r["status"], status)
                self.assertEqual(calls, [])

    def test_bad_requests(self):
        cases = [
            {"source": "x", "mode": "outline"},
            {"mode": "outline"},
            {"source": "md", "mode": "x"},
            {"source": "md"},
            {"source": "md", "mode": "section"},
            {"source": "md", "mode": "section", "names": ["", "  "]},
            {"source": "md", "mode": "section", "names": "UserType"},
            {"source": "md", "mode": "search"},
            {"source": "md", "mode": "search", "query": "   "},
        ]
        for req in cases:
            with self.subTest(req=req):
                r, calls = self.run_case(dict({"url": USER_HTML}, **req), fetch={})
                self.assertEqual(r["status"], "bad-request")
                self.assertEqual(calls, [])
        r, _ = self.run_case(None)
        self.assertEqual(r["status"], "bad-request")

    def test_wrong_page(self):
        r, calls = self.run_case({"url": USER_HTML, "source": "md", "mode": "outline"},
                                 location="https://help.salesforce.com/s/", fetch={})
        self.assertEqual((r["status"], r["pageUrl"], calls), ("wrong-page", "https://help.salesforce.com/s/", []))

    def test_http_statuses(self):
        cases = [
            ({"status": 403, "headers": {"content-type": "text/html"}}, "http-error"),
            ({"status": 429}, "http-error"),
            ({"status": 500}, "http-error"),
            ({"status": 404, "headers": {"content-type": "text/html"}}, "not-found"),
            ({"status": 200, "headers": {"content-type": "text/html; charset=utf-8"}, "body": "<html></html>"},
             "no-markdown"),
            ({"status": 200, "headers": {}, "body": DOC}, "no-markdown"),
            ({"status": 200, "body": ""}, "empty"),
            ({"status": 200, "body": " \n\n "}, "empty"),
        ]
        for fetch, status in cases:
            with self.subTest(fetch=fetch):
                fetch.setdefault("headers", MD_TYPE)
                r, _ = self.run_case({"url": USER_HTML, "source": "md", "mode": "outline"}, fetch=fetch)
                self.assertEqual(r["status"], status)
                self.assertEqual(r["httpStatus"], fetch["status"])
                self.assertNotIn("outline", r)

    def test_timeout_and_network_error(self):
        start = time.monotonic()
        r, _ = self.run_case({"url": USER_HTML, "source": "md", "mode": "outline", "timeoutMs": 100}, fetch={"hang": True})
        self.assertEqual(r["status"], "timeout")
        self.assertLess(time.monotonic() - start, 10)
        r, _ = self.run_case({"url": USER_HTML, "source": "md", "mode": "outline"}, fetch={"throw": "Failed to fetch"})
        self.assertEqual(r["status"], "network-error")
        self.assertIn("Failed to fetch", r["error"])

    # --- dom ---

    DOM = [{"tag": "div", "shadow": [
        {"tag": "nav", "children": [{"tag": "h2", "children": ["Navigation"]}]},
        {"tag": "main", "id": "maincontent", "children": [
            {"tag": "h1", "children": ["User"]},
            {"tag": "p", "children": ["Represents   a user."]},
            {"tag": "doc-section", "shadow": [
                {"tag": "h2", "children": ["Fields"]},
                {"tag": "slot", "assigned": [
                    {"tag": "h3", "children": ["UserType"]},
                    {"tag": "p", "children": ["CsnOnly: Chatter Free. " + "z" * 200]},
                ]},
            ], "children": ["light text is only reached through the slot"]},
            {"tag": "pre", "children": ["# comment in code\nSELECT Id FROM User\n"]},
            {"tag": "script", "children": ["var x = '# not text';"]},
        ]},
    ]}]

    def dom(self, req, **case):
        case.setdefault("location", USER_HTML)
        case.setdefault("navStatus", 200)
        case.setdefault("dom", self.DOM)
        case.setdefault("title", "User | Salesforce Developers")
        return self.run_case(dict({"url": USER_HTML, "source": "dom"}, **req), **case)

    def test_dom_shadow_and_slot(self):
        r, calls = self.dom({"mode": "section", "names": ["UserType"]})
        self.assertEqual(calls, [])
        self.assertEqual((r["status"], r["httpStatus"], r["pageUrl"], r["redirected"]), ("ok", 200, USER_HTML, False))
        self.assertEqual((r["title"], r["root"]), ("User", "main#maincontent"))
        m = r["sections"][0]["matches"][0]
        self.assertEqual(m["path"], "User > Fields")
        self.assertIn("CsnOnly: Chatter Free.", m["text"])
        self.assertIn("```\n# comment in code\nSELECT Id FROM User\n```", m["text"])
        r, _ = self.dom({"mode": "outline"})
        self.assertEqual([x.split(": ", 1)[1] for x in r["outline"]], ["# User", "## Fields", "### UserType"])
        r, _ = self.dom({"mode": "search", "query": "a user"})
        self.assertEqual(r["hits"][0]["text"], "Represents a user.")
        for absent in ("Navigation", "not text", "light text"):
            r, _ = self.dom({"mode": "search", "query": absent})
            self.assertEqual(r["totalHits"], 0, absent)

    def test_dom_prefers_doc_content(self):
        atlas = [{"tag": "main", "children": [{"tag": "p", "children": ["site chrome " * 30]}]},
                 {"tag": "doc-content", "children": [{"tag": "h1", "children": ["Apex 開発者ガイド"]},
                                                      {"tag": "p", "children": ["本文。" * 80]}]}]
        r, _ = self.dom({"mode": "outline"}, dom=atlas)
        self.assertEqual((r["status"], r["outline"], r["root"]), ("ok", ["1: # Apex 開発者ガイド"], "doc-content"))
        self.assertNotIn("site chrome", json.dumps(r, ensure_ascii=False))

    def test_dom_statuses(self):
        for nav, status in ((404, "not-found"), (403, "http-error"), (500, "http-error")):
            with self.subTest(nav=nav):
                r, _ = self.dom({"mode": "outline"}, navStatus=nav)
                self.assertEqual((r["status"], r["httpStatus"]), (status, nav))
        start = time.monotonic()
        r, _ = self.dom({"mode": "outline", "timeoutMs": 100}, dom=[{"tag": "div", "children": ["no main here"]}])
        self.assertEqual(r["status"], "no-content")
        self.assertLess(time.monotonic() - start, 10)
        r, _ = self.dom({"mode": "outline", "timeoutMs": 100}, dom=[{"tag": "main", "children": [" "]}])
        self.assertEqual(r["status"], "no-content")

    def test_dom_short_page_is_returned_after_wait(self):
        short = [{"tag": "main", "children": [{"tag": "h1", "children": ["Short"]}]}]
        r, _ = self.dom({"mode": "outline", "timeoutMs": 100}, dom=short)
        self.assertEqual((r["status"], r["outline"], r["root"]), ("ok", ["1: # Short"], "main"))

    def test_dom_generic_root_waits_for_deadline(self):
        shell = [{"tag": "main", "children": [{"tag": "p", "children": ["Loading the page and site links. " * 10]}]}]
        start = time.monotonic()
        r, _ = self.dom({"mode": "search", "query": "UserType", "timeoutMs": 1000}, dom=shell)
        self.assertGreaterEqual(time.monotonic() - start, 1.0)
        self.assertEqual((r["status"], r["root"], r["totalHits"]), ("ok", "main", 0))

    def test_dom_wrong_page_and_redirect(self):
        r, _ = self.dom({"mode": "outline"}, location=ROBOTS)
        self.assertEqual((r["status"], r["pageUrl"]), ("wrong-page", ROBOTS))
        r, _ = self.dom({"mode": "outline"}, location=BASE + "object-account.html")
        self.assertEqual((r["status"], r["redirected"]), ("ok", True))


if __name__ == "__main__":
    unittest.main()
