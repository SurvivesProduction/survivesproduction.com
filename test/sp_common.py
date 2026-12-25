"""Shared helpers for the sp-mobile checks (crew/sp-mobile-1225). Local only: serves the repo on a free port from
this process, blocks every non-local request, downloads nothing.
Run with: ~/work/orbit/test/.venv/bin/python test/t_sp_X.py --out DIR
Browser: Google Chrome (the app in /Applications) when present, because Playwright's bundled Chromium cannot decode
H.264 (the story film is H.264). Playwright WebKit is NOT installed, so nothing here is tested in WebKit."""
import functools, mimetypes, os, re, sys, threading
from http.server import ThreadingHTTPServer, SimpleHTTPRequestHandler

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CHROME_APP = "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"

# name, width, height, device scale factor.  ASSUMED bottom browser bar of 83 px at 402x874 (not measured on a device).
PROFILES = [("402x874", 402, 874, 3), ("390x844", 390, 844, 3), ("375x667", 375, 667, 2)]
BAR_ASSUMED = 83


class _H(SimpleHTTPRequestHandler):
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


def serve():
    srv = ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(_H, directory=ROOT))  # port 0 = the OS picks a free port
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv, "http://127.0.0.1:%d" % srv.server_address[1]


def launch(p):
    kw = {"args": ["--mute-audio"]}
    if os.path.exists(CHROME_APP): kw["executable_path"] = CHROME_APP
    return p.chromium.launch(**kw)


def context(browser, w, h, dpr, mobile=True, extra_init=None):
    ctx = browser.new_context(viewport={"width": w, "height": h}, device_scale_factor=dpr, is_mobile=mobile, has_touch=mobile,
                              user_agent="Mozilla/5.0 (iPhone; CPU iPhone OS 18_0 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/18.0 Mobile/15E148 Safari/604.1" if mobile else None)
    # Local only: anything that is not the local server is refused.
    ctx.route(re.compile(r"^(?!http://127\.0\.0\.1)(?!data:)(?!blob:)"), lambda r: r.abort())
    for s in extra_init or []: ctx.add_init_script(s)
    return ctx


def arg_out():
    a = sys.argv[1:]
    out = a[a.index("--out") + 1] if "--out" in a else os.path.join(ROOT, "test", "out")
    os.makedirs(out, exist_ok=True); return out


# Make the story deterministic without decoding video: the film clock is a settable number (window.__T), play/load/Audio are inert,
# so no error event ever drops the page into the calm version. Scenes are driven by story.js's own paint(t) and scene(t).
FAKE_FILM = """(()=>{
 window.__T=0;
 HTMLMediaElement.prototype.load=function(){};
 HTMLMediaElement.prototype.play=function(){return new Promise(()=>{})};
 HTMLMediaElement.prototype.pause=function(){};
 document.addEventListener('DOMContentLoaded',()=>{const v=document.querySelector('video');
  Object.defineProperty(v,'currentTime',{configurable:true,get:()=>window.__T,set(x){}});
  Object.defineProperty(v,'seeking',{configurable:true,get:()=>false});});
})()"""

SET_SCENE = """async t=>{
 window.__T=t;
 if(!document.body.classList.contains('motion'))throw new Error('page is not in the motion version');
 loaded=true; motion=true; auto=false;
 paint(t);
 await new Promise(r=>setTimeout(r,450));   // narrator.js reads the film clock every 100 ms; its text fades in over .4 s
 paint(t);
 await new Promise(r=>setTimeout(r,300));
 return scene(t)}"""
