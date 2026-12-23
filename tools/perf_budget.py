#!/usr/bin/env python3
"""Static-site performance budget (stdlib only, offline, no network).

Measures each top-level page from the files in the repo: HTML + the local
CSS/JS/images it references + the /data/*.json files its scripts fetch at
runtime (found by scanning the linked JS for string literals). Compares the
numbers with a budget file and exits 1 on any regression.

  python3 tools/perf_budget.py measure [--json]   print numbers
  python3 tools/perf_budget.py check              fail if over budget
  python3 tools/perf_budget.py update             rewrite budget from now

Sizes are raw bytes on disk. gzip_bytes is gzip level 6 of the same bytes: an
ESTIMATE of what a gzip-capable host sends (host behaviour is not verifiable
from the repo). Not seen: inline-script fetches, CSS @import/url() targets, and
anything injected at run time other than /data/*.json literals in linked JS. External resources (Google Fonts, Cloudflare beacon) cannot be
sized offline: they are counted, not weighed.
"""
import argparse
import gzip
import json
import os
import re
import sys
from html.parser import HTMLParser
from urllib.parse import urlparse

DEFAULT_ROOT = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
DEFAULT_BUDGET = os.path.join("tests", "perf", "budget.json")
PAGES = ["index.html", "offer/index.html", "jobs/index.html", "towns/index.html", "privacy/index.html"]
# Metrics compared with the budget. All are "lower is better"; a value above
# the budget fails.
METRICS = ["total_bytes", "gzip_bytes", "html_bytes", "image_bytes", "script_bytes",
           "css_bytes", "data_bytes", "requests", "external_hosts",
           "blocking_css", "blocking_js", "images_without_size", "images_without_lazy"]


class _Page(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.in_head = False
        self.in_body = False
        self.scripts = []      # dicts: src, defer, async, module, in_head
        self.styles = []       # dicts: href, in_head, media
        self.images = []       # dicts: src, width, height, loading
        self.inline_script = 0
        self.inline_style = 0
        self._cur = None

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag == "head":
            self.in_head = True
        elif tag == "body":
            self.in_head, self.in_body = False, True
        elif tag == "script":
            if a.get("src"):
                self.scripts.append({"src": a["src"], "defer": "defer" in a, "async": "async" in a,
                                     "module": a.get("type") == "module", "in_head": self.in_head})
            else:
                self._cur = "script"
        elif tag == "style":
            self._cur = "style"
        elif tag == "link" and "stylesheet" in (a.get("rel") or "").lower().split() and a.get("href"):
            self.styles.append({"href": a["href"], "in_head": self.in_head, "media": a.get("media")})
        elif tag == "img" and a.get("src"):
            self.images.append({"src": a["src"], "width": a.get("width"), "height": a.get("height"),
                                "loading": a.get("loading")})

    def handle_endtag(self, tag):
        if tag == "head":
            self.in_head = False
        if tag in ("script", "style"):
            self._cur = None

    def handle_data(self, data):
        if self._cur == "script":
            self.inline_script += len(data.encode("utf-8"))
        elif self._cur == "style":
            self.inline_style += len(data.encode("utf-8"))


def _local(ref, page_rel):
    """Repo-relative path of a local reference, or None if external/data URI."""
    u = urlparse(ref)
    if u.scheme or u.netloc or ref.startswith("data:") or ref.startswith("//"):
        return None
    path = u.path
    if path.startswith("/"):
        return path.lstrip("/")
    return os.path.normpath(os.path.join(os.path.dirname(page_rel), path)).replace(os.sep, "/")


def _host(ref):
    u = urlparse(ref)
    return u.netloc.lower() if u.netloc else None


def _size(root, rel):
    p = os.path.join(root, rel)
    return os.path.getsize(p) if os.path.isfile(p) else None


def _gz(root, rel):
    with open(os.path.join(root, rel), "rb") as f:
        return len(gzip.compress(f.read(), 6, mtime=0))


def _data_refs(root, js_rel):
    """/data/*.json literals inside a linked script (runtime fetches)."""
    try:
        with open(os.path.join(root, js_rel), encoding="utf-8") as f:
            return sorted(set(re.findall(r"""["'](/data/[A-Za-z0-9_\-./]+\.json)["']""", f.read())))
    except OSError:
        return []


def measure_page(root, rel):
    with open(os.path.join(root, rel), encoding="utf-8") as f:
        p = _Page()
        p.feed(f.read())
    files = {}      # repo path -> kind
    external = {}   # host -> count
    missing = []
    for s in p.scripts:
        loc = _local(s["src"], rel)
        if loc:
            files[loc] = "script"
        elif _host(s["src"]):
            external[_host(s["src"])] = external.get(_host(s["src"]), 0) + 1
    for s in p.styles:
        loc = _local(s["href"], rel)
        if loc:
            files[loc] = "css"
        elif _host(s["href"]):
            external[_host(s["href"])] = external.get(_host(s["href"]), 0) + 1
    for i in p.images:
        loc = _local(i["src"], rel)
        if loc:
            files[loc] = "image"
    data = {}
    for loc, kind in list(files.items()):
        if kind == "script":
            for d in _data_refs(root, loc):
                data[d.lstrip("/")] = "data"
    for loc in data:
        files.setdefault(loc, "data")
    sizes = {}
    for loc, kind in files.items():
        sz = _size(root, loc)
        if sz is None:
            missing.append(loc)
        else:
            sizes[loc] = {"kind": kind, "bytes": sz, "gzip": _gz(root, loc)}
    html_b = _size(root, rel)
    html_gz = _gz(root, rel)
    by = lambda k: sum(v["bytes"] for v in sizes.values() if v["kind"] == k)
    # Render blocking: head stylesheets without a non-matching media, and head
    # scripts with no defer/async/module. Body scripts are parser-blocking
    # only; they are not counted here.
    blocking_css = sum(1 for s in p.styles if s["in_head"] and s["media"] in (None, "", "all", "screen"))
    blocking_js = sum(1 for s in p.scripts if s["in_head"] and not (s["defer"] or s["async"] or s["module"]))
    # Inline head scripts also block; count them separately only through html_bytes.
    metrics = {
        "total_bytes": html_b + sum(v["bytes"] for v in sizes.values()),
        "gzip_bytes": html_gz + sum(v["gzip"] for v in sizes.values()),
        "html_bytes": html_b,
        "image_bytes": by("image"), "script_bytes": by("script"), "css_bytes": by("css"),
        "data_bytes": by("data"),
        "requests": 1 + len(sizes) + sum(external.values()),
        "external_hosts": len(external),
        "blocking_css": blocking_css, "blocking_js": blocking_js,
        "images_without_size": sum(1 for i in p.images if not (i["width"] and i["height"])),
        "images_without_lazy": sum(1 for i in p.images if i["loading"] != "lazy"),
    }
    return {"metrics": metrics, "files": sizes, "external": external, "missing": missing,
            "inline_script_bytes": p.inline_script, "inline_style_bytes": p.inline_style}


def measure(root, pages=None):
    return {rel: measure_page(root, rel) for rel in (pages or PAGES) if os.path.isfile(os.path.join(root, rel))}


def compare(result, budget):
    """Return (failures, notes). A failure is a metric above budget, or a page
    that has no budget entry / is missing. Notes are improvements to ratchet."""
    fails, notes = [], []
    for rel in budget.get("pages", {}):
        if rel not in result:
            fails.append("%s: page in budget but not found" % rel)
    for rel, r in result.items():
        limits = budget.get("pages", {}).get(rel)
        if limits is None:
            fails.append("%s: no budget entry (run update)" % rel)
            continue
        if r["missing"]:
            fails.append("%s: referenced file(s) missing: %s" % (rel, ", ".join(r["missing"])))
        for m in METRICS:
            if m not in limits:
                fails.append("%s: budget has no %s" % (rel, m))
                continue
            now, cap = r["metrics"][m], limits[m]
            if now > cap:
                fails.append("%s: %s %d > budget %d (+%d)" % (rel, m, now, cap, now - cap))
            elif now < cap:
                notes.append("%s: %s %d < budget %d (run update to ratchet)" % (rel, m, now, cap))
    return fails, notes


def make_budget(result):
    return {"_comment": "Ceilings per page, from tools/perf_budget.py update. Lower is better; going over fails check.",
            "pages": {rel: {m: r["metrics"][m] for m in METRICS} for rel, r in sorted(result.items())}}


def _table(result):
    out = []
    for rel, r in result.items():
        m = r["metrics"]
        out.append("%s: total %d B (gzip~%d), html %d, css %d, js %d, img %d, data %d, req %d, ext hosts %d, "
                   "blocking css/js %d/%d, img w/o size %d, img w/o lazy %d" % (
                       rel, m["total_bytes"], m["gzip_bytes"], m["html_bytes"], m["css_bytes"], m["script_bytes"],
                       m["image_bytes"], m["data_bytes"], m["requests"], m["external_hosts"],
                       m["blocking_css"], m["blocking_js"], m["images_without_size"], m["images_without_lazy"]))
        for loc, v in sorted(r["files"].items(), key=lambda kv: -kv[1]["bytes"]):
            out.append("    %8d  %-6s %s" % (v["bytes"], v["kind"], loc))
        if r["external"]:
            out.append("    external (not sized): " + ", ".join("%s x%d" % kv for kv in sorted(r["external"].items())))
    return "\n".join(out)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("cmd", choices=["measure", "check", "update"])
    ap.add_argument("--root", default=DEFAULT_ROOT)
    ap.add_argument("--budget", default=None, help="budget file (default tests/perf/budget.json under root)")
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args(argv)
    budget_path = a.budget or os.path.join(a.root, DEFAULT_BUDGET)
    result = measure(a.root)
    if not result:
        print("no pages found under %s" % a.root, file=sys.stderr)
        return 2
    if a.cmd == "measure":
        print(json.dumps(result, indent=1, sort_keys=True) if a.json else _table(result))
        return 0
    if a.cmd == "update":
        os.makedirs(os.path.dirname(budget_path), exist_ok=True)
        with open(budget_path, "w", encoding="utf-8") as f:
            json.dump(make_budget(result), f, indent=1, sort_keys=True)
            f.write("\n")
        print("wrote %s" % budget_path)
        return 0
    try:
        with open(budget_path, encoding="utf-8") as f:
            budget = json.load(f)
    except (OSError, ValueError) as e:
        print("cannot read budget %s: %s" % (budget_path, e), file=sys.stderr)
        return 2
    fails, notes = compare(result, budget)
    for n in notes:
        print("note: " + n)
    for x in fails:
        print("FAIL: " + x)
    print("perf budget: %s (%d page(s), %d failure(s))" % ("FAIL" if fails else "ok", len(result), len(fails)))
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
