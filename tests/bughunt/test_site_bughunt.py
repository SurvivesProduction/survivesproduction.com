#!/usr/bin/env python3
"""Regression tests for the 1223 bug hunt (stdlib only, no network).
Run: python3 tests/bughunt/test_site_bughunt.py"""
import re, sys, unittest
from html.parser import HTMLParser
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
PAGES = ["index.html", "leads.html", "jobs/index.html", "offer/index.html",
         "privacy/index.html", "towns/index.html"]


class Collect(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.hrefs, self.forms, self._form = [], [], None
    def handle_starttag(self, tag, attrs):
        a = {k: (v or "") for k, v in attrs}
        if tag == "a" and "href" in a: self.hrefs.append(a["href"])
        if tag == "form": self._form = {"id": a.get("id"), "inputs": []}; self.forms.append(self._form)
        if tag == "input" and self._form is not None: self._form["inputs"].append(a)
    def handle_endtag(self, tag):
        if tag == "form": self._form = None


def parse(rel):
    c = Collect(); c.feed((ROOT / rel).read_text(encoding="utf-8")); return c


class SiteBughunt(unittest.TestCase):
    def test_no_placeholder_hrefs(self):
        """A shipped href must be a real URL, not a TODO token like LINKEDIN_URL."""
        for rel in PAGES:
            for h in parse(rel).hrefs:
                self.assertFalse(re.fullmatch(r"[A-Z][A-Z0-9_]+", h), "%s: placeholder href %r" % (rel, h))
                self.assertTrue(h.startswith(("/", "#", "https://", "mailto:")) or h.endswith(".html"),
                                "%s: href %r is not absolute, rooted or an anchor" % (rel, h))

    def test_offer_form_requires_contact_fields(self):
        """Empty submit must not open a blank mailto: name and phone are required."""
        forms = {f["id"]: f for f in parse("offer/index.html").forms}
        self.assertIn("get-form", forms)
        req = {i.get("name"): ("required" in i) for i in forms["get-form"]["inputs"]}
        for name in ("name", "town", "phone"):
            self.assertTrue(req.get(name), "field %r must be required" % name)


if __name__ == "__main__":
    unittest.main(verbosity=2)
