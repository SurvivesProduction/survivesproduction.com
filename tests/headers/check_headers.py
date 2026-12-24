#!/usr/bin/env python3
"""Static header/hygiene check for every page (stdlib only).
Fails on: missing CSP or referrer meta, CSP allowing inline script, inline <script>, on*= handler,
http:// or protocol-relative link/src, external link/form without rel=noopener (noreferrer counts).
Usage: python3 tests/headers/check_headers.py [--selftest] [files...]
--selftest: negative control, each violation copied into a temp page must be caught."""
import re, sys, tempfile
from html.parser import HTMLParser
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
PAGES = ["index.html", "calm.html", "leads.html", "jobs/index.html", "offer/index.html",
         "privacy/index.html", "towns/index.html", "404.html",
         "demos/gr-appliance/index.html", "demos/gr-appliance/about.html", "demos/gr-appliance/services.html",
         "demos/gr-appliance/contact.html"]
URL_ATTRS = {"a": "href", "link": "href", "script": "src", "img": "src", "iframe": "src",
             "form": "action", "source": "src", "audio": "src", "video": "src", "area": "href"}

class P(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True); self.errs = []; self.csp = self.ref = None
    def err(self, m): self.errs.append("line %d: %s" % (self.getpos()[0], m))
    def handle_starttag(self, tag, attrs):
        a = {k: (v or "") for k, v in attrs}
        if tag == "meta":
            if a.get("http-equiv", "").lower() == "content-security-policy": self.csp = a.get("content", "")
            if a.get("name", "").lower() == "referrer": self.ref = a.get("content", "")
        if tag == "script" and "src" not in a: self.err("inline <script>")
        for k in a:
            if k.startswith("on"): self.err("inline handler %s=" % k)
        u = a.get(URL_ATTRS.get(tag, ""), "").strip()
        if u.startswith("//"): self.err("protocol-relative URL %s" % u[:60])
        if u.lower().startswith("http://"): self.err("http:// URL %s" % u[:60])
        external = re.match(r"(?i)(https?:)?//", u) and tag in ("a", "area", "form")
        rel = a.get("rel", "").lower().split()
        if external and "noopener" not in rel and "noreferrer" not in rel: self.err("external link without rel=noopener: %s" % u[:60])
        if a.get("target", "").lower() == "_blank" and "noopener" not in rel and "noreferrer" not in rel:
            self.err("target=_blank without rel=noopener")

def check(text):
    p = P(); p.feed(text); e = p.errs
    if not p.csp: e.append("missing CSP meta")
    else:
        sp = re.search(r"script-src([^;]*)", p.csp)
        if not sp or "'unsafe-inline'" in sp.group(1) or "'sha256-" in sp.group(1): e.append("CSP script-src allows inline code")
    if not p.ref: e.append("missing referrer meta")
    return e

def selftest():
    base = (ROOT / "index.html").read_text()
    cases = {"inline script": ("</body>", "<script>x=1</script></body>"),
             "onclick": ("</body>", '<button onclick="x()">b</button></body>'),
             "http link": ("</body>", '<a href="http://example.com" rel="noopener">x</a></body>'),
             "protocol-relative": ("</body>", '<a href="//example.com" rel="noopener">x</a></body>'),
             "no noopener": ("</body>", '<a href="https://example.com">x</a></body>'),
             "no referrer meta": ('<meta name="referrer"', '<meta name="x"'),
             "no CSP": ('http-equiv="Content-Security-Policy"', 'http-equiv="x"')}
    assert not check(base), "selftest baseline page must be clean: %s" % check(base)
    bad = 0
    for name, (a, b) in cases.items():
        mutated = base.replace(a, b, 1)
        assert mutated != base, name
        with tempfile.TemporaryDirectory() as d:
            f = Path(d) / "x.html"; f.write_text(mutated)
            if not check(f.read_text()): print("SELFTEST FAIL: violation not caught: " + name); bad += 1
            else: print("selftest ok (caught): " + name)
    return bad

def main():
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    if "--selftest" in sys.argv: sys.exit(1 if selftest() else 0)
    total = 0
    for rel in args or PAGES:
        f = Path(rel) if args else ROOT / rel
        errs = check(f.read_text())
        total += len(errs)
        print(("FAIL " if errs else "ok   ") + str(rel))
        for e in errs: print("   " + e)
    print("%d pages, %d violations" % (len(args or PAGES), total))
    sys.exit(1 if total else 0)
main()
