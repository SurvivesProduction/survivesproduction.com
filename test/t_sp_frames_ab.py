"""A/B frame-time variants for the home story (no site change: every toggle is injected by this script).
SHORT MODE (fits under ~15 min): add --short. Runs only scenes 1 (rain), 3 ("Call the crew" zoom) and 6 (a control scene) at ONE rate (--rate, default 4),
for each variant in --variants (default: blank,base,dsf1,dsf2,video-removed,film-hidden,canvases-off), in autoplay and scrub (--modes), and prints ONE line per
variant and mode, e.g.  VARIANT | dsf1 | autoplay | s1 med .. p95 .. >33ms n/N seek med .. | s3 ... | s6 ...
  blank        no site at all: a page with only a rAF loop at 402x874 (dsf 3 and dsf 1) = the environment's own frame floor
  dsf1 / dsf2  same 402x874 css size at deviceScaleFactor 1 / 2 (the base run is dsf 3 = 1206x2622 raster pixels)
  video-removed  the <video> elements removed from the DOM at DOMContentLoaded (not display:none). Caveat: story.js keeps its reference, so the detached
               element may still decode; what goes away is painting/compositing of the film.
Usage: ~/work/orbit/test/.venv/bin/python test/t_sp_frames_ab.py --out DIR [--rates 1,2,4] [--modes autoplay,scrub] [--variants base,film-hidden,...]
Each (variant, mode, rate) prints the same per-scene table as t_sp_frames.py and is stored in DIR/frames_ab.json. Name a cause BY DIFFERENCE:
a toggle that moves the median / >33ms counts of the scenes that were slow is implicated; one that changes nothing is cleared.
Defaults: all variants, modes autoplay and scrub, rates 4 only (the 1x and 2x runs show whether the slowness is CPU-bound at all).
Variants (what is injected):
  base            nothing
  film-hidden     video{display:none} (the film is still loaded and seeked/played; only its painting and compositing goes away)
  canvases-off    every <canvas>{display:none} (orbit.js skips views whose canvas is not displayed, so the Orbit draw loop idles)
  orbit-dpr1      window.devicePixelRatio forced to 1 for page scripts (Orbit canvases are 1x instead of up to 3x; the film and CSS are unaffected)
  shadow-off      CanvasRenderingContext2D shadowBlur setter ignored (no glow blur in any Orbit canvas)
  backdrop-none   *{backdrop-filter:none} (tracker and pop cards)
  will-change     will-change:transform on video, #story, #pops, #tracker, .stage canvases (the site has none today)
  twinkle-off     the no-op twinkle rAF loop in story.js replaced by an empty function after load
  no-transitions  *{transition:none;animation:none} (pop cards, CTA pulse, tap ripple)
  film-hidden+canvases-off   the two largest toggles together
Chromium on a throttled desktop CPU is a model, not an iPhone: compare variants on the same machine only."""
import sys, os, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from playwright.sync_api import sync_playwright
import sp_common as C
import t_sp_frames as F

def css(txt): return "document.addEventListener('DOMContentLoaded',()=>{const s=document.createElement('style');s.textContent=%s;document.head.appendChild(s)})" % json.dumps(txt)
V = {
 "base": [],
 "film-hidden": [css("video{display:none!important}")],
 "canvases-off": [css("canvas{display:none!important}")],
 "orbit-dpr1": ["Object.defineProperty(window,'devicePixelRatio',{get:()=>1})"],
 "shadow-off": ["Object.defineProperty(CanvasRenderingContext2D.prototype,'shadowBlur',{set(v){},get(){return 0}})"],
 "backdrop-none": [css("*{backdrop-filter:none!important;-webkit-backdrop-filter:none!important}")],
 "will-change": [css("video,#story,#pops,#tracker,.stage canvas{will-change:transform}")],
 "twinkle-off": ["addEventListener('load',()=>{window.twinkle=function(){}})"],
 "no-transitions": [css("*,*:before,*:after{transition:none!important;animation:none!important}")],
}
V["video-removed"] = ["document.addEventListener('DOMContentLoaded',()=>{document.querySelectorAll('video').forEach(v=>v.remove())})"]
V["dsf1"] = []; V["dsf2"] = []   # same 402x874 css size; only deviceScaleFactor changes (see DPR)
DPR = {"dsf1": 1, "dsf2": 2}
V["film-hidden+canvases-off"] = V["film-hidden"] + V["canvases-off"]

SCOPED = [1, 3, 6]   # scene 1 = rain, scene 3 = "Call the crew" zoom, scene 6 = one other scene
WINDOW_JS = """async ([s,mode])=>{
 pause();const F=window.__fr;
 const t0=cuts[s]+.05; scrollTo(0,posFor(t0)/7*len());
 await new Promise(r=>{const k=Date.now();(function w(){if(loaded&&!vid.seeking&&Math.abs(vid.currentTime-t0)<.3||Date.now()-k>15000)r();else setTimeout(w,100)})()});
 await new Promise(r=>setTimeout(r,500)); F.f.length=0; F.seek.length=0;
 const a=window.__q();
 if(mode==='autoplay'){ document.querySelector('#play').click();
   await new Promise(r=>{const k=Date.now();(function w(){if(scene(vid.currentTime)!==s||Date.now()-k>16000)r();else setTimeout(w,100)})()}); pause(); }
 else { const y0=posFor(cuts[s])/7*len(), y1=posFor(cuts[s+1])/7*len(), ms=Math.max(2500,(cuts[s+1]-cuts[s])*1000);
   await new Promise(res=>{const t=performance.now();(function f(n){const k=Math.min(1,(n-t)/ms);scrollTo(0,y0+(y1-y0)*k);if(k<1)requestAnimationFrame(f);else res()})(t)}); }
 const b=window.__q();
 return {f:F.f.filter(r=>r[0]===s),seek:F.seek.filter(r=>r[0]===s),drop:[b[0]-a[0],b[1]-a[1]]}}"""

def run_scoped(br, base, rate, mode):
    ctx, pg, cdp = F.session(br, base, rate)
    pg.wait_for_function("()=>document.body.classList.contains('motion')")
    pg.evaluate("scrollTo(0,10)")
    if pg.evaluate("()=>!!document.querySelector('video')") and not pg.evaluate("()=>!!document.createElement('video').canPlayType('video/mp4; codecs=\"avc1.42E01E\"')"): ctx.close(); return None
    out = {}
    for sc in SCOPED:
        try:
            r = pg.evaluate(WINDOW_JS, [sc, mode]); out[sc] = F.summarize(r["f"], r["seek"]).get(sc, {"frames": 0, "median_ms": None, "p95_ms": None, "over33": 0, "over50": 0, "seeks": 0, "seek_median_ms": None, "seek_max_ms": None}); out[sc]["film_dropped_total"] = r["drop"]
        except Exception as e: out[sc] = {"error": str(e)[:120]}
    ctx.close(); return out

def run_blank(br, base, rate):
    """Environment frame floor: a page with nothing but a rAF loop, same viewport, dsf 3 (and also the dsf of each variant is not applied here: see blank-dsf1/2)."""
    res = {}
    for name, dpr in (("blank-dsf3", 3), ("blank-dsf1", 1)):
        ctx = orig_context(br, 402, 874, dpr, True, []); pg = ctx.new_page(); cdp = ctx.new_cdp_session(pg); cdp.send("Emulation.setCPUThrottlingRate", {"rate": rate})
        pg.goto("about:blank"); pg.set_content("<!doctype html><meta name=viewport content='width=device-width'><body style='margin:0;background:#071120'>blank")
        d = pg.evaluate("()=>new Promise(r=>{const a=[];let l=0;const t0=performance.now();(function f(n){if(l)a.push(n-l);l=n;if(n-t0<6000)requestAnimationFrame(f);else r(a)})(t0)})")
        res[name] = F.summarize([[0, x] for x in d], [])[0]; ctx.close()
    return res

def line(name, mode, r):
    cells = []
    for sc in SCOPED:
        v = (r or {}).get(sc, {})
        cells.append("s%d med %s p95 %s >33ms %s/%s seek med %s" % (sc, v.get("median_ms"), v.get("p95_ms"), v.get("over33"), v.get("frames"), v.get("seek_median_ms")) if "error" not in v else "s%d ERROR %s" % (sc, v["error"]))
    print("VARIANT | %s | %s | %s" % (name, mode, " | ".join(cells)), flush=True)

orig_context = C.context

def main_short():
    out = C.arg_out(); a = sys.argv
    get = lambda k, d: a[a.index(k) + 1] if k in a else d
    rate = int(get("--rate", "4")); modes = get("--modes", "autoplay,scrub").split(",")
    names = get("--variants", "blank,base,dsf1,dsf2,video-removed,film-hidden,canvases-off").split(","); results = {}
    cur = {"x": [], "dpr": None}
    C.context = lambda br, w, h, dpr, mobile=True, extra_init=None: orig_context(br, w, h, cur["dpr"] or dpr, mobile, (extra_init or []) + cur["x"])
    srv, base = C.serve()
    with sync_playwright() as p:
        br = C.launch(p)
        for n in names:
            if n == "blank":
                r = run_blank(br, base, rate); results["blank"] = r
                for k, v in r.items(): print("VARIANT | %s | rAF only | median %s p95 %s >33ms %s/%s" % (k, v["median_ms"], v["p95_ms"], v["over33"], v["frames"]), flush=True)
                continue
            cur["x"] = V[n]; cur["dpr"] = DPR.get(n)
            for m in modes:
                r = run_scoped(br, base, rate, m)
                if r is None: print("FAIL | frames_ab | browser cannot decode H.264"); sys.exit(2)
                results["%s | %s" % (n, m)] = r; line(n, m, r)
        br.close()
    srv.shutdown(); json.dump(results, open(os.path.join(out, "frames_ab_short.json"), "w"), indent=1, default=str)
    print("JSON | " + os.path.join(out, "frames_ab_short.json"))

def main():
    if "--short" in sys.argv: return main_short()
    out = C.arg_out(); a = sys.argv
    get = lambda k, d: a[a.index(k) + 1] if k in a else d
    rates = [int(x) for x in get("--rates", "4").split(",")]; modes = get("--modes", "autoplay,scrub").split(",")
    names = get("--variants", ",".join(V)).split(","); results = {}
    orig = C.context; cur = {"x": []}
    C.context = lambda br, w, h, dpr, mobile=True, extra_init=None: orig(br, w, h, dpr, mobile, (extra_init or []) + cur["x"])
    srv, base = C.serve()
    with sync_playwright() as p:
        br = C.launch(p)
        for n in names:
            cur["x"] = V[n]
            for m in modes:
                for r in rates:
                    res = F.run_story(br, base, r, m)
                    if res is None: print("FAIL | frames_ab | browser cannot decode H.264"); sys.exit(2)
                    key = "%s | %s | %dx" % (n, m, r); results[key] = res; F.table(key, res)
        br.close()
    srv.shutdown(); json.dump(results, open(os.path.join(out, "frames_ab.json"), "w"), indent=1, default=str)
    print("\nJSON | " + os.path.join(out, "frames_ab.json"))
    print("\nSUMMARY (median ms per scene) | variant | mode | rate | scenes 0-9")
    for k, res in results.items():
        print("%s | %s" % (k, " ".join(str(res[s]["median_ms"]) if s in res else "-" for s in range(10))))

if __name__ == "__main__": main()
