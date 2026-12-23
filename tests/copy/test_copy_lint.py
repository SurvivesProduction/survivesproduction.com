"""Unit tests for tools/copy_lint.py. Stdlib unittest, no network, no timers.
Run: python3 -m unittest discover -s tests/copy -v
"""
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "..", "tools"))
import copy_lint as cl  # noqa: E402

OG = "".join('<meta property="%s" content="x">' % p for p in cl.REQUIRED_OG)


def page(body="<p>Hello</p>", head="", title="T", desc=True, og=True):
    return ("<!doctype html><html><head><title>%s</title>%s%s%s</head><body>%s</body></html>"
            % (title, '<meta name="description" content="d">' if desc else "", OG if og else "", head, body))


def rules(html):
    return [f.rule for f in cl.lint_html(html, "p.html")]


class TestAiWord(unittest.TestCase):
    def test_pass(self):
        self.assertEqual(rules(page("<p>Said and paid; MAIN street, Ai-less, wait.</p>")), [])

    def test_pass_script_and_style_ignored(self):
        self.assertEqual(rules(page("<script>var s='AI'</script><style>.AI{}</style>")), [])

    def test_fail_visible_text(self):
        self.assertEqual(rules(page("<p>Powered by AI tools</p>")), ["ai-word"])

    def test_fail_meta_and_alt(self):
        r = rules(page('<img src="a.png" alt="AI robot">', head='<meta name="twitter:description" content="AI">'))
        self.assertEqual(r.count("ai-word"), 2)


class TestImgAlt(unittest.TestCase):
    def test_pass(self):
        self.assertEqual(rules(page('<img src="a.png" alt="A crew on a roof">')), [])

    def test_pass_decorative_marked(self):
        self.assertEqual(rules(page('<img src="a.png" alt="" role="presentation"><img src="b.png" alt="" aria-hidden="true">')), [])

    def test_fail_empty(self):
        self.assertEqual(rules(page('<img src="a.png" alt="">')), ["img-alt"])

    def test_fail_missing(self):
        self.assertEqual(rules(page('<img src="a.png">')), ["img-alt"])


class TestMeta(unittest.TestCase):
    def test_pass(self):
        self.assertEqual(rules(page()), [])

    def test_fail_description_missing(self):
        self.assertEqual(rules(page(desc=False)), ["meta-description"])

    def test_fail_description_empty(self):
        html = page(desc=False, head='<meta name="description" content="  ">')
        self.assertEqual(rules(html), ["meta-description"])

    def test_fail_og_all_missing(self):
        self.assertEqual(rules(page(og=False)), ["og-tags"] * len(cl.REQUIRED_OG))

    def test_fail_one_og_missing(self):
        html = page(og=False, head="".join('<meta property="%s" content="x">' % p for p in cl.REQUIRED_OG[:-1]))
        self.assertEqual(rules(html), ["og-tags"])

    def test_noindex_stub_exempt(self):
        self.assertEqual(rules(page(desc=False, og=False, head='<meta name="robots" content="noindex">')), [])


class TestDuplicateTitles(unittest.TestCase):
    def test_pass(self):
        self.assertEqual(cl.duplicate_titles([("a", "One"), ("b", "Two")]), [])

    def test_fail(self):
        f = cl.duplicate_titles([("a", "Same"), ("b", " same "), ("c", "Other")])
        self.assertEqual(sorted(x.path for x in f), ["a", "b"])
        self.assertTrue(all(x.rule == "duplicate-title" for x in f))

    def test_empty_titles_ignored(self):
        self.assertEqual(cl.duplicate_titles([("a", ""), ("b", None)]), [])

    def test_end_to_end_files(self):
        with tempfile.TemporaryDirectory() as d:
            for n in ("a.html", "b.html"):
                with open(os.path.join(d, n), "w") as fh:
                    fh.write(page(title="Dup"))
            self.assertEqual([f.rule for f in cl.lint_paths([d])], ["duplicate-title"] * 2)


class TestBadLink(unittest.TestCase):
    def test_pass(self):
        self.assertEqual(rules(page('<a href="https://survivesproduction.com/">x</a><a href="/jobs/">y</a>'
                                    '<svg xmlns="http://www.w3.org/2000/svg"></svg><a href="mailto:a@b.co">m</a>')), [])

    def test_fail_localhost(self):
        for u in ("http://localhost:8000/", "https://localhost/x", "//127.0.0.1/a"):
            self.assertEqual(rules(page('<a href="%s">x</a>' % u)), ["bad-link"], u)

    def test_fail_http(self):
        self.assertEqual(rules(page('<a href="http://example.com">x</a>')), ["bad-link"])

    def test_fail_http_in_src_and_og(self):
        r = rules(page('<img src="http://e.com/a.png" alt="a">', head='<meta property="og:image" content="http://e.com/a.png">'))
        self.assertEqual(r, ["bad-link", "bad-link"])

    def test_notlocalhost_lookalike_passes(self):
        self.assertEqual(rules(page('<a href="https://localhost.example.com/">x</a>')), [])


class TestPlaceholder(unittest.TestCase):
    def test_pass(self):
        self.assertEqual(rules(page("<p>Todos los dias. Attributes and stbd.</p>")), [])

    def test_fail_each_word(self):
        for w in ("Lorem ipsum dolor", "TODO fix", "TBD", "todo"):
            self.assertEqual(rules(page("<p>%s</p>" % w)), ["placeholder"], w)

    def test_fail_comment(self):
        self.assertEqual(rules(page("<!-- TODO(noah): x --><p>ok</p>")), ["placeholder"])

    def test_script_ignored(self):
        self.assertEqual(rules(page("<script>var TODO=1</script>")), [])


class TestCli(unittest.TestCase):
    def test_exit_codes_and_no_edit(self):
        with tempfile.TemporaryDirectory() as d:
            p = os.path.join(d, "x.html")
            with open(p, "w") as fh:
                fh.write(page("<p>AI</p>"))
            with open(p) as fh:
                before = fh.read()
            self.assertEqual(cl.main([p]), 1)
            with open(p) as fh:
                self.assertEqual(fh.read(), before)
            with open(p, "w") as fh:
                fh.write(page())
            self.assertEqual(cl.main([p]), 0)

    def test_missing_file_exit_2(self):
        self.assertEqual(cl.main(["/nonexistent/x.html"]), 2)


if __name__ == "__main__":
    unittest.main()
