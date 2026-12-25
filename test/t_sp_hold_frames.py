"""Hold-frame check for autoplay of the home story (crew/sp-lag-1225). Local only; not run by the crew that wrote it.
Usage: ~/work/orbit/test/.venv/bin/python test/t_sp_hold_frames.py --out DIR [--hold default,A,B] [--thr 0.012]

WHAT IT CHECKS. In autoplay, narrator.js pauses the film at a "hold" film time until the scene has been up long enough (and the voice line has ended).
A hold is only acceptable on a SETTLED frame: the picture at the hold time and the picture 0.08 s later must be nearly identical, otherwise the
visitor sees a frozen, blurred or mid-motion frame (rain stopped in mid-air, the blurry amber "Call the crew" zoom at 16.40 s).
For each hold the check loads media/phone.mp4 in a fresh <video> in Chrome (H.264), seeks to t and to t+0.08, draws both to a 180x320 canvas and computes
the mean absolute difference over all pixels and RGB channels, divided by 255.  THRESHOLD (default 0.012 = about 3 of 255 levels on average; --thr to change):
a still picture re-decoded twice differs by well under 0.003 (codec noise); real motion over 0.08 s (rain, a zoom) is expected well above 0.012.
THE 0.012 CALIBRATION IS UNVERIFIED: the first run prints every difference value so it can be tuned. PASS if diff <= threshold, FAIL if above.
Prints 'PASS | hold=<mode> scene N <name> | t=.. diff=..', 'FAIL | ...' or 'UNSET | ...' (variant has no rest frame for that scene yet: not tested, not a fail).
--out DIR: on a FAIL both frames are saved as DIR/HOLDFAIL-<mode>-scene<N>-a.png and -b.png.
Film used: media/phone.mp4 only (story.js line 64 picks it on phones); wide.mp4 shares the cuts but its keyframes differ and it is not tested here.

WHICH HOLD TIMES (hold times are film times in seconds):
  default (no ?hold=): today's behavior, hold at cuts[i+1] - 0.25 for scenes 0..8 (narrator.js: 't > end - 0.25', 'i < 9'). Those are DUPLICATED here (HOLD_LEAD,
          LAST_HELD_SCENE) with a tie-check that reads assets/home/narrator.js and FAILs if the source no longer contains them; if the page exposes
          window.spHold (the fix does), its default-mode times are also tied to the duplicates.
  ?hold=A / ?hold=B: read from window.spHold.times (set by the page, null = no rest frame yet = UNSET). If the page does not expose it the variant FAILs ('not implemented').
EXPECTED TODAY (unrun): default FAIL at scene 1 (t=10.11) and scene 3 (t=16.40); other scenes unverified (the advisor's picture shows 22.30 and 23.55 as plausible
settled frames and 37.25 as slowly moving particles). A and B: green for every scene that has a rest frame; UNSET for the others until the table is filled."""
import sys, os, re, base64
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from playwright.sync_api import sync_playwright
import sp_common as C

HOLD_LEAD = 0.25          # duplicated from assets/home/narrator.js (tie-checked below)
LAST_HELD_SCENE = 8       # narrator.js holds only when i < 9
DT = 0.08
NAMES = {0: "intro", 1: "rain", 2: "records", 3: "website", 4: "call-the-crew", 5: "review", 6: "neighbors", 7: "months-later", 8: "repair-shop", 9: "closing"}
W, H = 180, 320

R = []
def emit(kind, name, detail=""):
    R.append(kind); print("%s | %s%s" % (kind, name, (" | " + str(detail)) if detail else ""), flush=True)

GRAB = """async ([src,times,W,H])=>{
 const v=document.createElement('video'); v.muted=true; v.playsInline=true; v.preload='auto'; v.src=src;
 await new Promise((res,rej)=>{v.onloadeddata=res; v.onerror=()=>rej(new Error('video error '+(v.error&&v.error.code)))});
 const c=document.createElement('canvas'); c.width=W; c.height=H; const x=c.getContext('2d',{willReadFrequently:true});
 const out=[];
 for(const t of times){
   v.currentTime=t; await new Promise(r=>v.addEventListener('seeked',r,{once:true}));
   await new Promise(r=>setTimeout(r,80));            // let the frame be presented
   x.drawImage(v,0,0,W,H);
   out.push({t:v.currentTime, px:Array.from(x.getImageData(0,0,W,H).data), png:c.toDataURL('image/png')});
 }
 return out}"""

def diff(a, b):
    s = n = 0
    for i in range(0, len(a), 4):
        s += abs(a[i] - b[i]) + abs(a[i + 1] - b[i + 1]) + abs(a[i + 2] - b[i + 2]); n += 3
    return s / n / 255.0

def tie_check():
    src = open(os.path.join(C.ROOT, "assets", "home", "narrator.js")).read()
    ok1 = ("end - %s" % HOLD_LEAD) in src and re.search(r"i < %d\b" % (LAST_HELD_SCENE + 1), src)
    emit("PASS" if ok1 else "FAIL", "tie-check narrator.js still holds at 'end - %s' for scenes i < %d" % (HOLD_LEAD, LAST_HELD_SCENE + 1), "" if ok1 else "narrator.js changed: update HOLD_LEAD/LAST_HELD_SCENE here")

def main():
    out = C.arg_out(); a = sys.argv[1:]
    modes = (a[a.index("--hold") + 1] if "--hold" in a else "default,A,B").split(",")
    thr = float(a[a.index("--thr") + 1]) if "--thr" in a else 0.012
    tie_check()
    srv, base = C.serve()
    with sync_playwright() as p:
        br = C.launch(p)
        for mode in modes:
            ctx = C.context(br, 402, 874, 3, True); pg = ctx.new_page()
            pg.goto(base + "/index.html" + ("" if mode == "default" else "?hold=" + mode))
            pg.wait_for_function("()=>typeof cuts!=='undefined'")
            cuts = pg.evaluate("()=>cuts")
            if not pg.evaluate("()=>!!document.createElement('video').canPlayType('video/mp4; codecs=\"avc1.42E01E\"')"):
                emit("FAIL", "hold=%s | this browser cannot decode H.264" % mode); ctx.close(); continue
            default_times = [round(cuts[i + 1] - HOLD_LEAD, 3) if i <= LAST_HELD_SCENE else None for i in range(10)]
            sp = pg.evaluate("()=>window.spHold||null")
            if mode == "default":
                times = default_times
                if sp and sp.get("mode") in ("", "default", None):
                    same = [None if x is None else round(x, 3) for x in sp["times"]] == default_times
                    emit("PASS" if same else "FAIL", "tie-check page default hold times equal the duplicated ones", "" if same else {"page": sp["times"], "test": default_times})
            else:
                if not sp or sp.get("mode") != mode:
                    emit("FAIL", "hold=%s | not implemented: window.spHold missing or wrong mode" % mode, sp); ctx.close(); continue
                times = sp["times"]
            todo = [(i, t) for i, t in enumerate(times) if t is not None]
            for i, t in enumerate(times):
                if t is None and i <= LAST_HELD_SCENE and mode != "default":
                    emit("UNSET", "hold=%s scene %d %s | no rest frame in the table yet (tools/extract_hold_frames.sh, then fill REST in narrator.js)" % (mode, i, NAMES[i]))
            if not todo: ctx.close(); continue
            ts = []
            for i, t in todo: ts += [t, round(t + DT, 3)]
            frames = pg.evaluate(GRAB, ["media/phone.mp4", ts, W, H])
            for k, (i, t) in enumerate(todo):
                fa, fb = frames[2 * k], frames[2 * k + 1]
                d = diff(fa["px"], fb["px"]); good = d <= thr
                emit("PASS" if good else "FAIL", "hold=%s scene %d %s | t=%.2f vs %.2f" % (mode, i, NAMES[i], t, t + DT), "diff=%.4f (threshold %.4f)" % (d, thr))
                if not good:
                    for tag, f in (("a", fa), ("b", fb)):
                        open(os.path.join(out, "HOLDFAIL-%s-scene%d-%s.png" % (mode, i, tag)), "wb").write(base64.b64decode(f["png"].split(",", 1)[1]))
            ctx.close()
        br.close()
    srv.shutdown()
    print("SUMMARY | %d PASS, %d FAIL, %d UNSET" % (R.count("PASS"), R.count("FAIL"), R.count("UNSET")))
    sys.exit(1 if "FAIL" in R else 0)

if __name__ == "__main__": main()
