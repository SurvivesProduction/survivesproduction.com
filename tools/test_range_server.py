"""Tests for tools/range_server.py (standard library only).
UNRUN: written without being executed (the integrator queues the run). Run: python3 -m unittest tools/test_range_server.py -v
Starts the server on a free port in a thread, over a temp folder with known bytes. No network beyond 127.0.0.1."""
import http.client, os, sys, tempfile, threading, unittest
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import range_server

DATA = bytes(range(256)) * 4  # 1024 bytes


class T(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        root = os.path.join(cls.tmp.name, "site"); os.makedirs(root)
        for name, body in {"film.mp4": DATA, "a.mp3": DATA, "i.webp": DATA, "p.html": b"<p>x</p>", "s.js": b"1", "c.css": b"a{}", "d.json": b"{}"}.items():
            open(os.path.join(root, name), "wb").write(body)
        open(os.path.join(cls.tmp.name, "secret.txt"), "w").write("secret")  # outside the root
        os.makedirs(os.path.join(root, "sub")); open(os.path.join(root, "sub", "index.html"), "w").write("sub")
        cls.srv = range_server.make_server(root, 0, "127.0.0.1")
        cls.port = cls.srv.server_address[1]
        threading.Thread(target=cls.srv.serve_forever, daemon=True).start()

    @classmethod
    def tearDownClass(cls):
        cls.srv.shutdown(); cls.srv.server_close(); cls.tmp.cleanup()

    def req(self, method, path, headers=None):
        c = http.client.HTTPConnection("127.0.0.1", self.port, timeout=5)
        c.request(method, path, headers=headers or {}); r = c.getresponse(); body = r.read(); c.close(); return r, body

    def test_full_200(self):
        r, b = self.req("GET", "/film.mp4")
        self.assertEqual(r.status, 200); self.assertEqual(b, DATA)
        self.assertEqual(r.getheader("Accept-Ranges"), "bytes"); self.assertEqual(r.getheader("Content-Length"), "1024")

    def test_partial_206(self):
        r, b = self.req("GET", "/film.mp4", {"Range": "bytes=10-19"})
        self.assertEqual(r.status, 206); self.assertEqual(b, DATA[10:20])
        self.assertEqual(r.getheader("Content-Range"), "bytes 10-19/1024"); self.assertEqual(r.getheader("Content-Length"), "10")

    def test_open_ended_range(self):
        r, b = self.req("GET", "/film.mp4", {"Range": "bytes=1000-"})
        self.assertEqual(r.status, 206); self.assertEqual(b, DATA[1000:]); self.assertEqual(r.getheader("Content-Range"), "bytes 1000-1023/1024")

    def test_end_past_size_is_clamped(self):
        r, b = self.req("GET", "/film.mp4", {"Range": "bytes=1020-9999"})
        self.assertEqual(r.status, 206); self.assertEqual(b, DATA[1020:])

    def test_suffix_range(self):
        r, b = self.req("GET", "/film.mp4", {"Range": "bytes=-16"})
        self.assertEqual(r.status, 206); self.assertEqual(b, DATA[-16:]); self.assertEqual(r.getheader("Content-Range"), "bytes 1008-1023/1024")

    def test_bad_ranges_416(self):
        for rng in ("bytes=5000-6000", "bytes=20-10", "bytes=-0", "bytes=abc", "bytes=-"):
            r, _ = self.req("GET", "/film.mp4", {"Range": rng})
            self.assertEqual(r.status, 416, rng); self.assertEqual(r.getheader("Content-Range"), "bytes */1024", rng)

    def test_head(self):
        r, b = self.req("HEAD", "/film.mp4")
        self.assertEqual(r.status, 200); self.assertEqual(b, b""); self.assertEqual(r.getheader("Content-Length"), "1024")
        self.assertEqual(r.getheader("Accept-Ranges"), "bytes")
        r, b = self.req("HEAD", "/film.mp4", {"Range": "bytes=0-9"})
        self.assertEqual(r.status, 206); self.assertEqual(b, b""); self.assertEqual(r.getheader("Content-Length"), "10")

    def test_content_types(self):
        want = {"film.mp4": "video/mp4", "a.mp3": "audio/mpeg", "i.webp": "image/webp", "p.html": "text/html", "s.js": "text/javascript", "c.css": "text/css", "d.json": "application/json"}
        for name, ct in want.items():
            r, _ = self.req("GET", "/" + name)
            self.assertEqual(r.getheader("Content-Type").split(";")[0], ct, name)

    def test_javascript_type_accepts_either_modern_value(self):
        r, _ = self.req("GET", "/s.js"); self.assertIn(r.getheader("Content-Type").split(";")[0], ("text/javascript", "application/javascript"))

    def test_directory_serves_index(self):
        r, b = self.req("GET", "/sub/"); self.assertEqual(r.status, 200); self.assertEqual(b, b"sub")

    def test_missing_404(self):
        r, _ = self.req("GET", "/nope.mp4"); self.assertEqual(r.status, 404)

    def test_path_traversal_refused(self):
        for p in ("/../secret.txt", "/%2e%2e/secret.txt", "/..%2fsecret.txt", "/sub/../../secret.txt", "/%2e%2e%2fsecret.txt"):
            r, b = self.req("GET", p)
            self.assertIn(r.status, (400, 403, 404), p); self.assertNotIn(b"secret", b, p)


if __name__ == "__main__":
    unittest.main()
