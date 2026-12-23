"""Unit tests for tools/perf_budget.py. Offline, stdlib, temp-dir fake sites."""
import contextlib
import io
import json
import os
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.normpath(os.path.join(HERE, "..", ".."))
sys.path.insert(0, os.path.join(REPO, "tools"))
import perf_budget as pb  # noqa: E402

PAGE = """<!doctype html><html><head>
<script>var a=1</script>
<link rel="stylesheet" href="https://fonts.example/css">
<link rel="stylesheet" href="/assets/a.css">
%s
</head><body>
<img src="/assets/i.webp" width="10" height="5">
<img src="/assets/j.webp" loading="lazy">
<script src="/assets/a.js"></script>
</body></html>"""


def make_site(extra_head="", page_name="index.html"):
    d = tempfile.mkdtemp()
    os.makedirs(os.path.join(d, "assets"))
    os.makedirs(os.path.join(d, "data"))
    for name, n in [("assets/a.css", 100), ("assets/a.js", 200), ("assets/i.webp", 300),
                    ("assets/j.webp", 400), ("data/x.json", 50)]:
        with open(os.path.join(d, name), "wb") as f:
            f.write(b"x" * n if not name.endswith(".js") else b'fetch("/data/x.json");' + b" " * 178)
    with open(os.path.join(d, page_name), "w") as f:
        f.write(PAGE % extra_head)
    return d


def run_cli(args):
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        code = pb.main(args)
    return code, out.getvalue() + err.getvalue()


class Measure(unittest.TestCase):
    def test_counts_and_kinds(self):
        d = make_site()
        m = pb.measure_page(d, "index.html")
        mt = m["metrics"]
        self.assertEqual(mt["css_bytes"], 100)
        self.assertEqual(mt["script_bytes"], 200)
        self.assertEqual(mt["image_bytes"], 700)
        self.assertEqual(mt["data_bytes"], 50)  # found via the script's /data literal
        self.assertEqual(mt["external_hosts"], 1)
        self.assertEqual(mt["requests"], 1 + 5 + 1)  # html + 5 local + 1 external css
        self.assertEqual(mt["images_without_size"], 1)
        self.assertEqual(mt["images_without_lazy"], 1)
        self.assertEqual(mt["total_bytes"], mt["html_bytes"] + 100 + 200 + 700 + 50)
        self.assertEqual(m["missing"], [])

    def test_blocking_detection(self):
        d = make_site('<script src="/assets/a.js"></script><script src="/assets/a.js" defer></script>'
                      '<script type="module" src="/assets/a.js"></script>')
        mt = pb.measure_page(d, "index.html")["metrics"]
        self.assertEqual(mt["blocking_js"], 1)   # only the plain head script
        self.assertEqual(mt["blocking_css"], 2)  # external + local head stylesheet

    def test_missing_file_reported(self):
        d = make_site('<link rel="stylesheet" href="/assets/gone.css">')
        self.assertEqual(pb.measure_page(d, "index.html")["missing"], ["assets/gone.css"])

    def test_relative_and_data_uri_refs(self):
        self.assertEqual(pb._local("a.css", "offer/index.html"), "offer/a.css")
        self.assertEqual(pb._local("../assets/a.css", "offer/index.html"), "assets/a.css")
        self.assertIsNone(pb._local("data:image/png;base64,AA", "index.html"))
        self.assertIsNone(pb._local("https://x.example/a.js", "index.html"))
        self.assertIsNone(pb._local("//x.example/a.js", "index.html"))


class Compare(unittest.TestCase):
    def setUp(self):
        self.d = make_site()
        self.res = pb.measure(self.d, ["index.html"])
        self.budget = pb.make_budget(self.res)

    def test_at_budget_passes(self):
        fails, notes = pb.compare(self.res, self.budget)
        self.assertEqual((fails, notes), ([], []))

    def test_growth_fails(self):
        with open(os.path.join(self.d, "assets/a.css"), "ab") as f:
            f.write(b"y" * 5)
        fails, _ = pb.compare(pb.measure(self.d, ["index.html"]), self.budget)
        self.assertTrue(any("css_bytes 105 > budget 100 (+5)" in x for x in fails), fails)
        self.assertTrue(any("total_bytes" in x for x in fails))

    def test_new_blocking_script_fails(self):
        with open(os.path.join(self.d, "index.html"), "w") as f:
            f.write(PAGE % '<script src="/assets/a.js"></script>')
        fails, _ = pb.compare(pb.measure(self.d, ["index.html"]), self.budget)
        self.assertTrue(any("blocking_js 1 > budget 0" in x for x in fails), fails)

    def test_improvement_is_note_not_failure(self):
        with open(os.path.join(self.d, "assets/i.webp"), "wb") as f:
            f.write(b"x")
        fails, notes = pb.compare(pb.measure(self.d, ["index.html"]), self.budget)
        self.assertEqual(fails, [])
        self.assertTrue(any("image_bytes" in n for n in notes))

    def test_page_without_budget_and_budget_without_page_fail(self):
        fails, _ = pb.compare(self.res, {"pages": {}})
        self.assertTrue(any("no budget entry" in x for x in fails))
        b = json.loads(json.dumps(self.budget))
        b["pages"]["gone/index.html"] = b["pages"]["index.html"]
        fails, _ = pb.compare(self.res, b)
        self.assertTrue(any("gone/index.html: page in budget but not found" in x for x in fails))

    def test_missing_metric_in_budget_fails(self):
        del self.budget["pages"]["index.html"]["requests"]
        fails, _ = pb.compare(self.res, self.budget)
        self.assertTrue(any("budget has no requests" in x for x in fails))

    def test_missing_referenced_file_fails(self):
        with open(os.path.join(self.d, "index.html"), "w") as f:
            f.write(PAGE % '<link rel="stylesheet" href="/assets/gone.css">')
        fails, _ = pb.compare(pb.measure(self.d, ["index.html"]), self.budget)
        self.assertTrue(any("missing" in x for x in fails), fails)


class Cli(unittest.TestCase):
    def test_update_then_check_then_regress(self):
        d = make_site()
        code, out = run_cli(["check", "--root", d])
        self.assertEqual(code, 2)  # no budget file yet
        self.assertEqual(run_cli(["update", "--root", d])[0], 0)
        code, out = run_cli(["check", "--root", d])
        self.assertEqual(code, 0, out)
        self.assertIn("perf budget: ok", out)
        with open(os.path.join(d, "assets/a.js"), "ab") as f:
            f.write(b" " * 10)
        code, out = run_cli(["check", "--root", d])
        self.assertEqual(code, 1)
        self.assertIn("FAIL: index.html: script_bytes 210 > budget 200", out)

    def test_measure_json_and_empty_root(self):
        d = make_site()
        code, out = run_cli(["measure", "--json", "--root", d])
        self.assertEqual(code, 0)
        self.assertIn("index.html", json.loads(out))
        self.assertEqual(run_cli(["measure", "--root", tempfile.mkdtemp()])[0], 2)


class RealRepo(unittest.TestCase):
    """The committed budget must hold for the committed site."""
    def test_repo_within_budget(self):
        if not os.path.isfile(os.path.join(REPO, pb.DEFAULT_BUDGET)):
            self.skipTest("no budget file")
        code, out = run_cli(["check", "--root", REPO])
        self.assertEqual(code, 0, out)


if __name__ == "__main__":
    unittest.main()
