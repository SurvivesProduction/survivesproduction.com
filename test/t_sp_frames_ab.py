"""A/B frame-time variants for the home story (no site change: every toggle is injected by this script).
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
V["film-hidden+canvases-off"] = V["film-hidden"] + V["canvases-off"]

def main():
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
