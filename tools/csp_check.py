#!/usr/bin/env python3
"""Strict-CSP readiness check for the built pages (stdlib only).

FAILS (exit 1) on:
  - an inline <script> (no src attribute; JSON data blocks such as application/json are not code and are only noted)
  - an inline event handler attribute (onclick=, onload=, ...)
  - a javascript: URL in href/src/action/formaction
  - a CSP meta that allows inline script ('unsafe-inline' or 'unsafe-eval' reaching script-src), or no CSP meta at all
REPORTS SEPARATELY (does not fail unless --strict-style): <style> blocks, style="" attributes,
  and 'unsafe-inline' reaching style-src-elem / style-src-attr.

Usage: python3 tools/csp_check.py [--strict-style] [--json] [paths...]
  paths: .html files or directories; default is every .html under the repo root.
Exit codes: 0 clean, 1 violations, 2 usage error.
"""
import json
import re
import sys
from html.parser import HTMLParser
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SKIP_DIRS = {".git", "node_modules"}
# <script type=...> values that are data, not executed code
DATA_TYPES = {"application/json", "application/ld+json", "text/template", "text/html", "text/plain"}
URL_ATTRS = ("href", "src", "action", "formaction", "data", "xlink:href")
HANDLER_RE = re.compile(r"^on[a-z]+$")


class Scan(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=False)
        self.scripts = []        # (line, snippet) inline executable scripts
        self.data_blocks = []    # (line, type) inline non-executable data blocks
        self.handlers = []       # (line, tag, attr)
        self.js_urls = []        # (line, tag, attr)
        self.style_blocks = []   # (line,)
        self.style_attrs = []    # (line, tag, value)
        self.csp = []            # content of every CSP meta
        self._open = None        # currently open inline <script>: [line, type, text]

    def handle_starttag(self, tag, attrs):
        a = {k.lower(): (v or "") for k, v in attrs}
        line = self.getpos()[0]
        if tag == "meta" and a.get("http-equiv", "").lower() == "content-security-policy":
            self.csp.append(a.get("content", ""))
        if tag == "script" and "src" not in a:
            self._open = [line, a.get("type", "").strip().lower(), ""]
        if tag == "style":
            self.style_blocks.append((line,))
        for k, v in a.items():
            if HANDLER_RE.match(k):
                self.handlers.append((line, tag, k))
            if k == "style":
                self.style_attrs.append((line, tag, v))
            if k in URL_ATTRS and re.sub(r"[\s\x00-\x1f]", "", v).lower().startswith("javascript:"):
                self.js_urls.append((line, tag, k))

    def handle_startendtag(self, tag, attrs):
        # <script/> is not self-closing in HTML; treat like a start tag and close it
        self.handle_starttag(tag, attrs)
        if tag == "script":
            self.handle_endtag("script")

    def handle_data(self, data):
        if self._open is not None:
            self._open[2] += data

    def handle_endtag(self, tag):
        if tag == "script" and self._open is not None:
            line, typ, text = self._open
            self._open = None
            if typ in DATA_TYPES or typ.endswith("+json"):
                self.data_blocks.append((line, typ))
            else:
                self.scripts.append((line, " ".join(text.split())[:60]))


def parse_csp(content):
    """Return {directive: [tokens]}; first occurrence wins, as in browsers."""
    out = {}
    for part in content.split(";"):
        toks = part.split()
        if toks and toks[0].lower() not in out:
            out[toks[0].lower()] = toks[1:]
    return out


def effective(d, name):
    """Value of a fetch directive after fallback (specific -> script-src/style-src -> default-src)."""
    chain = {
        "script-src-elem": ["script-src-elem", "script-src", "default-src"],
        "script-src-attr": ["script-src-attr", "script-src", "default-src"],
        "style-src-elem": ["style-src-elem", "style-src", "default-src"],
        "style-src-attr": ["style-src-attr", "style-src", "default-src"],
    }[name]
    for n in chain:
        if n in d:
            return n, d[n]
    return None, None


def analyse(text, strict_style=False):
    """Return dict with 'errors' (fail), 'style' (reported), 'notes'."""
    s = Scan()
    s.feed(text)
    s.close()
    errors, style, notes = [], [], []
    for line, snip in s.scripts:
        errors.append("line %d: inline <script>%s" % (line, (" " + snip) if snip else " (empty)"))
    for line, tag, attr in s.handlers:
        errors.append("line %d: inline handler %s= on <%s>" % (line, attr, tag))
    for line, tag, attr in s.js_urls:
        errors.append("line %d: javascript: URL in %s= on <%s>" % (line, attr, tag))
    if not s.csp:
        errors.append("missing CSP meta")
    for c in s.csp:
        d = parse_csp(c)
        for name in ("script-src-elem", "script-src-attr"):
            src, toks = effective(d, name)
            if toks is None:
                errors.append("CSP has no script-src or default-src")
                break
            low = [t.lower() for t in toks]
            if "'unsafe-inline'" in low:
                errors.append("CSP %s (via %s) allows 'unsafe-inline'" % (name, src))
            if "'unsafe-eval'" in low:
                errors.append("CSP %s (via %s) allows 'unsafe-eval'" % (name, src))
        for name in ("style-src-elem", "style-src-attr"):
            src, toks = effective(d, name)
            if toks is not None and "'unsafe-inline'" in [t.lower() for t in toks]:
                style.append("CSP %s (via %s) allows 'unsafe-inline'" % (name, src))
    # de-duplicate (the same directive can be reported for elem and attr)
    errors = list(dict.fromkeys(errors))
    for (line,) in s.style_blocks:
        style.append("line %d: <style> block" % line)
    for line, tag, v in s.style_attrs:
        style.append("line %d: style attribute on <%s>: %s" % (line, tag, v[:50]))
    for line, typ in s.data_blocks:
        notes.append("line %d: inline data block (%s), not executable" % (line, typ))
    if strict_style:
        errors += ["style: " + m for m in style]
    return {
        "errors": errors,
        "style": style,
        "notes": notes,
        "counts": {
            "inline_scripts": len(s.scripts),
            "inline_handlers": len(s.handlers),
            "javascript_urls": len(s.js_urls),
            "style_blocks": len(s.style_blocks),
            "style_attrs": len(s.style_attrs),
            "data_blocks": len(s.data_blocks),
        },
    }


def collect(paths):
    files = []
    for p in paths:
        p = Path(p)
        if p.is_dir():
            files += sorted(f for f in p.rglob("*.html") if not (SKIP_DIRS & set(f.relative_to(p).parts)))
        else:
            files.append(p)
    return files


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    flags = {a for a in argv if a.startswith("--")}
    unknown = flags - {"--strict-style", "--json"}
    if unknown:
        print("usage: csp_check.py [--strict-style] [--json] [paths...]  (unknown: %s)" % ", ".join(sorted(unknown)), file=sys.stderr)
        return 2
    paths = [a for a in argv if not a.startswith("--")] or [ROOT]
    files = collect(paths)
    if not files:
        print("no .html files found", file=sys.stderr)
        return 2
    results, bad = {}, 0
    for f in files:
        try:
            r = analyse(f.read_text(encoding="utf-8"), "--strict-style" in flags)
        except (OSError, UnicodeDecodeError) as e:
            print("cannot read %s: %s" % (f, e), file=sys.stderr)
            return 2
        results[str(f)] = r
        bad += len(r["errors"])
    if "--json" in flags:
        print(json.dumps(results, indent=2, sort_keys=True))
    else:
        tot = dict.fromkeys(next(iter(results.values()))["counts"], 0)
        for name, r in results.items():
            try:
                shown = str(Path(name).resolve().relative_to(ROOT))
            except ValueError:
                shown = name
            print(("FAIL " if r["errors"] else "ok   ") + shown)
            for e in r["errors"]:
                print("   " + e)
            for k, v in r["counts"].items():
                tot[k] += v
        print("--- style (reported separately%s) ---" % (", counted as failures" if "--strict-style" in flags else ", not a failure"))
        for name, r in results.items():
            if r["style"]:
                try:
                    shown = str(Path(name).resolve().relative_to(ROOT))
                except ValueError:
                    shown = name
                print(shown)
                for m in r["style"]:
                    print("   " + m)
        print("%d pages, %d violations; totals: %s" % (len(files), bad, ", ".join("%s=%d" % kv for kv in tot.items())))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
