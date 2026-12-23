#!/usr/bin/env python3
"""Copy lint for the built pages (stdlib only). Rules and rationale: docs/copy-lint.md.

Rules (rule id: what it flags):
  AI_WORD         the word AI (or A.I.) in public copy
  ALT_EMPTY       <img> with missing or blank alt that is not decorative or inside a named link/button
  META_DESC       missing or empty <meta name="description"> (indexable pages)
  OG_TAGS         missing or empty og:title, og:description, og:type, og:url, og:image (indexable pages)
  DUP_TITLE       two pages share a <title>; also a missing or empty <title>
  LINK_LOCALHOST  URL pointing at localhost, 127.x, 0.0.0.0 or ::1
  LINK_HTTP       plain http:// URL (non-localhost)
  PLACEHOLDER     lorem, TODO, TBD in public copy

"Public copy" = text a visitor can see or hear: body text, <title>, alt, title=, aria-label,
placeholder=, and the description/og/twitter meta content. Not scripts, styles or HTML comments.
Pages with <meta name="robots" content="...noindex..."> skip META_DESC and OG_TAGS
(use --include-noindex to check them too).

Usage: python3 tools/copy_lint.py [--json] [--include-noindex] [paths...]
Paths may be files or directories (default: every .html under the repo root).
Exit status: 0 clean, 1 findings, 2 usage or read error."""
import json
import re
import sys
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urlsplit

ROOT = Path(__file__).resolve().parent.parent
SKIP_DIRS = {".git", "node_modules", "assets", "data", "docs", "tests", "tools"}
VOID = {"area", "base", "br", "col", "embed", "hr", "img", "input", "link", "meta",
        "param", "source", "track", "wbr"}
NO_TEXT = {"script", "style", "template"}
URL_ATTRS = {"a": "href", "area": "href", "link": "href", "script": "src", "img": "src",
             "iframe": "src", "form": "action", "source": "src", "audio": "src",
             "video": "src", "embed": "src", "object": "data"}
URL_META = {"og:url", "og:image", "og:image:url", "og:video", "og:audio", "twitter:image"}
COPY_META = {"description", "og:title", "og:description", "og:image:alt",
             "twitter:title", "twitter:description", "twitter:image:alt"}
REQUIRED_OG = ("og:title", "og:description", "og:type", "og:url", "og:image")
COPY_ATTRS = ("alt", "title", "aria-label", "placeholder")

AI_RE = re.compile(r"(?<![A-Za-z0-9])(AI|A\.I\.)(?![A-Za-z0-9])")
PLACEHOLDER_RE = re.compile(r"(?<![A-Za-z0-9])(lorem|todo|tbd)(?![A-Za-z0-9])", re.I)
LOCAL_RE = re.compile(r"^(localhost|.*\.localhost|127(\.\d{1,3}){3}|0\.0\.0\.0|::1)$", re.I)


class Entry:
    """An open element; `text` collects everything inside it."""
    def __init__(self, name, attrs):
        self.name, self.attrs, self.text = name, attrs, []


class Page(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.stack = []
        self.copy = []        # (line, where, text) public copy chunks
        self.urls = []        # (line, where, url)
        self.metas = {}       # lowercased name/property -> content (first wins)
        self.titles = []      # raw <title> texts
        self.images = []      # (line, attrs, ancestors)
        self.noindex = False
        self._title = None

    # -- helpers
    def _skipping(self):
        return any(e.name in NO_TEXT for e in self.stack)

    def handle_starttag(self, tag, attrs):
        a = {k.lower(): (v if v is not None else "") for k, v in attrs}
        line = self.getpos()[0]
        if tag == "meta":
            key = (a.get("property") or a.get("name") or "").lower()
            content = a.get("content", "")
            if key and key not in self.metas:
                self.metas[key] = content
            if key == "robots" and "noindex" in content.lower():
                self.noindex = True
            if key in COPY_META:
                self.copy.append((line, "meta " + key, content))
            if key in URL_META:
                self.urls.append((line, "meta " + key, content))
        if not self._skipping():
            for k in COPY_ATTRS:
                if k in a and a[k].strip():
                    self.copy.append((line, "%s %s=" % (tag, k), a[k]))
        if tag in URL_ATTRS and URL_ATTRS[tag] in a:
            self.urls.append((line, "%s %s=" % (tag, URL_ATTRS[tag]), a[URL_ATTRS[tag]]))
        if tag == "img":
            self.images.append((line, a, list(self.stack)))
        if tag not in VOID:
            self.stack.append(Entry(tag, a))
            if tag == "title":
                self._title = []

    def handle_startendtag(self, tag, attrs):
        self.handle_starttag(tag, attrs)
        if tag not in VOID:
            self.handle_endtag(tag)

    def handle_endtag(self, tag):
        for i in range(len(self.stack) - 1, -1, -1):
            if self.stack[i].name == tag:
                if tag == "title" and self._title is not None:
                    self.titles.append("".join(self._title))
                    self._title = None
                del self.stack[i:]
                return

    def handle_data(self, data):
        if self._skipping():
            return
        for e in self.stack:
            e.text.append(data)
        if self._title is not None:
            self._title.append(data)
        if data.strip():
            self.copy.append((self.getpos()[0], "text", data))


def _norm(s):
    return re.sub(r"\s+", " ", s).strip()


def _host(url):
    try:
        return (urlsplit(url.strip()).hostname or "")
    except ValueError:
        return ""


def _decorative_or_named(attrs, ancestors):
    if attrs.get("role", "").lower() in ("presentation", "none"):
        return True
    if attrs.get("aria-hidden", "").lower() == "true":
        return True
    for e in ancestors:
        if e.name in ("a", "button"):
            if (_norm(e.attrs.get("aria-label", "")) or _norm(e.attrs.get("title", ""))
                    or e.attrs.get("aria-labelledby", "").strip() or _norm("".join(e.text))):
                return True
    return False


def parse(text):
    p = Page()
    p.feed(text)
    p.close()
    return p


def lint_page(text, include_noindex=False):
    """Findings for one page: list of (rule, line, message). DUP_TITLE across pages is in lint_files."""
    p = parse(text)
    out = []
    for line, where, s in p.copy:
        for m in AI_RE.finditer(s):
            out.append(("AI_WORD", line, "%r in %s" % (m.group(1), where)))
        for m in PLACEHOLDER_RE.finditer(s):
            out.append(("PLACEHOLDER", line, "%r in %s" % (m.group(1), where)))
    for line, attrs, ancestors in p.images:
        if "alt" not in attrs:
            out.append(("ALT_EMPTY", line, "img has no alt attribute: %s" % attrs.get("src", "?")[:60]))
        elif not attrs["alt"].strip() and not _decorative_or_named(attrs, ancestors):
            out.append(("ALT_EMPTY", line, "img has empty alt and is not decorative or in a named link: %s" % attrs.get("src", "?")[:60]))
    for line, where, u in p.urls:
        u = u.strip()
        if not u:
            continue
        host = _host(u)
        if host and LOCAL_RE.match(host):
            out.append(("LINK_LOCALHOST", line, "%s points at %s" % (where, host)))
        elif re.match(r"(?i)http://", u):
            out.append(("LINK_HTTP", line, "%s uses http://: %s" % (where, u[:80])))
    if not p.noindex or include_noindex:
        if not _norm(p.metas.get("description", "")):
            out.append(("META_DESC", 1, "missing or empty meta description"))
        for k in REQUIRED_OG:
            if not _norm(p.metas.get(k, "")):
                out.append(("OG_TAGS", 1, "missing or empty %s" % k))
    out.sort(key=lambda f: (f[1], f[0]))
    return out, [_norm(t) for t in p.titles]


def collect(paths):
    files = []
    for raw in paths:
        pth = Path(raw)
        if pth.is_dir():
            for f in sorted(pth.rglob("*.html")):
                rel = f.relative_to(pth).parts[:-1]
                if not (SKIP_DIRS & set(rel)):
                    files.append(f)
        else:
            files.append(pth)
    return files


def lint_files(files, include_noindex=False):
    """Findings for many pages: list of dicts {rule, file, line, message}."""
    findings, titles = [], {}
    for f in files:
        page_findings, page_titles = lint_page(Path(f).read_text(encoding="utf-8", errors="replace"), include_noindex)
        for rule, line, msg in page_findings:
            findings.append({"rule": rule, "file": str(f), "line": line, "message": msg})
        t = next((x for x in page_titles if x), "")
        if not t:
            findings.append({"rule": "DUP_TITLE", "file": str(f), "line": 1, "message": "missing or empty <title>"})
        else:
            titles.setdefault(t.lower(), []).append(str(f))
    for key, group in titles.items():
        if len(group) > 1:
            for f in group:
                findings.append({"rule": "DUP_TITLE", "file": f, "line": 1,
                                 "message": "title shared with %s" % ", ".join(g for g in group if g != f)})
    findings.sort(key=lambda d: (d["file"], d["line"], d["rule"]))
    return findings


def main(argv):
    args = [a for a in argv if not a.startswith("--")]
    flags = {a for a in argv if a.startswith("--")}
    if flags - {"--json", "--include-noindex"}:
        print("unknown option: %s" % ", ".join(sorted(flags - {"--json", "--include-noindex"})), file=sys.stderr)
        return 2
    try:
        files = collect(args or [str(ROOT)])
        findings = lint_files(files, "--include-noindex" in flags)
    except OSError as e:
        print("read error: %s" % e, file=sys.stderr)
        return 2
    if "--json" in flags:
        print(json.dumps({"pages": len(files), "findings": findings}, indent=1))
    else:
        for d in findings:
            print("%s:%d  %-14s %s" % (d["file"], d["line"], d["rule"], d["message"]))
        print("%d pages, %d findings" % (len(files), len(findings)))
    return 1 if findings else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
