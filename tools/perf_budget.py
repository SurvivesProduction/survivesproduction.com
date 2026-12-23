#!/usr/bin/env python3
"""Per-page weight and render-blocking budget for the static site (stdlib only).

Usage (run from anywhere; --root defaults to the repo root):
    python3 tools/perf_budget.py measure [--json]   print what every page costs
    python3 tools/perf_budget.py check              exit 1 if any page regressed past the budget
    python3 tools/perf_budget.py update             rewrite the budget file from the current tree

What it measures, per page, from the files in the repo only (no network, no browser):
    local_bytes / local_gzip_bytes  the page's HTML plus every repo-local file it loads
                                    (script src, stylesheet, img, preload, icon, CSS url()/@import,
                                    and /data/*.json files that scripts name in a string literal)
    largest_local_asset_bytes       biggest single local file the page loads, HTML excluded
    blocking_script_count           <script src> in <head> with no async/defer/type=module
    blocking_stylesheet_count       <link rel=stylesheet> in <head> (media=print excluded)
    blocking_external_count         the blocking ones that live on another host
    external_request_count          distinct third-party URLs the HTML itself pulls in
    image_oversize_count            <img> whose intrinsic width is over 2x its width attribute
    image_unsized_count             <img> with no width and height attributes

What it cannot see: bytes of third-party responses (font files, analytics beacon), real timings,
Lighthouse scores, or the display size set by CSS. Those stay out of the budget on purpose.
"""
import argparse
import gzip
import json
import math
import os
import re
import struct
import sys
from html.parser import HTMLParser
from urllib.parse import urlsplit

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DEFAULT_BUDGET = os.path.join("tests", "perf", "budget.json")
TEXT_EXT = {".html", ".css", ".js", ".json", ".svg", ".txt", ".xml", ".mjs"}
# Host configs that could carry cache or compression hints. Looked for, never edited.
HOST_CONFIGS = ["_headers", "_redirects", "netlify.toml", "vercel.json", ".htaccess", "nginx.conf",
                "firebase.json", "staticwebapp.config.json", "wrangler.toml", "wrangler.jsonc"]
# Byte metrics get a percentage slack; count metrics get none.
BYTE_METRICS = ["local_bytes", "local_gzip_bytes", "largest_local_asset_bytes"]
COUNT_METRICS = ["blocking_script_count", "blocking_stylesheet_count", "blocking_external_count",
                 "external_request_count", "image_oversize_count", "image_unsized_count"]
METRICS = BYTE_METRICS + COUNT_METRICS
DEFAULT_TOLERANCE_PCT = 5.0


# ---------------------------------------------------------------- parsing

class _Page(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.in_head = False
        self.in_script = False
        self.in_style = False
        self.cur_script = None
        self.res = []          # {"kind","url","blocking","attrs"}
        self.imgs = []         # attrs dicts
        self.inline_scripts = []
        self.inline_style_bytes = 0
        self.inline_script_bytes = 0

    def handle_starttag(self, tag, attrs):
        a = {k: (v if v is not None else "") for k, v in attrs}
        if tag == "head":
            self.in_head = True
        elif tag == "body":
            self.in_head = False
        elif tag == "script":
            if a.get("src"):
                sync = not any(k in a for k in ("async", "defer")) and a.get("type", "").lower() != "module"
                self.res.append({"kind": "script", "url": a["src"], "blocking": self.in_head and sync, "attrs": a})
            else:
                self.in_script = True
                self.cur_script = []
        elif tag == "style":
            self.in_style = True
        elif tag == "link":
            rels = a.get("rel", "").lower().split()
            href = a.get("href", "")
            if not href:
                return
            if "stylesheet" in rels:
                blocking = self.in_head and a.get("media", "").strip().lower() != "print"
                self.res.append({"kind": "style", "url": href, "blocking": blocking, "attrs": a})
            elif "preload" in rels or "modulepreload" in rels:
                self.res.append({"kind": "preload", "url": href, "blocking": False, "attrs": a})
            elif "icon" in rels or "apple-touch-icon" in rels:
                self.res.append({"kind": "icon", "url": href, "blocking": False, "attrs": a})
        elif tag == "img":
            self.imgs.append(a)
            if a.get("src"):
                self.res.append({"kind": "img", "url": a["src"], "blocking": False, "attrs": a})

    def handle_endtag(self, tag):
        if tag == "head":
            self.in_head = False
        elif tag == "script" and self.in_script:
            text = "".join(self.cur_script or [])
            self.inline_scripts.append(text)
            self.inline_script_bytes += len(text.encode("utf-8"))
            self.in_script = False
            self.cur_script = None
        elif tag == "style":
            self.in_style = False

    def handle_data(self, data):
        if self.in_script and self.cur_script is not None:
            self.cur_script.append(data)
        elif self.in_style:
            self.inline_style_bytes += len(data.encode("utf-8"))


def parse_html(text):
    p = _Page()
    p.feed(text)
    p.close()
    return p


# ---------------------------------------------------------------- helpers

def is_external(url):
    return url.startswith(("http://", "https://", "//"))


def resolve_local(url, page_rel):
    """Repo-relative path a URL points at, or None for data:, external, mailto:, fragment URLs."""
    url = url.strip()
    if not url or url.startswith(("data:", "mailto:", "tel:", "javascript:", "#")) or is_external(url):
        return None
    path = urlsplit(url).path
    if not path:
        return None
    if path.startswith("/"):
        rel = path.lstrip("/")
    else:
        rel = os.path.normpath(os.path.join(os.path.dirname(page_rel), path))
    rel = os.path.normpath(rel)
    if rel.startswith(".."):
        return None
    if path.endswith("/") or os.path.splitext(rel)[1] == "":
        rel = os.path.join(rel, "index.html")
    return rel.replace(os.sep, "/")


def gz_size(data):
    return len(gzip.compress(data, 9, mtime=0))


def wire_size(path, data):
    """Estimated transfer bytes: gzip for text types (GitHub Pages compresses them), raw otherwise."""
    return gz_size(data) if os.path.splitext(path)[1].lower() in TEXT_EXT else len(data)


def image_size(data):
    """(width, height) from PNG, GIF, JPEG or WebP bytes, or None."""
    try:
        if data[:8] == b"\x89PNG\r\n\x1a\n":
            return struct.unpack(">II", data[16:24])
        if data[:6] in (b"GIF87a", b"GIF89a"):
            return struct.unpack("<HH", data[6:10])
        if data[:4] == b"RIFF" and data[8:12] == b"WEBP":
            t = data[12:16]
            if t == b"VP8X":
                return (1 + int.from_bytes(data[24:27], "little"), 1 + int.from_bytes(data[27:30], "little"))
            if t == b"VP8 ":
                w, h = struct.unpack("<HH", data[26:30])
                return (w & 0x3FFF, h & 0x3FFF)
            if t == b"VP8L":
                b = int.from_bytes(data[21:25], "little")
                return ((b & 0x3FFF) + 1, ((b >> 14) & 0x3FFF) + 1)
        if data[:2] == b"\xff\xd8":
            i = 2
            while i + 9 < len(data):
                if data[i] != 0xFF:
                    i += 1
                    continue
                m = data[i + 1]
                if m in (0xD8, 0x01) or 0xD0 <= m <= 0xD7:
                    i += 2
                    continue
                seg = struct.unpack(">H", data[i + 2:i + 4])[0]
                if 0xC0 <= m <= 0xCF and m not in (0xC4, 0xC8, 0xCC):
                    h, w = struct.unpack(">HH", data[i + 5:i + 9])
                    return (w, h)
                i += 2 + seg
    except (struct.error, IndexError):
        return None
    return None


_CSS_URL = re.compile(r"url\(\s*(['\"]?)(.*?)\1\s*\)", re.I)
_CSS_IMPORT = re.compile(r"@import\s+(?:url\(\s*)?['\"]?([^'\")\s;]+)", re.I)
_DATA_STR = re.compile(r"""["'](/data/[A-Za-z0-9_./-]+\.json)["']""")
# A data file named in a script is only fetched if something calls it. assets/site.js names
# /data/offer.json inside SP.offer(), so count that file only on pages whose scripts call SP.offer(.
RUNTIME_DATA_GATES = {"/data/offer.json": "SP.offer("}


def css_refs(text):
    out = [m.group(2) for m in _CSS_URL.finditer(text)]
    out += [m.group(1) for m in _CSS_IMPORT.finditer(text)]
    return out


def _int(v):
    m = re.match(r"\s*(\d+)", v or "")
    return int(m.group(1)) if m else None


# ---------------------------------------------------------------- measurement

def list_pages(root):
    pages = []
    for name in sorted(os.listdir(root)):
        full = os.path.join(root, name)
        if name.startswith("."):
            continue
        if os.path.isfile(full) and name.endswith(".html"):
            pages.append(name)
        elif os.path.isdir(full) and os.path.isfile(os.path.join(full, "index.html")):
            pages.append(name + "/index.html")
    # nested pages, one more level (towns/x/index.html style)
    for dirpath, dirs, files in os.walk(root):
        dirs[:] = [d for d in dirs if not d.startswith(".")]
        rel = os.path.relpath(dirpath, root)
        if rel != "." and rel.count(os.sep) >= 1 and "index.html" in files:
            pages.append(os.path.join(rel, "index.html").replace(os.sep, "/"))
    return sorted(set(pages))


def measure_page(root, page_rel):
    with open(os.path.join(root, page_rel), "rb") as f:
        html = f.read()
    parsed = parse_html(html.decode("utf-8", "replace"))
    files = {}      # repo path -> bytes
    missing = []
    external = []   # distinct third-party urls (incl. blocking flag)
    seen_ext = set()
    blocking = []

    def add_local(rel, via):
        if rel in files:
            return None
        full = os.path.join(root, rel)
        if not os.path.isfile(full):
            missing.append({"path": rel, "via": via})
            return None
        with open(full, "rb") as f:
            files[rel] = f.read()
        return files[rel]

    def scan_css(rel, data, depth=0):
        if depth > 3:
            return
        for u in css_refs(data.decode("utf-8", "replace")):
            if is_external(u):
                continue
            r = resolve_local(u, rel)
            if r and r not in files:
                d = add_local(r, rel)
                if d is not None and r.endswith(".css"):
                    scan_css(r, d, depth + 1)

    script_texts = []
    named = set()

    def scan_js(text):
        script_texts.append(text)
        named.update(_DATA_STR.findall(text))

    for r in parsed.res:
        url = r["url"]
        ext = is_external(url)
        if ext:
            full = "https:" + url if url.startswith("//") else url
            if full not in seen_ext:
                seen_ext.add(full)
                external.append({"url": full, "kind": r["kind"], "blocking": r["blocking"]})
        else:
            rel = resolve_local(url, page_rel)
            if rel:
                data = add_local(rel, page_rel)
                if data is not None:
                    if rel.endswith(".css"):
                        scan_css(rel, data)
                    elif rel.endswith((".js", ".mjs")):
                        scan_js(data.decode("utf-8", "replace"))
        if r["blocking"] and r["kind"] in ("script", "style"):
            blocking.append({"kind": r["kind"], "url": url, "external": ext})
    for text in parsed.inline_scripts:
        scan_js(text)
    joined = "\n".join(script_texts)
    for u in sorted(named):
        gate = RUNTIME_DATA_GATES.get(u)
        if gate and gate not in joined:
            continue
        r = resolve_local(u, page_rel)
        if r:
            add_local(r, "runtime fetch")

    images = []
    unsized = oversize = 0
    for a in parsed.imgs:
        src = a.get("src", "")
        aw, ah = _int(a.get("width")), _int(a.get("height"))
        if aw is None or ah is None:
            unsized += 1
        info = {"src": src[:80], "attr_w": aw, "attr_h": ah, "loading": a.get("loading", ""), "intrinsic": None,
                "bytes": None, "oversize": False}
        rel = resolve_local(src, page_rel)
        if rel and rel in files:
            info["bytes"] = len(files[rel])
            dim = image_size(files[rel])
            if dim:
                info["intrinsic"] = list(dim)
                if aw and dim[0] > 2 * aw:
                    info["oversize"] = True
                    oversize += 1
        images.append(info)

    assets = sorted(({"path": p, "bytes": len(d), "wire_bytes": wire_size(p, d)} for p, d in files.items()),
                    key=lambda x: (-x["bytes"], x["path"]))
    html_wire = gz_size(html)
    metrics = {
        "local_bytes": len(html) + sum(len(d) for d in files.values()),
        "local_gzip_bytes": html_wire + sum(wire_size(p, d) for p, d in files.items()),
        "largest_local_asset_bytes": assets[0]["bytes"] if assets else 0,
        "blocking_script_count": sum(1 for b in blocking if b["kind"] == "script"),
        "blocking_stylesheet_count": sum(1 for b in blocking if b["kind"] == "style"),
        "blocking_external_count": sum(1 for b in blocking if b["external"]),
        "external_request_count": len(external),
        "image_oversize_count": oversize,
        "image_unsized_count": unsized,
    }
    return {
        "page": page_rel,
        "metrics": metrics,
        "html_bytes": len(html),
        "html_gzip_bytes": html_wire,
        "inline_script_bytes": parsed.inline_script_bytes,
        "inline_style_bytes": parsed.inline_style_bytes,
        "assets": assets,
        "blocking": blocking,
        "external": external,
        "images": images,
        "missing": missing,
    }


def cache_hints(root):
    found = [n for n in HOST_CONFIGS if os.path.isfile(os.path.join(root, n))]
    return {"host_config_files": found,
            "note": "none in repo; host defaults apply" if not found else "see files"}


def measure(root=ROOT):
    return {"pages": [measure_page(root, p) for p in list_pages(root)], "cache_hints": cache_hints(root)}


# ---------------------------------------------------------------- budget

def build_budget(report, tolerance_pct=DEFAULT_TOLERANCE_PCT):
    return {
        "_comment": "Written by tools/perf_budget.py update. Byte metrics may exceed these by tolerance_pct; counts may not.",
        "tolerance_pct": tolerance_pct,
        "pages": {p["page"]: dict(p["metrics"]) for p in report["pages"]},
    }


def limit(metric, value, tol_pct):
    if metric in BYTE_METRICS:
        return value + int(math.ceil(value * tol_pct / 100.0))
    return value


def compare(report, budget):
    """Return (failures, notes). A failure is a string; empty list means the budget holds."""
    failures, notes = [], []
    tol = float(budget.get("tolerance_pct", DEFAULT_TOLERANCE_PCT))
    bpages = budget.get("pages", {})
    cur = {p["page"]: p for p in report["pages"]}
    for page, p in cur.items():
        if page not in bpages:
            failures.append("%s: page has no budget entry (run: python3 tools/perf_budget.py update)" % page)
            continue
        for m in METRICS:
            if m not in bpages[page]:
                failures.append("%s: budget has no %s" % (page, m))
                continue
            value, base = p["metrics"][m], bpages[page][m]
            lim = limit(m, base, tol)
            if value > lim:
                failures.append("%s: %s %d is over budget %d (limit %d)" % (page, m, value, base, lim))
            elif value < base:
                notes.append("%s: %s improved %d -> %d (run update to ratchet)" % (page, m, base, value))
        for miss in p["missing"]:
            failures.append("%s: references missing file %s" % (page, miss["path"]))
    for page in bpages:
        if page not in cur:
            failures.append("%s: budgeted page no longer exists (run update if that was intended)" % page)
    return failures, notes


# ---------------------------------------------------------------- cli

def format_report(report):
    out = []
    for p in report["pages"]:
        m = p["metrics"]
        out.append("%s  total %d B (gzip %d B)  html %d B  blocking: %d script, %d css (%d external)  "
                   "external requests %d" % (p["page"], m["local_bytes"], m["local_gzip_bytes"], p["html_bytes"],
                                              m["blocking_script_count"], m["blocking_stylesheet_count"],
                                              m["blocking_external_count"], m["external_request_count"]))
        for a in p["assets"][:3]:
            out.append("    %8d B  %s" % (a["bytes"], a["path"]))
        for i in p["images"]:
            if i["oversize"] or not (i["attr_w"] and i["attr_h"]):
                out.append("    image %s intrinsic %s attrs %sx%s" % (i["src"], i["intrinsic"], i["attr_w"], i["attr_h"]))
    out.append("host config files: %s" % (", ".join(report["cache_hints"]["host_config_files"]) or "none"))
    return "\n".join(out)


def main(argv=None, out=sys.stdout, err=sys.stderr):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("cmd", choices=["measure", "check", "update"])
    ap.add_argument("--root", default=ROOT)
    ap.add_argument("--budget", default=None, help="budget file (default tests/perf/budget.json under --root)")
    ap.add_argument("--json", action="store_true", help="measure: print full JSON")
    ap.add_argument("--tolerance-pct", type=float, default=DEFAULT_TOLERANCE_PCT, help="update: byte slack in percent")
    args = ap.parse_args(argv)
    root = os.path.abspath(args.root)
    bpath = args.budget or os.path.join(root, DEFAULT_BUDGET)
    if not os.path.isdir(root):
        print("perf_budget: root not found: %s" % root, file=err)
        return 2
    report = measure(root)
    if args.cmd == "measure":
        print(json.dumps(report, indent=2) if args.json else format_report(report), file=out)
        return 0
    if args.cmd == "update":
        os.makedirs(os.path.dirname(bpath), exist_ok=True)
        with open(bpath, "w") as f:
            json.dump(build_budget(report, args.tolerance_pct), f, indent=2, sort_keys=True)
            f.write("\n")
        print("wrote %s (%d pages)" % (bpath, len(report["pages"])), file=out)
        return 0
    if not os.path.isfile(bpath):
        print("perf_budget: no budget file at %s (run update first)" % bpath, file=err)
        return 2
    try:
        with open(bpath) as f:
            budget = json.load(f)
    except ValueError as e:
        print("perf_budget: budget file is not valid JSON: %s" % e, file=err)
        return 2
    failures, notes = compare(report, budget)
    for n in notes:
        print("note: " + n, file=out)
    if failures:
        for fl in failures:
            print("FAIL: " + fl, file=out)
        print("perf budget: %d regression(s)" % len(failures), file=out)
        return 1
    print("perf budget: OK (%d pages)" % len(report["pages"]), file=out)
    return 0


if __name__ == "__main__":
    sys.exit(main())
