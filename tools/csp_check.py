#!/usr/bin/env python3
"""Strict-CSP readiness check for the built pages (stdlib only).

FAILS (exit 1) on:
  - an inline <script> (no src), including type=module/importmap; JSON data blocks are ignored
  - an inline event handler attribute (onclick=, onload=, ...)
  - a javascript: URL in href/src/action/formaction
  - 'unsafe-inline' anywhere in the page's Content-Security-Policy meta
  - in assets/*.js: setAttribute("style"|"on...") , eval(, new Function(, or a quoted on...= / style=
    inside a string (markup built in script would be blocked by a strict policy)
REPORTS SEPARATELY (exit 0 unless --strict-styles): <style> blocks and style="" attributes.
Usage: python3 tools/csp_check.py [--strict-styles] [--no-js] [--json] [--root DIR] [files...]
Default files: every *.html under the root (skipping .git and tests)."""
import json, re, sys
from html.parser import HTMLParser
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
JS_TYPES = {"", "text/javascript", "application/javascript", "application/x-javascript",
            "text/ecmascript", "application/ecmascript", "module", "importmap", "speculationrules"}
URL_ATTRS = ("href", "src", "action", "formaction", "xlink:href")
ON_RE = re.compile(r"^on[a-z]+$")


class Scan(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=False)
        self.scripts, self.handlers, self.jsurls = [], [], []
        self.style_blocks, self.style_attrs = [], []
        self.csp = None

    def _line(self):
        return self.getpos()[0]

    def handle_starttag(self, tag, attrs):
        a = {k.lower(): (v or "") for k, v in attrs}
        line = self._line()
        if tag == "meta" and a.get("http-equiv", "").lower() == "content-security-policy":
            self.csp = a.get("content", "")
        if tag == "script" and "src" not in a:
            t = a.get("type", "").strip().lower()
            if t in JS_TYPES or t.startswith("text/javascript"):
                self.scripts.append(line)
        if tag == "style":
            self.style_blocks.append(line)
        for k, v in a.items():
            if ON_RE.match(k):
                self.handlers.append((line, k))
            if k == "style":
                self.style_attrs.append(line)
            if k in URL_ATTRS and re.match(r"\s*javascript:", v, re.I):
                self.jsurls.append((line, k))

    handle_startendtag = handle_starttag


def csp_unsafe_inline(csp):
    return [d.split()[0] for d in (csp or "").split(";") if "'unsafe-inline'" in d.split()]


def scan_html(text):
    p = Scan()
    p.feed(text)
    p.close()
    fail = []
    fail += ["line %d: inline <script>" % n for n in p.scripts]
    fail += ["line %d: inline event handler %s=" % x for x in p.handlers]
    fail += ["line %d: javascript: URL in %s=" % x for x in p.jsurls]
    fail += ["CSP meta allows 'unsafe-inline' in %s" % d for d in csp_unsafe_inline(p.csp)]
    return {"fail": fail, "style_blocks": p.style_blocks, "style_attrs": p.style_attrs,
            "has_csp": p.csp is not None}


JS_RULES = [
    (re.compile(r"setAttribute\(\s*[\"'](style|on[a-z]+)[\"']", re.I), "setAttribute of style/on* (blocked by strict CSP)"),
    (re.compile(r"\beval\s*\("), "eval( (needs unsafe-eval)"),
    (re.compile(r"\bnew\s+Function\s*\("), "new Function( (needs unsafe-eval)"),
    (re.compile(r"[\"'`][^\"'`\n]*\s(style|on[a-z]+)=\\?[\"']"), "markup string with style=/on*= attribute"),
    (re.compile(r"<style[\s>]|<script[\s>]", re.I), "markup string with <style>/<script>"),
]


def scan_js(text):
    out = []
    for i, line in enumerate(text.splitlines(), 1):
        if line.lstrip().startswith("//"):
            continue
        for rx, why in JS_RULES:
            if rx.search(line):
                out.append("line %d: %s" % (i, why))
    return out


def default_pages(root):
    return sorted(p for p in root.rglob("*.html")
                  if not {".git", "tests", "node_modules"} & set(p.relative_to(root).parts))


def run(root, files, check_js=True, strict_styles=False):
    res = {"pages": {}, "js": {}, "fail": 0, "style_blocks": 0, "style_attrs": 0}
    for f in files:
        r = scan_html(f.read_text(encoding="utf-8"))
        rel = str(f.relative_to(root)) if f.is_relative_to(root) else str(f)
        res["pages"][rel] = r
        res["fail"] += len(r["fail"])
        res["style_blocks"] += len(r["style_blocks"])
        res["style_attrs"] += len(r["style_attrs"])
    if check_js and (root / "assets").is_dir():
        for f in sorted((root / "assets").glob("*.js")):
            e = scan_js(f.read_text(encoding="utf-8"))
            if e:
                res["js"][str(f.relative_to(root))] = e
                res["fail"] += len(e)
    if strict_styles:
        res["fail"] += res["style_blocks"] + res["style_attrs"]
    return res


def main(argv):
    root, files, flags = ROOT, [], set()
    it = iter(argv)
    for a in it:
        if a == "--root":
            root = Path(next(it)).resolve()
        elif a.startswith("--"):
            flags.add(a)
        else:
            files.append(Path(a).resolve())
    files = files or default_pages(root)
    res = run(root, files, "--no-js" not in flags, "--strict-styles" in flags)
    if "--json" in flags:
        print(json.dumps(res, indent=1))
    else:
        for rel, r in res["pages"].items():
            print(("FAIL " if r["fail"] else "ok   ") + rel)
            for e in r["fail"]:
                print("   " + e)
        for rel, errs in res["js"].items():
            print("FAIL " + rel)
            for e in errs:
                print("   " + e)
        print("styles (reported separately): %d <style> blocks, %d style= attributes" %
              (res["style_blocks"], res["style_attrs"]))
        for rel, r in res["pages"].items():
            if r["style_blocks"] or r["style_attrs"]:
                print("   %s: <style> lines %s; style= lines %s" % (rel, r["style_blocks"], r["style_attrs"]))
        print("%d pages, %d violations" % (len(res["pages"]), res["fail"]))
    return 1 if res["fail"] else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
