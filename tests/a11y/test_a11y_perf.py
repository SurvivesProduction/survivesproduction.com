"""a11y/perf regression checks (Dec 23). Run: ~/work/orbit/test/.venv/bin/python tests/a11y/test_a11y_perf.py
Local static server, headless Chromium, phone viewport. Fails on: footer/header links under 44px,
missing lang/h1/main, images without alt, orbit hero without dimensions, footer logo not lazy,
no prefers-reduced-motion rule in nav.css."""
import functools, http.server, os, socketserver, sys, threading
from playwright.sync_api import sync_playwright
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
H = functools.partial(http.server.SimpleHTTPRequestHandler, directory=ROOT)
H.log_message = lambda *a: None
class Q(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a): pass
srv = socketserver.TCPServer(("127.0.0.1", 0), functools.partial(Q, directory=ROOT))
threading.Thread(target=srv.serve_forever, daemon=True).start()
PAGES = ["/", "/offer/", "/towns/", "/jobs/", "/privacy/", "/404.html", "/leads.html"]
bad = []
with sync_playwright() as p:
    b = p.chromium.launch()
    for pg in PAGES:
        page = b.new_page(viewport={"width": 390, "height": 844})
        page.route(lambda u: not u.startswith("http://127.0.0.1"), lambda r: r.abort())
        page.goto("http://127.0.0.1:%d%s" % (srv.server_address[1], pg), wait_until="load")
        r = page.evaluate("""()=>{const o=[];
          if(!document.documentElement.lang)o.push('no lang');
          if(document.querySelectorAll('h1').length!==1)o.push('h1 count '+document.querySelectorAll('h1').length);
          if(!document.querySelector('main'))o.push('no main');
          document.querySelectorAll('img').forEach(i=>{if(!i.hasAttribute('alt'))o.push('img no alt '+i.getAttribute('src'))});
          document.querySelectorAll('footer a, #sp-header .talk, .sp-header .theme-toggle').forEach(a=>{const r=a.getBoundingClientRect();if(r.width&&r.height&&r.height<44)o.push('target '+Math.round(r.height)+'px '+a.textContent.trim().slice(0,20))});
          document.querySelectorAll('footer img').forEach(i=>{if(i.loading!=='lazy')o.push('footer img not lazy')});
          const orbit=document.querySelector('img[src$="orbit.webp"]');if(orbit&&!(orbit.getAttribute('width')&&orbit.getAttribute('height')))o.push('orbit img no dims');
          return o}""")
        bad += [pg + ": " + x for x in r]
        page.close()
    b.close()
css = open(os.path.join(ROOT, "assets/nav.css")).read()
if "prefers-reduced-motion" not in css: bad.append("nav.css: no reduced-motion rule")
print("\n".join(bad) or "a11y/perf: OK (%d pages)" % len(PAGES))
sys.exit(1 if bad else 0)
