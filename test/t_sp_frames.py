"""Frame-time measurement for the home story at 402x874 mobile emulation, CPU throttled 4x (CDP Emulation.setCPUThrottlingRate).
Usage: ~/work/orbit/test/.venv/bin/python test/t_sp_frames.py --out DIR [--rate 4] [--mode autoplay|scrub|both]
Needs a browser that decodes H.264 (Google Chrome app; Playwright's bundled Chromium cannot): otherwise prints FAIL and stops.
It MEASURES; it does not name a cause. Per scene it records requestAnimationFrame deltas (median, p95, count over 33 ms, over 50 ms),
the film's dropped/total frames (getVideoPlaybackQuality), seek latency (seeking -> seeked) and CDP Performance metrics deltas
(ScriptDuration, LayoutDuration, RecalcStyleDuration, TaskDuration). Runs: story autoplay (Play story), story scrubbed by scroll
(what a phone visitor does), and the calm version scrolled top to bottom once. Output: a table on stdout and frames.json in DIR.
Throttling is a model, not a phone: compare before/after on the SAME machine only."""
import sys, os, json, statistics, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from playwright.sync_api import sync_playwright
import sp_common as C

INJECT = """(()=>{
 const F=window.__fr={f:[],seek:[],last:0,cur:-1};
 const tick=ts=>{ if(F.last)F.f.push([window.__sceneNow?window.__sceneNow():-1,ts-F.last]); F.last=ts; requestAnimationFrame(tick)};
 document.addEventListener('DOMContentLoaded',()=>{
  const v=document.querySelector('video');let t0=0;
  v.addEventListener('seeking',()=>{t0=performance.now()});
  v.addEventListener('seeked',()=>{if(t0)F.seek.push([window.__sceneNow?window.__sceneNow():-1,performance.now()-t0]);t0=0});
  window.__sceneNow=()=>{try{return document.body.classList.contains('playingStory')?scene(v.currentTime):-1}catch(e){return -1}};
  window.__q=()=>{const q=v.getVideoPlaybackQuality?v.getVideoPlaybackQuality():{};return [q.droppedVideoFrames||0,q.totalVideoFrames||0]};
  requestAnimationFrame(tick);});
})()"""

def pct(a, p): 
    a = sorted(a); return a[min(len(a) - 1, int(len(a) * p))] if a else 0

def summarize(rows, seeks):
    out = {}
    for s in sorted({r[0] for r in rows}):
        d = [r[1] for r in rows if r[0] == s]; sk = [x[1] for x in seeks if x[0] == s]
        out[s] = dict(frames=len(d), median_ms=round(statistics.median(d), 1), p95_ms=round(pct(d, .95), 1), over33=sum(x > 33.4 for x in d), over50=sum(x > 50 for x in d),
                      seeks=len(sk), seek_median_ms=round(statistics.median(sk), 1) if sk else None, seek_max_ms=round(max(sk), 1) if sk else None)
    return out

def metrics(cdp):
    m = {x["name"]: x["value"] for x in cdp.send("Performance.getMetrics")["metrics"]}
    return {k: m.get(k, 0) for k in ("ScriptDuration", "LayoutDuration", "RecalcStyleDuration", "TaskDuration", "LayoutCount", "RecalcStyleCount")}

def session(br, base, rate, calm=False):
    ctx = C.context(br, 402, 874, 3, True, [INJECT] + (["try{localStorage.setItem('survives-motion','calm')}catch(e){}"] if calm else []))
    pg = ctx.new_page(); cdp = ctx.new_cdp_session(pg)
    cdp.send("Performance.enable"); cdp.send("Emulation.setCPUThrottlingRate", {"rate": rate})
    pg.goto(base + "/index.html"); return ctx, pg, cdp

def run_story(br, base, rate, mode):
    ctx, pg, cdp = session(br, base, rate)
    pg.wait_for_function("()=>document.body.classList.contains('motion')")
    if not pg.evaluate("()=>!!document.createElement('video').canPlayType('video/mp4; codecs=\"avc1.42E01E\"')"): ctx.close(); return None
    pg.evaluate("scrollTo(0,10)")  # stop the page's own 2.6 s autoplay: this run starts the story itself
    per, last, base_m = {}, None, metrics(cdp)
    def snap():
        nonlocal last, base_m
        s = pg.evaluate("()=>window.__sceneNow()")
        if s != last:
            m = metrics(cdp); 
            if last is not None: per.setdefault(last, {k: 0 for k in m}); [per[last].__setitem__(k, per[last][k] + m[k] - base_m[k]) for k in m]
            base_m, last = m, s
    if mode == "autoplay":
        pg.evaluate("scrollTo(0,0)"); pg.click("#play")
        t0 = time.time()
        while time.time() - t0 < 240:
            snap(); time.sleep(.1)
            if pg.evaluate("()=>vid.ended||(!auto&&scrollY>=len()-3)") and time.time() - t0 > 8: break
    else:  # scrub: scroll through the whole story at a steady touch-like speed, per animation frame
        pg.evaluate("""()=>new Promise(res=>{const L=len(),secs=45,t0=performance.now();
          (function s(n){const k=Math.min(1,(n-t0)/(secs*1000));scrollTo(0,k*L);if(k<1)requestAnimationFrame(s);else res()})(t0)})""")
        for _ in range(5): snap(); time.sleep(.2)
    snap()
    fr = pg.evaluate("()=>window.__fr"); q = pg.evaluate("()=>window.__q()")
    res = summarize([r for r in fr["f"]], fr["seek"])
    for s, m in per.items():
        if s in res: res[s].update({k: round(v * 1000) if "Duration" in k else int(v) for k, v in m.items()})
    res["_film_dropped_total"] = q; ctx.close(); return res

def run_calm(br, base, rate):
    ctx, pg, cdp = session(br, base, rate, calm=True)
    pg.wait_for_function("()=>!document.body.classList.contains('motion')")
    pg.evaluate("""()=>new Promise(res=>{const L=document.documentElement.scrollHeight-innerHeight,secs=20,t0=performance.now();
      (function s(n){const k=Math.min(1,(n-t0)/(secs*1000));scrollTo(0,k*L);if(k<1)requestAnimationFrame(s);else res()})(t0)})""")
    fr = pg.evaluate("()=>window.__fr"); ctx.close()
    return summarize([[0, r[1]] for r in fr["f"]], [])

def table(name, res):
    print("\n== %s ==" % name)
    print("scene | frames | median ms | p95 ms | >33ms | >50ms | seeks | seek med ms | seek max ms | script ms | layout ms | style ms")
    for s, v in res.items():
        if s == "_film_dropped_total": print("film frames dropped/total: %s" % v); continue
        print("%s | %s | %s | %s | %s | %s | %s | %s | %s | %s | %s | %s" % ("calm-page" if name.startswith("calm") else ("outside" if s == -1 else s), v["frames"], v["median_ms"], v["p95_ms"], v["over33"], v["over50"], v["seeks"], v["seek_median_ms"], v["seek_max_ms"], v.get("ScriptDuration", ""), v.get("LayoutDuration", ""), v.get("RecalcStyleDuration", "")))

def main():
    out = C.arg_out(); a = sys.argv; rate = int(a[a.index("--rate") + 1]) if "--rate" in a else 4
    mode = a[a.index("--mode") + 1] if "--mode" in a else "both"
    srv, base = C.serve(); allres = {"cpu_throttle_rate": rate, "viewport": "402x874 dsf3 mobile", "browser": C.CHROME_APP if os.path.exists(C.CHROME_APP) else "playwright chromium"}
    with sync_playwright() as p:
        br = C.launch(p)
        for m in (["autoplay", "scrub"] if mode == "both" else [mode]):
            r = run_story(br, base, rate, m)
            if r is None: print("FAIL | frames | this browser cannot decode the story film (H.264); use the Google Chrome app"); sys.exit(2)
            allres[m] = r; table("story " + m, r)
        if mode == "both": allres["calm"] = run_calm(br, base, rate); table("calm version scroll", allres["calm"])
        br.close()
    srv.shutdown()
    json.dump(allres, open(os.path.join(out, "frames.json"), "w"), indent=1, default=str); print("\nJSON | " + os.path.join(out, "frames.json"))

if __name__ == "__main__": main()
