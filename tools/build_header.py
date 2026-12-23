#!/usr/bin/env python3
"""Single source of truth for the shared site header (assets/nav.css + assets/nav.js).
Rewrites the block between <!-- sp-header:start --> and <!-- sp-header:end --> on every page.
First run on a page without markers: replaces the old <header ...>...</header> that follows <body>.
Only aria-current="page" differs between pages (Crew offer / Job board / Town data on their own page).
Usage: python3 tools/build_header.py [--check]   (--check exits 1 if any page is stale)
Run python3 tools/csp_build.py afterwards only if you changed inline <style>/style="" on a page."""
import re, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PAGES = {  # page -> href that gets aria-current="page"
    "index.html": None, "calm.html": None, "leads.html": None, "privacy/index.html": None,
    "jobs/index.html": "/jobs/", "offer/index.html": "/offer/", "towns/index.html": "/towns/",
}
START, END = "<!-- sp-header:start -->", "<!-- sp-header:end -->"
YT = "https://www.youtube.com/@survivesproduction"

def link(href, label, cur, extra=""):
    c = ' aria-current="page"' if cur == href else ""
    return '<a href="%s"%s%s>%s</a>' % (href, c, extra, label)

def header(cur):
    return (
        '<header class="sp-header" id="sp-header">'
        '<a class="brand" href="/#start" aria-label="Survives Production home">'
        '<img class="mk-dark" src="/assets/logo.svg" alt="" width="32" height="32">'
        '<img class="mk-light" src="/assets/logo-light.svg" alt="" width="32" height="32">'
        '<span class="brand-text">Survives<br class="m"> Production</span></a>'
        '<nav class="sp-nav" id="sp-nav" aria-label="Main">'
        + link("/#services", "Services", cur) + link("/#how", "How it works", cur) + link("/#work", "Work", cur)
        + '<div class="grp" role="group" aria-label="For crews"><span class="grp-label" aria-hidden="true">For crews</span>'
        + link("/offer/", "Crew offer", cur) + link("/jobs/", "Job board", cur) + link("/towns/", "Town data", cur) + '</div>'
        + link(YT, "YouTube ↗", cur, ' target="_blank" rel="noopener"')
        + '<button type="button" class="theme-toggle" data-theme-toggle aria-pressed="false">Light mode</button>'
        + '<a class="talk talk-panel" href="/#contact">Inquire</a>'
        '</nav>'
        '<a class="talk talk-bar" id="skip" href="/#contact">Inquire</a>'
        '<button type="button" class="menu-btn" aria-label="Menu" aria-expanded="false" aria-controls="sp-nav"><span class="bars" aria-hidden="true"></span></button>'
        '</header>')

def block(cur):
    return START + "\n" + header(cur) + "\n" + END

def render(text, cur):
    if START in text:
        return re.sub(re.escape(START) + r".*?" + re.escape(END), lambda m: block(cur), text, count=1, flags=re.S)
    new, n = re.subn(r"(<body[^>]*>)\s*<header\b.*?</header>", lambda m: m.group(1) + "\n" + block(cur), text, count=1, flags=re.S)
    if n != 1:
        sys.exit("build_header: no markers and no <header> after <body>")
    return new

def main():
    check = "--check" in sys.argv
    stale = 0
    for page, cur in PAGES.items():
        f = ROOT / page
        old = f.read_text()
        new = render(old, cur)
        if new != old:
            stale += 1
            if not check:
                f.write_text(new)
            print(("STALE " if check else "wrote ") + page)
    sys.exit(1 if (check and stale) else 0)

main()
