"""Unit tests for tools/csp_check.py. Stdlib only, no network, no timers.
Run: python3 -m unittest tests/csp/test_csp_check.py   (or python3 tests/csp/test_csp_check.py)"""
import importlib.util
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
TOOL = ROOT / "tools" / "csp_check.py"
spec = importlib.util.spec_from_file_location("csp_check", TOOL)
cc = importlib.util.module_from_spec(spec)
spec.loader.exec_module(cc)

GOOD_CSP = ("default-src 'self'; script-src 'self' https://static.cloudflareinsights.com; "
            "style-src-elem 'self'; style-src-attr 'none'; object-src 'none'")


def page(body="", head="", csp=GOOD_CSP):
    meta = '<meta http-equiv="Content-Security-Policy" content="%s">' % csp if csp is not None else ""
    return "<!doctype html><html><head><meta charset=utf-8>%s%s</head><body>%s</body></html>" % (meta, head, body)


class Inline(unittest.TestCase):
    def errs(self, **kw):
        return cc.analyse(page(**kw))["errors"]

    def test_clean_page(self):
        r = cc.analyse(page(head='<script src="/a.js"></script>', body="<p>x</p>"))
        self.assertEqual(r["errors"], [])
        self.assertEqual(r["counts"]["inline_scripts"], 0)

    def test_inline_script_fails(self):
        e = self.errs(body="<script>alert(1)</script>")
        self.assertEqual(len(e), 1)
        self.assertIn("inline <script>", e[0])

    def test_empty_and_module_inline_scripts_fail(self):
        self.assertEqual(len(self.errs(body="<script></script>")), 1)
        self.assertEqual(len(self.errs(body='<script type="module">import "x"</script>')), 1)

    def test_external_script_with_attrs_passes(self):
        self.assertEqual(self.errs(body="<script type='module' src='https://static.cloudflareinsights.com/b.js' data-cf-beacon='{\"t\":1}'></script>"), [])

    def test_json_data_block_not_a_violation(self):
        r = cc.analyse(page(body='<script type="application/ld+json">{"a":1}</script>'))
        self.assertEqual(r["errors"], [])
        self.assertEqual(r["counts"]["data_blocks"], 1)
        self.assertEqual(r["counts"]["inline_scripts"], 0)

    def test_importmap_is_code(self):
        self.assertEqual(len(self.errs(body='<script type="importmap">{"imports":{}}</script>')), 1)

    def test_on_handlers_fail(self):
        for h in ("onclick", "onload", "onerror", "onmouseover", "ONCLICK"):
            e = self.errs(body='<button %s="x()">b</button>' % h)
            self.assertEqual(len(e), 1, h)
            self.assertIn("inline handler", e[0])

    def test_non_handler_attrs_with_on_prefix_data_attrs_pass(self):
        self.assertEqual(self.errs(body='<div data-onclick="x" class="one"></div>'), [])

    def test_javascript_url_fails(self):
        self.assertEqual(len(self.errs(body='<a href="javascript:void(0)">x</a>')), 1)
        self.assertEqual(len(self.errs(body='<a href=" JaVa\tScript:alert(1)">x</a>')), 1)

    def test_script_text_in_comment_or_string_is_not_a_script(self):
        self.assertEqual(self.errs(body="<!-- <script>x</script> --><p>onclick= and javascript: in text</p>"), [])

    def test_line_numbers(self):
        e = cc.analyse("<html>\n<head>\n<meta http-equiv=\"Content-Security-Policy\" content=\"default-src 'self'\">\n</head><body>\n<script>1</script></body></html>")["errors"]
        self.assertTrue(e[0].startswith("line 5:"), e)


class Csp(unittest.TestCase):
    def errs(self, csp):
        return cc.analyse(page(csp=csp))["errors"]

    def test_missing_meta_fails(self):
        self.assertIn("missing CSP meta", self.errs(None))

    def test_unsafe_inline_in_script_src_fails(self):
        e = self.errs("default-src 'self'; script-src 'self' 'unsafe-inline'")
        self.assertTrue(any("'unsafe-inline'" in x for x in e), e)

    def test_unsafe_inline_via_default_src_fails(self):
        e = self.errs("default-src 'self' 'unsafe-inline'")
        self.assertTrue(any("default-src" in x for x in e), e)

    def test_unsafe_eval_fails(self):
        self.assertTrue(any("unsafe-eval" in x for x in self.errs("script-src 'self' 'unsafe-eval'")))

    def test_script_src_overrides_default_src(self):
        # default-src has unsafe-inline but script-src is strict: scripts are fine, styles are reported
        r = cc.analyse(page(csp="default-src 'self' 'unsafe-inline'; script-src 'self'"))
        self.assertEqual(r["errors"], [])
        self.assertEqual(len(r["style"]), 2)  # style-src-elem and style-src-attr fall back to default-src

    def test_no_script_src_and_no_default_fails(self):
        self.assertTrue(any("no script-src" in x for x in self.errs("img-src 'self'")))

    def test_style_unsafe_inline_reported_not_failed(self):
        r = cc.analyse(page(csp="default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'"))
        self.assertEqual(r["errors"], [])
        self.assertEqual(len(r["style"]), 2)

    def test_hash_csp_style_is_not_unsafe_inline(self):
        r = cc.analyse(page(csp="default-src 'self'; script-src 'self'; style-src-attr 'unsafe-hashes' 'sha256-abc='"))
        self.assertEqual(r["style"], [])

    def test_first_duplicate_directive_wins(self):
        self.assertEqual(self.errs("script-src 'self'; script-src 'unsafe-inline'"), [])


class Style(unittest.TestCase):
    BODY = '<style>p{color:red}</style><p style="margin:0">x</p>'

    def test_style_reported_separately_and_counted(self):
        r = cc.analyse(page(body=self.BODY))
        self.assertEqual(r["errors"], [])
        self.assertEqual(r["counts"]["style_blocks"], 1)
        self.assertEqual(r["counts"]["style_attrs"], 1)
        self.assertEqual(len(r["style"]), 2)

    def test_strict_style_turns_them_into_failures(self):
        r = cc.analyse(page(body=self.BODY), strict_style=True)
        self.assertEqual(len(r["errors"]), 2)
        self.assertTrue(all(e.startswith("style: ") for e in r["errors"]))


class Cli(unittest.TestCase):
    def run_cli(self, files, *flags):
        with tempfile.TemporaryDirectory() as d:
            for name, text in files.items():
                (Path(d) / name).write_text(text)
            p = subprocess.run([sys.executable, "-I", str(TOOL), *flags, d], capture_output=True, text=True, timeout=30)
        return p.returncode, p.stdout, p.stderr

    def test_exit_0_clean(self):
        rc, out, _ = self.run_cli({"a.html": page()})
        self.assertEqual(rc, 0, out)
        self.assertIn("0 violations", out)

    def test_exit_1_on_inline_script_and_names_file(self):
        rc, out, _ = self.run_cli({"a.html": page(), "b.html": page(body="<script>1</script>")})
        self.assertEqual(rc, 1)
        self.assertIn("FAIL", out)
        self.assertIn("ok   ", out)

    def test_style_does_not_fail_but_strict_does(self):
        files = {"a.html": page(body='<p style="x:y">z</p>')}
        self.assertEqual(self.run_cli(files)[0], 0)
        self.assertEqual(self.run_cli(files, "--strict-style")[0], 1)

    def test_json_output(self):
        rc, out, _ = self.run_cli({"a.html": page(body="<script>1</script>")}, "--json")
        self.assertEqual(rc, 1)
        data = json.loads(out)
        self.assertEqual(next(iter(data.values()))["counts"]["inline_scripts"], 1)

    def test_unknown_flag_and_empty_dir_are_usage_errors(self):
        self.assertEqual(self.run_cli({"a.html": page()}, "--bogus")[0], 2)
        self.assertEqual(self.run_cli({})[0], 2)

    def test_skips_git_dir(self):
        with tempfile.TemporaryDirectory() as d:
            (Path(d) / ".git").mkdir()
            (Path(d) / ".git" / "x.html").write_text("<script>1</script>")
            (Path(d) / "ok.html").write_text(page())
            p = subprocess.run([sys.executable, "-I", str(TOOL), d], capture_output=True, text=True, timeout=30)
        self.assertEqual(p.returncode, 0, p.stdout)


class RealPages(unittest.TestCase):
    """The repo's own pages: no inline script, no handler, no javascript: URL, no unsafe-inline for scripts."""
    def test_repo_pages_have_no_inline_code(self):
        files = cc.collect([ROOT])
        self.assertGreaterEqual(len(files), 6)
        for f in files:
            r = cc.analyse(f.read_text(encoding="utf-8"))
            self.assertEqual(r["errors"], [], str(f))


if __name__ == "__main__":
    unittest.main()
