#!/usr/bin/env python3
"""Copy lint for the built (static) pages of survivesproduction.com.

Stdlib only. Reads HTML files, never edits them.

Usage:
    python3 tools/copy_lint.py                 # lint every *.html under the repo root
    python3 tools/copy_lint.py index.html ...  # lint given files or folders
    python3 tools/copy_lint.py --json          # machine readable output
Exit code: 0 no findings, 1 findings, 2 usage or read error.

Rules (id: what it flags). See docs/copy-lint.md.
    ai-word            the word "AI" in public copy (visible text, title, meta, alt, aria-label)
    img-alt            <img> with a missing or empty alt, unless marked decorative
    meta-description   no <meta name="description"> or an empty one
    og-tags            missing or empty og:title, og:description, og:image, og:url, og:type
    duplicate-title    two pages share the same <title>
    bad-link           href/src/action pointing at localhost or any http:// URL
    placeholder        lorem, TODO or TBD in copy or in an HTML comment

Pages with <meta name="robots" content="noindex"> (redirect stubs) are exempt
from meta-description and og-tags only.
"""
import argparse
import json
import os
import re
import sys
from html.parser import HTMLParser

REQUIRED_OG = ("og:title", "og:description", "og:image", "og:url", "og:type")
AI_RE = re.compile(r"\bAI\b")  # case sensitive: "ai" in other words is not a hit
PLACEHOLDER_RE = re.compile(r"\b(lorem(?:\s+ipsum)?|TODO|TBD)\b", re.IGNORECASE)
LOCAL_RE = re.compile(r"^(?:https?:)?//(?:localhost|127\.0\.0\.1|0\.0\.0\.0|\[::1\])(?:[:/?#]|$)", re.IGNORECASE)
HTTP_RE = re.compile(r"^http://", re.IGNORECASE)
LINK_ATTRS = ("href", "src", "action", "poster", "data-src")
SKIP_TEXT_TAGS = ("script", "style", "noscript", "template")
SKIP_DIRS = {".git", "node_modules", ".claude"}


class Finding:
    def __init__(self, path, rule, line, message, excerpt=""):
        self.path, self.rule, self.line = path, rule, line
        self.message, self.excerpt = message, excerpt

    def as_dict(self):
        return {"file": self.path, "rule": self.rule, "line": self.line,
                "message": self.message, "excerpt": self.excerpt}


def _excerpt(text, match, width=30):
    s = max(0, match.start() - width)
    e = min(len(text), match.end() + width)
    return " ".join(text[s:e].split())


class _Page(HTMLParser):
    """Collects everything the rules need in one pass."""

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.title = None
        self._in_title = False
        self._skip = 0
        self.texts = []      # (line, text) visible copy
        self.attr_copy = []  # (line, label, text) copy living in attributes
        self.imgs = []       # (line, attrs dict)
        self.metas = []      # (line, attrs dict)
        self.links = []      # (line, attr, value)
        self.comments = []   # (line, text)

    def handle_starttag(self, tag, attrs):
        a = {k.lower(): (v if v is not None else "") for k, v in attrs}
        line = self.getpos()[0]
        if tag == "title":
            self._in_title = True
            self.title = ""
        if tag in SKIP_TEXT_TAGS:
            self._skip += 1
        if tag == "img":
            self.imgs.append((line, a))
        if tag == "meta":
            self.metas.append((line, a))
        for k in LINK_ATTRS:
            if k in a:
                self.links.append((line, k, a[k]))
        for k in ("alt", "title", "aria-label", "placeholder"):
            if a.get(k):
                self.attr_copy.append((line, k, a[k]))

    def handle_startendtag(self, tag, attrs):
        self.handle_starttag(tag, attrs)
        self.handle_endtag(tag)

    def handle_endtag(self, tag):
        if tag == "title":
            self._in_title = False
        if tag in SKIP_TEXT_TAGS and self._skip:
            self._skip -= 1

    def handle_data(self, data):
        if self._in_title:
            self.title += data
        if self._skip:
            return
        if data.strip():
            self.texts.append((self.getpos()[0], data))

    def handle_comment(self, data):
        self.comments.append((self.getpos()[0], data))


def parse(html):
    p = _Page()
    p.feed(html)
    p.close()
    if p.title is not None:
        p.title = " ".join(p.title.split())
    return p


def _meta_content(page, key, value):
    for _, a in page.metas:
        if a.get(key, "").lower() == value:
            return a.get("content", "").strip()
    return None


def _is_noindex(page):
    robots = _meta_content(page, "name", "robots")
    return bool(robots and "noindex" in robots.lower())


def lint_html(html, path="<page>"):
    """Per-page rules. Returns a list of Finding."""
    page = parse(html)
    out = []

    # ai-word and placeholder over every piece of public copy
    copy = [(ln, "text", t) for ln, t in page.texts]
    copy += [(ln, k, t) for ln, k, t in page.attr_copy]
    if page.title:
        copy.append((1, "title", page.title))
    for ln, a in page.metas:
        if a.get("content") and (a.get("name", "").lower() in ("description", "twitter:title", "twitter:description")
                                 or a.get("property", "").lower() in ("og:title", "og:description", "og:image:alt")):
            copy.append((ln, "meta", a["content"]))
    for ln, label, text in copy:
        for m in AI_RE.finditer(text):
            out.append(Finding(path, "ai-word", ln, 'the word "AI" in public copy (%s)' % label, _excerpt(text, m)))
        for m in PLACEHOLDER_RE.finditer(text):
            out.append(Finding(path, "placeholder", ln, "placeholder text %r (%s)" % (m.group(0), label), _excerpt(text, m)))
    for ln, text in page.comments:
        for m in PLACEHOLDER_RE.finditer(text):
            out.append(Finding(path, "placeholder", ln, "placeholder text %r (HTML comment)" % m.group(0), _excerpt(text, m)))

    # img-alt: empty alt is a finding unless explicitly decorative
    for ln, a in page.imgs:
        decorative = a.get("role", "").lower() in ("presentation", "none") or a.get("aria-hidden", "").lower() == "true"
        if decorative:
            continue
        if "alt" not in a:
            out.append(Finding(path, "img-alt", ln, "image has no alt attribute", a.get("src", "")[:80]))
        elif not a["alt"].strip():
            out.append(Finding(path, "img-alt", ln, "image has empty alt text", a.get("src", "")[:80]))

    # meta-description and og-tags
    if not _is_noindex(page):
        if not _meta_content(page, "name", "description"):
            out.append(Finding(path, "meta-description", 1, "missing or empty meta description"))
        for prop in REQUIRED_OG:
            if not _meta_content(page, "property", prop):
                out.append(Finding(path, "og-tags", 1, "missing or empty %s" % prop))

    # bad-link
    for ln, attr, val in page.links:
        v = val.strip()
        if LOCAL_RE.match(v):
            out.append(Finding(path, "bad-link", ln, "%s points at localhost" % attr, v[:80]))
        elif HTTP_RE.match(v):
            out.append(Finding(path, "bad-link", ln, "%s uses insecure http://" % attr, v[:80]))
    for ln, a in page.metas:
        c = a.get("content", "").strip()
        if a.get("property", "").lower() in ("og:url", "og:image") or a.get("name", "").lower() == "twitter:image":
            if LOCAL_RE.match(c):
                out.append(Finding(path, "bad-link", ln, "meta URL points at localhost", c[:80]))
            elif HTTP_RE.match(c):
                out.append(Finding(path, "bad-link", ln, "meta URL uses insecure http://", c[:80]))
    return out


def duplicate_titles(titles):
    """titles: list of (path, title). Returns Findings for every page in a duplicate group."""
    groups = {}
    for path, title in titles:
        if title:
            groups.setdefault(title.strip().lower(), []).append((path, title))
    out = []
    for items in groups.values():
        if len(items) > 1:
            others = ", ".join(p for p, _ in items)
            for p, t in items:
                out.append(Finding(p, "duplicate-title", 1, "title shared by: " + others, t))
    return out


def find_pages(targets):
    pages = []
    for t in targets:
        if os.path.isdir(t):
            for root, dirs, files in os.walk(t):
                dirs[:] = sorted(d for d in dirs if d not in SKIP_DIRS)
                pages += [os.path.join(root, f) for f in sorted(files) if f.endswith(".html")]
        else:
            pages.append(t)
    return pages


def lint_paths(targets):
    findings, titles = [], []
    for path in find_pages(targets):
        with open(path, encoding="utf-8") as fh:
            html = fh.read()
        findings += lint_html(html, os.path.relpath(path))
        page = parse(html)
        if not _is_noindex(page):  # redirect stubs may reuse a title
            titles.append((os.path.relpath(path), page.title))
    findings += duplicate_titles(titles)
    return findings


def main(argv=None):
    ap = argparse.ArgumentParser(description="Copy lint for built pages (read only).")
    ap.add_argument("paths", nargs="*", default=["."])
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args(argv)
    try:
        findings = lint_paths(args.paths)
    except (OSError, UnicodeDecodeError) as e:
        print("copy_lint: cannot read: %s" % e, file=sys.stderr)
        return 2
    findings.sort(key=lambda f: (f.path, f.line, f.rule))
    if args.json:
        print(json.dumps([f.as_dict() for f in findings], indent=2))
    else:
        for f in findings:
            print("%s:%d  %-16s %s%s" % (f.path, f.line, f.rule, f.message, ("  | " + f.excerpt) if f.excerpt else ""))
        print("%d finding(s)" % len(findings))
    return 1 if findings else 0


if __name__ == "__main__":
    sys.exit(main())
