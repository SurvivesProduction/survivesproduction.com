"""Unit tests for tools/csp_check.py (stdlib unittest, no network, no browser).
Run: python3 -m unittest discover -s tests/csp -v"""
import sys, tempfile, unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(ROOT / "tools"))
import csp_check as C  # noqa: E402

CLEAN = '<!doctype html><meta http-equiv="Content-Security-Policy" content="default-src \'self\'; script-src \'self\'"><body><script src="/a.js"></script><p>x</p></body>'


class Html(unittest.TestCase):
    def fails(self, html):
        return C.scan_html(html)["fail"]

    def test_clean_page_passes(self):
        self.assertEqual(self.fails(CLEAN), [])

    def test_inline_script_fails_with_line(self):
        f = self.fails("<p>a</p>\n<script>x=1</script>")
        self.assertEqual(len(f), 1); self.assertIn("line 2", f[0]); self.assertIn("inline <script>", f[0])

    def test_inline_module_and_importmap_fail(self):
        self.assertEqual(len(self.fails('<script type="module">1</script>')), 1)
        self.assertEqual(len(self.fails('<script type="importmap">{}</script>')), 1)

    def test_json_data_block_ignored(self):
        self.assertEqual(self.fails('<script type="application/ld+json">{"a":1}</script>'), [])

    def test_external_script_ok(self):
        self.assertEqual(self.fails('<script src="/x.js"></script>'), [])

    def test_on_handlers_fail(self):
        f = self.fails('<button onclick="x()">b</button><body onload=y()>')
        self.assertEqual(len(f), 2)

    def test_handler_name_case_insensitive(self):
        self.assertEqual(len(self.fails('<a ONCLICK="x()">a</a>')), 1)

    def test_non_event_attr_ok(self):
        self.assertEqual(self.fails('<div data-online="1" content="a">x</div>'), [])

    def test_javascript_url_fails(self):
        self.assertEqual(len(self.fails('<a href="javascript:void(0)">x</a>')), 1)
        self.assertEqual(len(self.fails('<a href=" JavaScript:x()">x</a>')), 1)

    def test_unsafe_inline_in_meta_fails(self):
        h = '<meta http-equiv="Content-Security-Policy" content="default-src \'self\'; style-src \'unsafe-inline\'">'
        f = self.fails(h)
        self.assertEqual(len(f), 1); self.assertIn("style-src", f[0])

    def test_unsafe_inline_text_outside_meta_ignored(self):
        self.assertEqual(self.fails("<p>'unsafe-inline' is bad</p>"), [])

    def test_styles_reported_not_failed(self):
        r = C.scan_html('<style>a{}</style>\n<p style="color:red">x</p><i style="a:b"></i>')
        self.assertEqual(r["fail"], [])
        self.assertEqual(r["style_blocks"], [1]); self.assertEqual(r["style_attrs"], [2, 2])


class Js(unittest.TestCase):
    def test_flags(self):
        for src in ['el.setAttribute("style","a:b")', "x = eval(s)", "new Function('a')",
                    "h = '<div style=\"w:1\">'", "h = '<b onclick=\"f()\">'", "h='<style>a{}</style>'"]:
            self.assertTrue(C.scan_js(src), src)

    def test_cssom_and_comments_ok(self):
        for src in ["el.style.width = '3px'", "// setAttribute('style','x')", "var s = 'evaluate(x)'",
                    "e.dataset.style = 1", "x.style.flexGrow = n"]:
            self.assertEqual(C.scan_js(src), [], src)


class Runner(unittest.TestCase):
    def tree(self, files):
        d = tempfile.TemporaryDirectory(); self.addCleanup(d.cleanup)
        root = Path(d.name)
        for n, t in files.items():
            (root / n).parent.mkdir(parents=True, exist_ok=True); (root / n).write_text(t)
        return root

    def test_exit_codes_and_discovery(self):
        root = self.tree({"index.html": CLEAN, "sub/a.html": "<script>1</script>", "tests/x.html": "<script>1</script>"})
        res = C.run(root, C.default_pages(root))
        self.assertEqual(sorted(res["pages"]), ["index.html", "sub/a.html"])  # tests/ skipped
        self.assertEqual(res["fail"], 1)
        self.assertEqual(C.main(["--root", str(root)]), 1)
        self.assertEqual(C.main(["--root", str(root), str(root / "index.html")]), 0)

    def test_style_attrs_pass_unless_strict(self):
        root = self.tree({"index.html": '<p style="a:b">x</p>'})
        self.assertEqual(C.main(["--root", str(root)]), 0)
        self.assertEqual(C.main(["--root", str(root), "--strict-styles"]), 1)

    def test_js_scan_and_no_js(self):
        root = self.tree({"index.html": CLEAN, "assets/a.js": "e.setAttribute('style','x')"})
        self.assertEqual(C.main(["--root", str(root)]), 1)
        self.assertEqual(C.main(["--root", str(root), "--no-js"]), 0)


class RealRepo(unittest.TestCase):
    """The checked-in pages must stay free of inline script and handlers."""
    def test_repo_pages_clean(self):
        res = C.run(ROOT, C.default_pages(ROOT))
        self.assertEqual(len(res["pages"]), 6)
        self.assertEqual(res["fail"], 0, res)

    def test_repo_style_counts_documented(self):
        res = C.run(ROOT, C.default_pages(ROOT))
        self.assertEqual((res["style_blocks"], res["style_attrs"]), (3, 12))  # update docs/csp-no-unsafe-inline.md if this moves


if __name__ == "__main__":
    unittest.main()
