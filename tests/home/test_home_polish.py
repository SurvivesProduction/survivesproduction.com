#!/usr/bin/env python3
"""Regression tests for the home-page polish: scene pacing cap, finale layout (no overlap), theme-aware logo mark.
Browser tests need Playwright + Chromium (set PW_CHROME to the chrome binary if Playwright's own is not installed).
They serve the repo from a local Range-capable server, fake nothing remote, never touch the network and use no long timers.
Usage: python3 -m unittest tests/home/test_home_polish.py"""
import io, os, re, sys, threading, unittest, mimetypes
from http.server import ThreadingHTTPServer, SimpleHTTPRequestHandler
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent

class H(SimpleHTTPRequestHandler):
    def __init__(self, *a, **k): super().__init__(*a, directory=str(ROOT), **k)
    def log_message(self, *a): pass
    def send_head(self):  # Range support: the film must be seekable
        path = self.translate_path(self.path)
        if os.path.isdir(path): path = os.path.join(path, "index.html")
        if not os.path.isfile(path): self.send_error(404); return None
        size = os.path.getsize(path); s, e, code = 0, size - 1, 200
        m = re.match(r"bytes=(\d*)-(\d*)", self.headers.get("Range") or "")
        if m:
            code = 206
            if m.group(1): s = int(m.group(1))
            if m.group(2): e = min(int(m.group(2)), size - 1)
            if not m.group(1) and m.group(2): s, e = size - int(m.group(2)), size - 1
        self.send_response(code); self.send_header("Content-Type", mimetypes.guess_type(path)[0] or "application/octet-stream")
        self.send_header("Accept-Ranges", "bytes"); self.send_header("Content-Length", str(e - s + 1))
        if code == 206: self.send_header("Content-Range", "bytes %d-%d/%d" % (s, e, size))
        self.end_headers(); f = open(path, "rb"); f.seek(s); self.left = e - s + 1; return f
    def copyfile(self, src, dst):
        try:
            while self.left > 0:
                d = src.read(min(65536, self.left))
                if not d: break
                dst.write(d); self.left -= len(d)
        except (BrokenPipeError, ConnectionResetError): pass

def lum(rgb):
    f = lambda c: (c / 255) / 12.92 if c / 255 <= .03928 else (((c / 255) + .055) / 1.055) ** 2.4
    r, g, b = rgb; return .2126 * f(r) + .7152 * f(g) + .0722 * f(b)
def ratio(a, b):
    la, lb = sorted((lum(a), lum(b)), reverse=True); return (la + .05) / (lb + .05)

class Base(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.srv = ThreadingHTTPServer(("127.0.0.1", 0), H); cls.base = "http://127.0.0.1:%d" % cls.srv.server_address[1]
        threading.Thread(target=cls.srv.serve_forever, daemon=True).start()
        try:
            from playwright.sync_api import sync_playwright
        except ImportError:
            raise unittest.SkipTest("playwright not installed (unverified: browser tests not run)")
        cls.pw = sync_playwright().start()
        exe = os.environ.get("PW_CHROME")
        if not exe:
            for c in sorted(Path("/opt/pw-browsers").glob("chromium-*/chrome-linux64/chrome")): exe = str(c)
        cls.browser = cls.pw.chromium.launch(executable_path=exe, args=["--no-sandbox"]) if exe else cls.pw.chromium.launch()
    @classmethod
    def tearDownClass(cls):
        cls.browser.close(); cls.pw.stop(); cls.srv.shutdown()
    def page(self, w, h, theme, path="/index.html", dpr=1):
        ctx = self.browser.new_context(viewport={"width": w, "height": h}, device_scale_factor=dpr)
        ctx.add_init_script("try{localStorage.setItem('sp-theme','%s')}catch(e){}" % theme)
        ctx.route("**/static.cloudflareinsights.com/**", lambda r: r.abort())  # no network
        pg = ctx.new_page(); pg.goto(self.base + path); self.addCleanup(ctx.close); return pg
    def story_at_end(self, pg):
        pg.wait_for_function("()=>document.body.classList.contains('motion')")
        pg.evaluate("document.querySelector('#play').click();document.querySelector('#play').click()")
        pg.wait_for_function("()=>loaded===true", timeout=20000)
        pg.evaluate("()=>{pause();scrollTo(0,len()-2)}")
        pg.wait_for_function("()=>vid.currentTime>40&&!vid.seeking", timeout=20000); pg.wait_for_timeout(900)

class StaticMarkup(unittest.TestCase):
    def test_logo_pair_everywhere(self):
        for p in ["index.html", "calm.html", "leads.html", "jobs/index.html", "offer/index.html", "privacy/index.html", "towns/index.html"]:
            t = (ROOT / p).read_text()
            self.assertIn('class="mk-dark" src="/assets/logo.svg"', t.replace('class="logo mk-dark"', 'class="mk-dark"'), p)
            self.assertIn("/assets/logo-light.svg", t, p)
            self.assertNotIn("style=", re.search(r"<header.*?</header>", t, re.S).group(0), p)
    def test_light_mark_is_navy_not_white(self):
        s = (ROOT / "assets/logo-light.svg").read_text()
        self.assertNotIn('fill="#fff"', s); self.assertIn('fill="#0d1b2e"', s)
        self.assertIn("img.mk-light{display:none!important}", (ROOT / "assets/nav.css").read_text())

class Pacing(Base):
    def test_every_scene_capped(self):
        pg = self.page(1280, 800, "dark"); pg.wait_for_function("()=>window.spSceneRate")
        d = pg.evaluate("()=>cuts.slice(0,10).map((c,i)=>[(cuts[i+1]-c),window.spSceneRate(i)])")
        for i, (film, rate) in enumerate(d):
            self.assertLessEqual(film / rate, 6.01, "scene %d autoplay %.2fs" % (i, film / rate))
            self.assertGreaterEqual(rate, .72 - 1e-9)
        self.assertLessEqual(d[4][0] / d[4][1], 5.01, "scene 4 must match its neighbours")

class Finale(Base):
    JS = """()=>{const R=e=>e.getBoundingClientRect(),vis=e=>{const c=getComputedStyle(e),r=R(e);return c.display!=='none'&&r.width>1&&r.height>1&&!e.hidden};
      const it=[['card',document.querySelector('#scene9 h2')],['text',document.querySelector('#narr')]];
      document.querySelectorAll('.controls > *').forEach(e=>{if(vis(e))it.push(['ctl:'+(e.id||e.textContent.trim().slice(0,10)),e])});
      const hit=(a,b)=>a.left<b.right&&b.left<a.right&&a.top<b.bottom&&b.top<a.bottom,bad=[];
      for(let i=0;i<it.length;i++)for(let j=i+1;j<it.length;j++)if(hit(R(it[i][1]),R(it[j][1])))bad.push(it[i][0]+' x '+it[j][0]);
      const st=document.querySelector('.stage').getBoundingClientRect(),inside=it.every(([n,e])=>{const r=R(e);return r.top>=st.top-1&&r.bottom<=st.bottom+1&&r.left>=-1&&r.right<=innerWidth+1});
      return {bad,n:it.length,inside,card:document.querySelector('#scene9').classList.contains('on')}}"""
    def test_no_intersection(self):
        for theme in ("dark", "light"):
            for w, h in [(390, 844), (1280, 800), (1440, 900), (1920, 1080), (2560, 1440)]:
                pg = self.page(w, h, theme); self.story_at_end(pg); r = pg.evaluate(self.JS)
                self.assertTrue(r["card"] and r["n"] >= 7, (theme, w, r))
                self.assertEqual(r["bad"], [], (theme, w, h))
                self.assertTrue(r["inside"], (theme, w, h, "an element leaves the stage"))

class Logo(Base):
    def mark_contrast(self, pg, sel):
        pg.evaluate("s=>[...document.querySelectorAll(s)].find(x=>getComputedStyle(x).display!=='none').scrollIntoView({block:'center'})", sel); pg.wait_for_timeout(300)
        r = pg.evaluate("s=>{const e=[...document.querySelectorAll(s)].find(x=>getComputedStyle(x).display!=='none'),b=e.getBoundingClientRect();return [b.x+scrollX,b.y+scrollY,b.width,b.height]}", sel)
        from PIL import Image; import numpy as np
        pad = 6; x, y, w, h = r
        im = Image.open(io.BytesIO(pg.screenshot(full_page=True, clip={"x": x - pad, "y": y - pad, "width": w + 2 * pad, "height": h + 2 * pad}))).convert("RGB")
        a = np.asarray(im, float); H_, W_ = a.shape[:2]; k = W_ / (w + 2 * pad)
        bg = np.median(np.concatenate([a[:2].reshape(-1, 3), a[-2:].reshape(-1, 3)]), axis=0)
        at = lambda u, v: np.median(a[int((pad + v / 64 * h) * k) - 1:int((pad + v / 64 * h) * k) + 2, int((pad + u / 64 * w) * k) - 1:int((pad + u / 64 * w) * k) + 2].reshape(-1, 3), axis=0)
        disc = at(32, 50)
        box = a[int((pad + 28 / 64 * h) * k):int((pad + 41 / 64 * h) * k), int((pad + 20 / 64 * w) * k):int((pad + 44 / 64 * w) * k)].reshape(-1, 3)
        d = np.abs(box - disc).sum(axis=1); letters = np.median(box[d >= np.percentile(d, 85)], axis=0)
        ring = at(32, 7)  # top of the ring is at (32,7)
        return {"letters/disc": ratio(letters, disc), "ring/disc": ratio(ring, disc), "ring/bg": ratio(ring, bg), "disc/bg": ratio(disc, bg), "bg": tuple(int(v) for v in bg)}
    def test_contrast_both_themes(self):
        try: import PIL, numpy  # noqa
        except ImportError: self.skipTest("PIL/numpy missing")
        for theme in ("dark", "light"):
            for path, sel in (("/calm.html", ".sp-header .brand img"), ("/calm.html", "footer .brand img"), ("/offer/", ".sp-footer .brand img")):
                pg = self.page(1280, 800, theme, path, dpr=2); m = self.mark_contrast(pg, sel)
                print("  mark", theme, path, sel, {k: (round(float(v), 2) if not isinstance(v, tuple) else v) for k, v in m.items()})
                self.assertGreaterEqual(m["letters/disc"], 3, (theme, path, sel, m)); self.assertGreaterEqual(m["ring/disc"], 3, (theme, path, sel, m))
                self.assertGreaterEqual(m["ring/bg"], 3, (theme, path, sel, m))

if __name__ == "__main__": unittest.main(verbosity=2)
