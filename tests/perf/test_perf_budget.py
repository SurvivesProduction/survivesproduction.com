"""Unit tests for tools/perf_budget.py. Stdlib only, no network, temp dirs only.
Run: python3 -m unittest discover -s tests/perf -v
"""
import io
import json
import os
import struct
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "tools"))
import perf_budget as pb  # noqa: E402


def webp_vp8x(w, h):
    body = b"VP8X" + struct.pack("<I", 10) + b"\0\0\0\0" + (w - 1).to_bytes(3, "little") + (h - 1).to_bytes(3, "little")
    return b"RIFF" + struct.pack("<I", len(body) + 4) + b"WEBP" + body


def png(w, h):
    return b"\x89PNG\r\n\x1a\n" + struct.pack(">I", 13) + b"IHDR" + struct.pack(">II", w, h) + b"\x08\x06\0\0\0" + b"\0" * 8


class Site:
    """Build a throwaway site tree."""

    def __init__(self, test):
        self.tmp = tempfile.TemporaryDirectory()
        test.addCleanup(self.tmp.cleanup)
        self.root = self.tmp.name

    def put(self, rel, data):
        full = os.path.join(self.root, rel)
        os.makedirs(os.path.dirname(full), exist_ok=True)
        with open(full, "wb") as f:
            f.write(data if isinstance(data, bytes) else data.encode())

    def page(self, rel, head="", body=""):
        self.put(rel, "<!doctype html><html><head>%s</head><body>%s</body></html>" % (head, body))

    def one(self, rel="index.html"):
        return pb.measure_page(self.root, rel)


class ImageSizeTests(unittest.TestCase):
    def test_formats(self):
        self.assertEqual(pb.image_size(png(300, 200)), (300, 200))
        self.assertEqual(pb.image_size(webp_vp8x(448, 140)), (448, 140))
        self.assertEqual(pb.image_size(b"GIF89a" + struct.pack("<HH", 7, 9) + b"\0" * 8), (7, 9))
        jpg = b"\xff\xd8" + b"\xff\xc0" + struct.pack(">HBHH", 17, 8, 50, 60) + b"\0" * 12
        self.assertEqual(pb.image_size(jpg), (60, 50))

    def test_garbage_is_none(self):
        self.assertIsNone(pb.image_size(b"not an image"))
        self.assertIsNone(pb.image_size(b""))


class MeasureTests(unittest.TestCase):
    def test_total_counts_html_and_local_assets(self):
        s = Site(self)
        s.put("a.css", "x" * 1000)
        s.put("a.js", "y" * 500)
        s.page("index.html", '<link rel="stylesheet" href="/a.css">', '<script src="/a.js"></script>')
        r = s.one()
        html = r["html_bytes"]
        self.assertEqual(r["metrics"]["local_bytes"], html + 1500)
        self.assertEqual(r["metrics"]["largest_local_asset_bytes"], 1000)

    def test_blocking_rules(self):
        s = Site(self)
        for n in ("a", "b", "c", "d", "e"):
            s.put(n + ".js", "1")
        s.put("s.css", "p{}")
        s.page("index.html",
               '<script src="/a.js"></script><script src="/b.js" defer></script><script src="/c.js" async></script>'
               '<script src="/d.js" type="module"></script><link rel="stylesheet" href="/s.css">'
               '<link rel="stylesheet" href="/s.css" media="print">'
               '<link rel="stylesheet" href="https://cdn.example/x.css">',
               '<script src="/e.js"></script>')
        m = s.one()["metrics"]
        self.assertEqual(m["blocking_script_count"], 1)       # only a.js; body script is not render-blocking
        self.assertEqual(m["blocking_stylesheet_count"], 2)   # local + external, print one excluded
        self.assertEqual(m["blocking_external_count"], 1)
        self.assertEqual(m["external_request_count"], 1)

    def test_external_not_counted_in_bytes_and_deduped(self):
        s = Site(self)
        s.page("index.html", '<script src="https://x.example/a.js"></script><script src="//x.example/a.js"></script>')
        r = s.one()
        self.assertEqual(r["metrics"]["external_request_count"], 1)
        self.assertEqual(r["metrics"]["local_bytes"], r["html_bytes"])

    def test_css_url_and_import_followed(self):
        s = Site(self)
        s.put("css/main.css", "@import 'more.css'; a{background:url(../img/bg.png)}")
        s.put("css/more.css", "b{background:url('/img/two.png')}")
        s.put("img/bg.png", png(10, 10))
        s.put("img/two.png", png(10, 10))
        s.page("index.html", '<link rel="stylesheet" href="/css/main.css">')
        paths = {a["path"] for a in s.one()["assets"]}
        self.assertEqual(paths, {"css/main.css", "css/more.css", "img/bg.png", "img/two.png"})

    def test_data_uri_ignored(self):
        s = Site(self)
        s.page("index.html", '<link rel="icon" href="data:image/svg+xml,%3Csvg%3E">')
        self.assertEqual(s.one()["assets"], [])

    def test_runtime_json_counted_and_gated(self):
        s = Site(self)
        s.put("data/a.json", "{}" * 50)
        s.put("data/offer.json", "{}" * 10)
        s.page("index.html", "", '<script>fetch("/data/a.json")</script>')
        s.page("other.html", "", '<script>var u="/data/offer.json"</script>')   # named, never called
        s.page("caller.html", "", '<script>var u="/data/offer.json"; SP.offer().then(f)</script>')
        self.assertEqual([a["path"] for a in s.one("index.html")["assets"]], ["data/a.json"])
        self.assertEqual(s.one("other.html")["assets"], [])
        self.assertEqual([a["path"] for a in s.one("caller.html")["assets"]], ["data/offer.json"])

    def test_images_oversize_and_unsized(self):
        s = Site(self)
        s.put("ok.webp", webp_vp8x(448, 140))
        s.put("big.png", png(2000, 1000))
        s.page("index.html", "",
               '<img src="/ok.webp" width="224" height="70"><img src="/big.png" width="300" height="150">'
               '<img src="/ok.webp">')
        m = s.one()["metrics"]
        self.assertEqual(m["image_oversize_count"], 1)   # 448 == 2x224 is fine; 2000 > 2x300 is not
        self.assertEqual(m["image_unsized_count"], 1)

    def test_missing_file_reported(self):
        s = Site(self)
        s.page("index.html", '<link rel="stylesheet" href="/gone.css">')
        self.assertEqual(s.one()["missing"][0]["path"], "gone.css")

    def test_relative_urls_resolve_from_page_dir(self):
        s = Site(self)
        s.put("sub/x.js", "abc")
        s.page("sub/index.html", "", '<script src="x.js"></script>')
        self.assertEqual([a["path"] for a in s.one("sub/index.html")["assets"]], ["sub/x.js"])

    def test_list_pages(self):
        s = Site(self)
        s.page("index.html")
        s.page("offer/index.html")
        s.page("a/b/index.html")
        s.page(".hidden/index.html")
        s.put("notes.txt", "x")
        self.assertEqual(pb.list_pages(s.root), ["a/b/index.html", "index.html", "offer/index.html"])

    def test_cache_hints(self):
        s = Site(self)
        s.page("index.html")
        self.assertEqual(pb.cache_hints(s.root)["host_config_files"], [])
        s.put("_headers", "/*\n  Cache-Control: max-age=60")
        self.assertEqual(pb.cache_hints(s.root)["host_config_files"], ["_headers"])


class CompareTests(unittest.TestCase):
    def report(self, **over):
        m = {k: 0 for k in pb.METRICS}
        m.update(local_bytes=1000, local_gzip_bytes=500, largest_local_asset_bytes=400)
        m.update(over)
        return {"pages": [{"page": "index.html", "metrics": m, "missing": []}]}

    def budget(self, tol=5):
        return pb.build_budget(self.report(), tol)

    def test_equal_passes(self):
        self.assertEqual(pb.compare(self.report(), self.budget())[0], [])

    def test_bytes_within_tolerance_pass_and_over_fail(self):
        self.assertEqual(pb.compare(self.report(local_bytes=1050), self.budget())[0], [])
        f = pb.compare(self.report(local_bytes=1051), self.budget())[0]
        self.assertEqual(len(f), 1)
        self.assertIn("local_bytes 1051", f[0])

    def test_counts_have_no_slack(self):
        f = pb.compare(self.report(blocking_script_count=1), self.budget())[0]
        self.assertIn("blocking_script_count", f[0])

    def test_new_page_and_removed_page_fail(self):
        rep = self.report()
        rep["pages"].append({"page": "new/index.html", "metrics": rep["pages"][0]["metrics"], "missing": []})
        self.assertTrue(any("new/index.html" in x and "no budget" in x for x in pb.compare(rep, self.budget())[0]))
        b = self.budget()
        b["pages"]["gone.html"] = dict(b["pages"]["index.html"])
        self.assertTrue(any("gone.html" in x for x in pb.compare(self.report(), b)[0]))

    def test_improvement_is_a_note_not_a_failure(self):
        f, n = pb.compare(self.report(local_bytes=900), self.budget())
        self.assertEqual(f, [])
        self.assertEqual(len(n), 1)

    def test_missing_asset_fails(self):
        rep = self.report()
        rep["pages"][0]["missing"] = [{"path": "x.css", "via": "index.html"}]
        self.assertTrue(pb.compare(rep, self.budget())[0])

    def test_budget_missing_metric_fails(self):
        b = self.budget()
        del b["pages"]["index.html"]["local_bytes"]
        self.assertTrue(any("no local_bytes" in x for x in pb.compare(self.report(), b)[0]))


class CliTests(unittest.TestCase):
    def run_cli(self, *argv):
        out, err = io.StringIO(), io.StringIO()
        code = pb.main(list(argv), out=out, err=err)
        return code, out.getvalue(), err.getvalue()

    def site(self):
        s = Site(self)
        s.put("a.js", "z" * 2000)
        s.page("index.html", '<link rel="stylesheet" href="/s.css">', '<script src="/a.js"></script>')
        s.put("s.css", "p{}")
        return s

    def test_update_then_check_passes_then_regression_fails(self):
        s = self.site()
        self.assertEqual(self.run_cli("update", "--root", s.root)[0], 0)
        self.assertTrue(os.path.isfile(os.path.join(s.root, "tests", "perf", "budget.json")))
        code, out, _ = self.run_cli("check", "--root", s.root)
        self.assertEqual(code, 0)
        self.assertIn("OK", out)
        # incompressible 20 KB blows the budget
        s.put("a.js", os.urandom(10000).hex())
        code, out, _ = self.run_cli("check", "--root", s.root)
        self.assertEqual(code, 1)
        self.assertIn("FAIL: index.html: local_bytes", out)

    def test_new_blocking_script_in_head_fails(self):
        s = self.site()
        self.run_cli("update", "--root", s.root)
        s.page("index.html", '<link rel="stylesheet" href="/s.css"><script src="/a.js"></script>')
        s.put("a.js", "z" * 2000)
        code, out, _ = self.run_cli("check", "--root", s.root)
        self.assertEqual(code, 1)
        self.assertIn("blocking_script_count", out)

    def test_no_budget_and_bad_budget_are_exit_2(self):
        s = self.site()
        self.assertEqual(self.run_cli("check", "--root", s.root)[0], 2)
        os.makedirs(os.path.join(s.root, "tests", "perf"))
        with open(os.path.join(s.root, "tests", "perf", "budget.json"), "w") as f:
            f.write("{nope")
        self.assertEqual(self.run_cli("check", "--root", s.root)[0], 2)

    def test_measure_prints_and_json_parses(self):
        s = self.site()
        code, out, _ = self.run_cli("measure", "--root", s.root)
        self.assertEqual(code, 0)
        self.assertIn("index.html", out)
        code, out, _ = self.run_cli("measure", "--json", "--root", s.root)
        self.assertEqual(json.loads(out)["pages"][0]["page"], "index.html")

    def test_bad_root_is_exit_2(self):
        self.assertEqual(self.run_cli("measure", "--root", "/nonexistent-root-xyz")[0], 2)

    def test_real_repo_measures_without_crashing(self):
        code, out, _ = self.run_cli("measure")
        self.assertEqual(code, 0)
        self.assertIn("index.html", out)


if __name__ == "__main__":
    unittest.main()
