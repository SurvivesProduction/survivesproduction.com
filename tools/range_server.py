#!/usr/bin/env python3
"""Small static file server with HTTP byte-range support (standard library only).
iPhone Safari will not play a film unless the server answers Range requests with 206, Content-Range and
Accept-Ranges: bytes. Usage: python3 tools/range_server.py [ROOT] [--port 8765]
ROOT defaults to the git checkout containing the current folder. Binds 0.0.0.0 (your Wi-Fi), so it is for YOUR OWN Wi-Fi
only. Stop with Ctrl-C. Never serves .git. Tests: tools/test_range_server.py (unrun when written)."""
import argparse, mimetypes, os, re, socket, subprocess, sys, urllib.parse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

TYPES = {".mp4": "video/mp4", ".mp3": "audio/mpeg", ".webp": "image/webp", ".html": "text/html; charset=utf-8",
         ".js": "text/javascript; charset=utf-8", ".css": "text/css; charset=utf-8", ".json": "application/json", ".svg": "image/svg+xml",
         ".png": "image/png", ".jpg": "image/jpeg", ".woff2": "font/woff2", ".txt": "text/plain; charset=utf-8", ".xml": "application/xml"}


def ctype(path):
    return TYPES.get(os.path.splitext(path)[1].lower()) or mimetypes.guess_type(path)[0] or "application/octet-stream"


def parse_range(header, size):
    """-> None (no/ignored header), (start, end) inclusive, or 'bad' (answer 416)."""
    if not header: return None
    m = re.fullmatch(r"\s*bytes\s*=\s*(\d*)\s*-\s*(\d*)\s*", header)
    if not m or (m.group(1) == "" and m.group(2) == ""): return "bad"
    a, b = m.group(1), m.group(2)
    if a == "":  # suffix: last N bytes
        n = int(b)
        if n == 0 or size == 0: return "bad"
        return (max(0, size - n), size - 1)
    s = int(a); e = int(b) if b else size - 1
    if s >= size or e < s: return "bad"
    return (s, min(e, size - 1))


class Handler(BaseHTTPRequestHandler):
    root = "."
    protocol_version = "HTTP/1.1"
    server_version = "rangeserver"

    def log_message(self, fmt, *a):
        sys.stderr.write("%s %s\n" % (self.address_string(), fmt % a))

    def resolve(self):
        p = urllib.parse.unquote(urllib.parse.urlsplit(self.path).path)
        if "\x00" in p: return None
        parts = [x for x in p.split("/") if x]
        if ".." in parts or ".git" in parts: return None
        full = os.path.realpath(os.path.join(self.root, *parts))
        root = os.path.realpath(self.root)
        if full != root and not full.startswith(root + os.sep): return None
        if os.path.isdir(full): full = os.path.join(full, "index.html")
        return full if os.path.isfile(full) else False

    def plain(self, code, msg, extra=None):
        body = msg.encode(); self.send_response(code)
        for k, v in (extra or {}).items(): self.send_header(k, v)
        self.send_header("Content-Type", "text/plain; charset=utf-8"); self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        if self.command != "HEAD": self.wfile.write(body)

    def serve(self, head):
        full = self.resolve()
        if full is None: return self.plain(403, "forbidden")
        if full is False: return self.plain(404, "not found")
        size = os.path.getsize(full)
        r = parse_range(self.headers.get("Range"), size)
        if r == "bad": return self.plain(416, "bad range", {"Content-Range": "bytes */%d" % size})
        s, e = r if r else (0, size - 1)
        code = 206 if r else 200
        self.send_response(code)
        self.send_header("Content-Type", ctype(full)); self.send_header("Accept-Ranges", "bytes")
        self.send_header("Content-Length", str(e - s + 1 if size else 0)); self.send_header("Cache-Control", "no-cache")
        if r: self.send_header("Content-Range", "bytes %d-%d/%d" % (s, e, size))
        self.end_headers()
        if head or not size: return
        try:
            with open(full, "rb") as f:
                f.seek(s); left = e - s + 1
                while left > 0:
                    d = f.read(min(65536, left))
                    if not d: break
                    self.wfile.write(d); left -= len(d)
        except (BrokenPipeError, ConnectionResetError):
            self.close_connection = True

    def do_GET(self): self.serve(False)
    def do_HEAD(self): self.serve(True)


def make_server(root, port=0, host="0.0.0.0"):
    h = type("H", (Handler,), {"root": os.path.abspath(root)})
    return ThreadingHTTPServer((host, port), h)


def free_port(start, host="0.0.0.0", tries=50):
    for p in range(start, start + tries):
        s = socket.socket()
        try:
            s.bind((host, p)); return p
        except OSError: pass
        finally: s.close()
    raise SystemExit("no free port from %d" % start)


def lan_ip():
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        s.connect(("10.255.255.255", 1)); return s.getsockname()[0]  # UDP connect sends nothing; it only picks the route
    except OSError: return "127.0.0.1"
    finally: s.close()


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("root", nargs="?"); ap.add_argument("--port", type=int, default=8765)
    a = ap.parse_args()
    root = a.root
    if not root:
        try: root = subprocess.check_output(["git", "rev-parse", "--show-toplevel"], text=True, stderr=subprocess.DEVNULL).strip()
        except Exception: root = os.getcwd()
    if not os.path.isdir(root): sys.exit("not a folder: " + root)
    port = free_port(a.port); srv = make_server(root, port)
    print("Serving %s" % os.path.abspath(root)); print("Open on your phone (same Wi-Fi):  http://%s:%d/" % (lan_ip(), port))
    print("WARNING: this listens on every network interface. Use only on your own Wi-Fi, never on a public or shared network.")
    print("Byte ranges are answered (206). Stop with Ctrl-C.")
    try: srv.serve_forever()
    except KeyboardInterrupt: print("\nstopped")
    finally: srv.server_close()


if __name__ == "__main__":
    main()
