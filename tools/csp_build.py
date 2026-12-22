#!/usr/bin/env python3
"""Compute the hash-based CSP for every page and write/verify the <meta> tag.
Usage: python3 tools/csp_build.py [--check]   (--check exits 1 if any page is stale)"""
import base64, hashlib, re, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PAGES = ["index.html", "calm.html", "leads.html", "jobs/index.html", "offer/index.html",
         "privacy/index.html", "towns/index.html", "404.html"]
META_RE = re.compile(r'<meta http-equiv="Content-Security-Policy"[^>]*>\n?')
REF_RE = re.compile(r'<meta name="referrer"[^>]*>\n?')
REFERRER = "strict-origin-when-cross-origin"
SCRIPT_RE = re.compile(r'<script(?P<a>[^>]*)>(?P<b>.*?)</script>', re.S)
STYLE_RE = re.compile(r'<style(?P<a>[^>]*)>(?P<b>.*?)</style>', re.S)
ATTR_RE = re.compile(r'\sstyle="([^"]*)"')

def h(s):
    return "'sha256-%s'" % base64.b64encode(hashlib.sha256(s.encode()).digest()).decode()

def policy(html):
    # No inline JavaScript is allowed (tests/headers enforces it), so script-src carries no hashes.
    styles = sorted({h(m["b"]) for m in STYLE_RE.finditer(html)})
    attrs = sorted({h(m.group(1)) for m in ATTR_RE.finditer(html)})
    p = [
        "default-src 'self'",
        "script-src 'self' " + "https://static.cloudflareinsights.com",
        "style-src-elem 'self' https://fonts.googleapis.com " + " ".join(styles),
        "style-src-attr 'unsafe-hashes' " + " ".join(attrs) if attrs else "style-src-attr 'none'",
        "font-src 'self' https://fonts.gstatic.com",
        "media-src 'self'",
        "img-src 'self' data:",
        "connect-src 'self' https://cloudflareinsights.com",
        "object-src 'none'",
        "base-uri 'self'",
        "form-action 'self'",
    ]
    return "; ".join(x.strip() for x in p)

def render(html):
    body = REF_RE.sub("", META_RE.sub("", html))
    tag = '<meta http-equiv="Content-Security-Policy" content="%s">\n' % policy(body)
    tag += '<meta name="referrer" content="%s">\n' % REFERRER
    # directly after <meta charset>, before any inline script
    out, n = re.subn(r'(<meta charset="utf-8">\n)', lambda m: m.group(1) + tag, body, count=1)
    if n != 1:   # never skip a page silently: a page without the policy must fail the build and --check
        sys.exit('csp_build: no <meta charset="utf-8"> line followed by a newline; cannot place the policy')
    return out

def main():
    check = "--check" in sys.argv
    stale = 0
    for p in PAGES:
        f = ROOT / p
        old = f.read_text()
        new = render(old)
        if new != old:
            stale += 1
            if not check:
                f.write_text(new)
            print(("STALE " if check else "wrote ") + p)
    sys.exit(1 if (check and stale) else 0)

main()
