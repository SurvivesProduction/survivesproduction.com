"""Seek benchmark: time from setting currentTime to the 'seeked' event, per film file. Unrun.
Run with: ~/work/orbit/test/.venv/bin/python tools/seek_bench.py --out OUT.json [--repeats 7] [--films DIR]
Browser: Google Chrome from /Applications (as test/sp_common.py), headless, local range-capable server on 127.0.0.1, all
other requests blocked. Each file is loaded alone in its own page. Per repeat: seek to 0 first, then to the target; the
median of the repeats is reported. Files: the two originals in media/ and the four re-encodes in --films
(default ~/work/_private/night-1224/sp-films). Limit: Chrome on a Mac, not iPhone Safari."""
import json, os, re, statistics, sys, threading, functools
from http.server import ThreadingHTTPServer
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "test"))
import sp_common as C

TIMES = [10.2, 22.3, 25.9]
PAGE = b"<!doctype html><meta charset=utf-8><title>bench</title><video id=v muted playsinline preload=auto></video>"


def arg(name, default):
    a = sys.argv[1:]
    return a[a.index(name) + 1] if name in a else default


class H(C._H):
    files = {}  # url name -> absolute path
    def translate_path(self, p):
        name = p.split("?")[0].lstrip("/")
        return self.files.get(name, "/nonexistent")
    def send_head(self):
        if self.path.split("?")[0] == "/":
            self.send_response(200); self.send_header("Content-Type", "text/html"); self.send_header("Content-Length", str(len(PAGE)))
            self.end_headers(); self.wfile.write(PAGE); return None
        return super().send_head()


JS = """async ([src, times, reps]) => {
 const v = document.getElementById('v');
 await new Promise((res, rej) => { v.addEventListener('loadeddata', res, {once:true}); v.addEventListener('error', () => rej(new Error('video error')), {once:true}); v.src = src; v.load(); });
 const seekTo = t => new Promise(res => { const h = () => { v.removeEventListener('seeked', h); res(); }; v.addEventListener('seeked', h); v.currentTime = t; });
 const out = {};
 for (const t of times) {
   const ms = [];
   for (let i = 0; i < reps; i++) { await seekTo(0); await new Promise(r => setTimeout(r, 50)); const a = performance.now(); await seekTo(t); ms.push(performance.now() - a); }
   out[t] = ms;
 }
 return out; }"""


def main():
    out = arg("--out", None)
    if not out: sys.exit("need --out FILE.json")
    reps = int(arg("--repeats", "7"))
    films = os.path.expanduser(arg("--films", "~/work/_private/night-1224/sp-films"))
    cand = [("phone.mp4", os.path.join(C.ROOT, "media", "phone.mp4")), ("wide.mp4", os.path.join(C.ROOT, "media", "wide.mp4"))]
    for n in ("phone-k12", "phone-k24", "wide-k12", "wide-k24"): cand.append((n + ".mp4", os.path.join(films, n + ".mp4")))
    for n, p in cand:
        if not os.path.isfile(p): print("missing, skipped:", p, file=sys.stderr)
    H.files = {n: p for n, p in cand if os.path.isfile(p)}
    srv = ThreadingHTTPServer(("127.0.0.1", 0), H); threading.Thread(target=srv.serve_forever, daemon=True).start()
    base = "http://127.0.0.1:%d" % srv.server_address[1]
    from playwright.sync_api import sync_playwright
    res = []
    with sync_playwright() as p:
        b = C.launch(p)
        for n in H.files:
            ctx = b.new_context(viewport={"width": 400, "height": 300}); ctx.route(re.compile(r"^(?!http://127\.0\.0\.1)(?!data:)(?!blob:)"), lambda r: r.abort())
            pg = ctx.new_page(); pg.goto(base + "/")
            raw = pg.evaluate(JS, ["/" + n, TIMES, reps])
            res.append({"file": n, "size_mb": round(os.path.getsize(H.files[n]) / 1e6, 2),
                        "median_ms": {str(t): round(statistics.median(raw[str(t)] if str(t) in raw else raw[t]), 1) for t in TIMES}, "raw_ms": raw})
            ctx.close()
        b.close()
    os.makedirs(os.path.dirname(os.path.abspath(out)), exist_ok=True)
    json.dump({"repeats": reps, "times_s": TIMES, "results": res}, open(out, "w"), indent=1)
    print("%-14s %8s %12s %8s %8s" % ("file", "size MB", "seek@10.2", "22.3", "25.9"))
    for r in res:
        m = r["median_ms"]; print("%-14s %8.2f %9.0f ms %5.0f ms %5.0f ms" % (r["file"], r["size_mb"], m["10.2"], m["22.3"], m["25.9"]))


if __name__ == "__main__":
    main()
