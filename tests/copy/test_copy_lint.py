"""Unit tests for tools/copy_lint.py. Stdlib only, no network, no timers.
Run: python3 -m unittest discover -s tests/copy -v   (from the repo root)"""
import importlib.util
import io
import contextlib
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
spec = importlib.util.spec_from_file_location("copy_lint", ROOT / "tools" / "copy_lint.py")
cl = importlib.util.module_from_spec(spec)
spec.loader.exec_module(cl)

HEAD = ('<title>T</title><meta name="description" content="d">'
        '<meta property="og:title" content="t"><meta property="og:description" content="d">'
        '<meta property="og:type" content="website"><meta property="og:url" content="https://x.test/">'
        '<meta property="og:image" content="https://x.test/i.png">')


def page(body="<p>Hello</p>", head=HEAD):
    return "<!DOCTYPE html><html><head>%s</head><body>%s</body></html>" % (head, body)


def rules(html, **kw):
    return sorted({r for r, _, _ in cl.lint_page(html, **kw)[0]})


class Baseline(unittest.TestCase):
    def test_clean_page_has_no_findings(self):
        self.assertEqual(rules(page()), [])


class AiWord(unittest.TestCase):
    def test_pass(self):
        # words that merely contain the letters, and AI only inside a script, are fine
        self.assertEqual(rules(page("<p>Said it was Air, aid and MAIL.</p><script>var AI=1</script>")), [])

    def test_fail_body(self):
        self.assertIn("AI_WORD", rules(page("<p>Powered by AI today</p>")))

    def test_fail_dotted_and_hyphenated(self):
        self.assertIn("AI_WORD", rules(page("<p>An A.I. helper</p>")))
        self.assertIn("AI_WORD", rules(page("<p>AI-powered</p>")))

    def test_fail_in_meta_alt_title(self):
        self.assertIn("AI_WORD", rules(page(head=HEAD.replace('content="d">', 'content="AI tools">', 1))))
        self.assertIn("AI_WORD", rules(page('<img src="a.png" alt="AI robot">')))
        self.assertIn("AI_WORD", rules(page(head=HEAD.replace("<title>T", "<title>AI T"))))

    def test_lowercase_ai_not_flagged(self):
        self.assertEqual(rules(page("<p>ai</p>")), [])


class AltEmpty(unittest.TestCase):
    def test_pass_real_alt(self):
        self.assertEqual(rules(page('<img src="a.png" alt="A crew on a roof">')), [])

    def test_pass_decorative(self):
        self.assertEqual(rules(page('<img src="a.png" alt="" role="presentation">')), [])
        self.assertEqual(rules(page('<img src="a.png" alt="" aria-hidden="true">')), [])

    def test_pass_inside_named_link(self):
        self.assertEqual(rules(page('<a href="/" aria-label="Home"><img src="a.png" alt=""></a>')), [])
        self.assertEqual(rules(page('<a href="/"><img src="a.png" alt=""><span>Home</span></a>')), [])

    def test_fail_empty_alt(self):
        self.assertIn("ALT_EMPTY", rules(page('<img src="a.png" alt="">')))
        self.assertIn("ALT_EMPTY", rules(page('<img src="a.png" alt="  ">')))

    def test_fail_missing_alt(self):
        self.assertIn("ALT_EMPTY", rules(page('<img src="a.png">')))

    def test_fail_empty_alt_in_unnamed_link(self):
        self.assertIn("ALT_EMPTY", rules(page('<a href="/"><img src="a.png" alt=""></a>')))


class MetaDesc(unittest.TestCase):
    def test_pass(self):
        self.assertNotIn("META_DESC", rules(page()))

    def test_fail_missing(self):
        self.assertIn("META_DESC", rules(page(head=HEAD.replace('<meta name="description" content="d">', ""))))

    def test_fail_empty(self):
        self.assertIn("META_DESC", rules(page(head=HEAD.replace('name="description" content="d"', 'name="description" content=" "'))))

    def test_noindex_page_skipped_unless_asked(self):
        h = "<title>T</title><meta name=\"robots\" content=\"noindex\">"
        self.assertEqual(rules(page(head=h)), [])
        self.assertIn("META_DESC", rules(page(head=h), include_noindex=True))


class OgTags(unittest.TestCase):
    def test_pass(self):
        self.assertNotIn("OG_TAGS", rules(page()))

    def test_fail_each_missing_tag(self):
        for tag in cl.REQUIRED_OG:
            head = HEAD.replace('<meta property="%s"' % tag, '<meta property="x-%s"' % tag)
            self.assertNotEqual(head, HEAD, tag)
            self.assertIn("OG_TAGS", rules(page(head=head)), tag)

    def test_fail_empty_value(self):
        head = HEAD.replace('property="og:title" content="t"', 'property="og:title" content=""')
        self.assertIn("OG_TAGS", rules(page(head=head)))


class DupTitle(unittest.TestCase):
    def _files(self, *htmls):
        d = tempfile.TemporaryDirectory()
        self.addCleanup(d.cleanup)
        out = []
        for i, h in enumerate(htmls):
            f = Path(d.name) / ("p%d.html" % i)
            f.write_text(h)
            out.append(f)
        return out

    def test_pass_distinct_titles(self):
        files = self._files(page(head=HEAD), page(head=HEAD.replace("<title>T", "<title>Other")))
        self.assertEqual([f for f in cl.lint_files(files) if f["rule"] == "DUP_TITLE"], [])

    def test_fail_same_title_ignoring_case_and_space(self):
        files = self._files(page(head=HEAD), page(head=HEAD.replace("<title>T", "<title> t ")))
        got = [f for f in cl.lint_files(files) if f["rule"] == "DUP_TITLE"]
        self.assertEqual(len(got), 2)

    def test_fail_missing_title(self):
        files = self._files(page(head=HEAD.replace("<title>T</title>", "")))
        self.assertEqual([f["rule"] for f in cl.lint_files(files)], ["DUP_TITLE"])


class LinkLocalhost(unittest.TestCase):
    def test_pass(self):
        self.assertEqual(rules(page('<a href="https://example.com/localhost-guide">ok</a>')), [])

    def test_fail_variants(self):
        for u in ("http://localhost:8000/", "https://localhost/x", "//127.0.0.1/x", "http://0.0.0.0/", "http://[::1]/"):
            self.assertIn("LINK_LOCALHOST", rules(page('<a href="%s">x</a>' % u)), u)

    def test_fail_in_og_url_and_img(self):
        self.assertIn("LINK_LOCALHOST", rules(page(head=HEAD.replace("https://x.test/i.png", "http://localhost/i.png"))))
        self.assertIn("LINK_LOCALHOST", rules(page('<img src="http://localhost/a.png" alt="a">')))

    def test_localhost_not_double_counted_as_http(self):
        self.assertNotIn("LINK_HTTP", rules(page('<a href="http://localhost/">x</a>')))


class LinkHttp(unittest.TestCase):
    def test_pass_https_relative_mailto(self):
        self.assertEqual(rules(page('<a href="https://a.test">a</a><a href="/x">b</a><a href="mailto:a@b.test">c</a>')), [])

    def test_pass_svg_namespace_and_text_mention(self):
        self.assertEqual(rules(page('<svg xmlns="http://www.w3.org/2000/svg"></svg><p>never use http://</p>')), [])

    def test_fail(self):
        self.assertIn("LINK_HTTP", rules(page('<a href="http://example.com">x</a>')))
        self.assertIn("LINK_HTTP", rules(page('<a href="HTTP://example.com">x</a>')))
        self.assertIn("LINK_HTTP", rules(page('<link rel="canonical" href="http://example.com/">')))


class Placeholder(unittest.TestCase):
    def test_pass(self):
        self.assertEqual(rules(page("<p>Autodoc, tbdx and stodo are not placeholders</p>")), [])

    def test_fail_each(self):
        for w in ("Lorem ipsum dolor", "TODO fix this", "TBD", "price: tbd"):
            self.assertIn("PLACEHOLDER", rules(page("<p>%s</p>" % w)), w)

    def test_html_comment_not_public(self):
        self.assertEqual(rules(page("<!-- TODO(noah): later --><p>fine</p>")), [])

    def test_fail_in_meta_description(self):
        self.assertIn("PLACEHOLDER", rules(page(head=HEAD.replace('content="d">', 'content="lorem">', 1))))


class Cli(unittest.TestCase):
    def run_main(self, argv):
        out = io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(io.StringIO()):
            code = cl.main(argv)
        return code, out.getvalue()

    def test_exit_codes_and_directory_walk(self):
        with tempfile.TemporaryDirectory() as d:
            (Path(d) / "sub").mkdir()
            (Path(d) / "index.html").write_text(page())
            self.assertEqual(self.run_main([d])[0], 0)
            (Path(d) / "sub" / "index.html").write_text(page("<p>TODO</p>", head=HEAD.replace("<title>T", "<title>U")))
            code, out = self.run_main([d])
            self.assertEqual(code, 1)
            self.assertIn("PLACEHOLDER", out)

    def test_unknown_flag_is_usage_error(self):
        self.assertEqual(self.run_main(["--nope"])[0], 2)

    def test_missing_file_is_error(self):
        self.assertEqual(self.run_main(["/nonexistent/x.html"])[0], 2)


if __name__ == "__main__":
    unittest.main()
