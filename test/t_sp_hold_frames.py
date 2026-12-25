"""Hold-frame check for autoplay of the home story (crew/sp-lag-1225). Local only; not run by the crew that wrote it.
Usage: ~/work/orbit/test/.venv/bin/python test/t_sp_hold_frames.py --out DIR [--hold default,A,B] [--thr 0.012]

WHAT IT CHECKS. In autoplay, narrator.js pauses the film at a "hold" film time until the scene has been up long enough (and the voice line has ended).
A hold is only acceptable on a SETTLED frame: the picture at the hold time and the picture 0.08 s later must be nearly identical, otherwise the
visitor sees a frozen, blurred or mid-motion frame (rain stopped in mid-air, the blurry amber "Call the crew" zoom at 16.40 s).
For each hold the check loads media/phone.mp4 in a fresh <video> in Chrome (H.264), seeks to t and to t+0.08, draws both to a 180x320 canvas and computes
the mean absolute difference over all pixels and RGB channels, divided by 255.  THRESHOLD (default 0.012 = about 3 of 255 levels on average; --thr to change):
a still picture re-decoded twice differs by well under 0.003 (codec noise); real motion over 0.08 s (rain, a zoom) is expected well above 0.012.
THE 0.012 CALIBRATION IS UNVERIFIED: the first run prints every difference value so it can be tuned. PASS if diff <= threshold, FAIL if above.
Prints 'PASS | hold=<mode> scene N <name> | t=.. diff=..' or 'FAIL | ...' (every diff is printed).
SCENES WITHOUT A REST FRAME (variants A and B, window.spHold.times[i] === null for i 0..8: the film never comes to rest there): checked by NO FREEZE instead.
The page is put in real autoplay (click #play; voice off, then voice on), the film clock vid.currentTime is sampled every 50 ms for the whole run, and any stretch where it
stays unchanged for more than 0.3 s is a freeze. Each freeze is then judged by the same pixel test at its frozen time: on a MOVING frame (diff above the threshold) it is the bug
-> FAIL 'frozen on a moving frame'; on a settled frame (diff <= threshold) it is fine. Per scene one line 'PASS|FAIL | hold=A scene N name | autoplay voice-off/on | longest freeze ..'.
VARIANT DIFFERENCE (tied here): window.spHold.stretch[i] says whether the variant stretches the play rate for scene i. A: stretch is false everywhere (1.0x), and a no-rest scene
that still needs reading/voice time holds on the film's last frame before the cut (cut - 0.05 s). That IS a freeze on a moving frame, but only at the cut, so for A it is REPORTED, NOT FAILED:
'HOLD-AT-CUT | ... | length Ns' (a freeze on a moving frame at t >= cut - 0.15 s). B: stretch is true for the no-rest scenes 0,1,2,4,6,7, and B must have NO freeze on a moving frame at all (a freeze at the cut fails in B).
Scenes with a rest frame get both: the pixel check at the rest time and the freeze check (a freeze there is expected, and passes only on a settled frame).
--out DIR: on a FAIL both frames are saved as DIR/HOLDFAIL-<mode>-scene<N>-a.png and -b.png.
Film used: media/phone.mp4 only (story.js line 64 picks it on phones); wide.mp4 shares the cuts but its keyframes differ and it is not tested here.

WHICH HOLD TIMES (hold times are film times in seconds):
  default (no ?hold=): today's behavior, hold at cuts[i+1] - 0.25 for scenes 0..8 (narrator.js: 't > end - 0.25', 'i < 9'). Those are DUPLICATED here (HOLD_LEAD,
          LAST_HELD_SCENE) with a tie-check that reads assets/home/narrator.js and FAILs if the source no longer contains them; if the page exposes
          window.spHold (the fix does), its default-mode times are also tied to the duplicates.
  ?hold=A / ?hold=B: read from window.spHold.times (set by the page): a number = the rest frame, null = no rest frame (that scene is stretched, not held). If the page does not
          expose it the variant FAILs ('not implemented').
FIRST RUN (default mode, reported by the integrator): FAIL at every scene 0..8, diffs .0627 .0618 .0871 .0278 .0920 .0396 .0534 .0610 .0128 at threshold .012.
Rest frames from the motion table: scene 3 16.50, scene 5 23.40, scene 8 37.42; scenes 0,1,2,4,6,7 have none (motion 6..15 through the last 1.4 s).
EXPECTED (unrun): A and B green: rest scenes 3,5,8 pass the pixel check (3: motion .45-.98, 5: .01, 8: 1.9-2.1 -> the 8 diff is the closest to the threshold) and no scene freezes on a moving frame."""
import sys, os, re, base64, time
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

SAMPLE = """()=>{window.__S=[];window.__done=false;let started=false;
 const iv=setInterval(()=>{const t=vid.currentTime;window.__S.push([Math.round(performance.now()),t]);
  if(t>0.1)started=true; if(started&&(vid.ended||t>40.5)){window.__done=true;clearInterval(iv)}},50)}"""

def freezes(samples, cuts):
    """[(t, seconds, scene)] for stretches where the film clock stayed unchanged for more than 0.3 s (after the film started, before the last 0.5 s)."""
    out = []; i = 0
    while i < len(samples):
        j = i
        while j + 1 < len(samples) and abs(samples[j + 1][1] - samples[i][1]) < 0.001: j += 1
        dur = (samples[j][0] - samples[i][0]) / 1000.0; t = samples[i][1]
        if dur > 0.3 and 0.1 < t < 40.5:
            out.append((t, dur, max(k for k in range(10) if cuts[k] <= t)))
        i = j + 1
    return out

def diff(a, b):
    s = n = 0
    for i in range(0, len(a), 4):
        s += abs(a[i] - b[i]) + abs(a[i + 1] - b[i + 1]) + abs(a[i + 2] - b[i + 2]); n += 3
    return s / n / 255.0

def save(out, mode, i, fa, fb):
    for tag, f in (("a", fa), ("b", fb)):
        open(os.path.join(out, "HOLDFAIL-%s-scene%d-%s.png" % (mode, i, tag)), "wb").write(base64.b64decode(f["png"].split(",", 1)[1]))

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
                want = [mode == "B" and i < 9 and times[i] is None for i in range(10)]
                got = [bool(x) for x in (sp.get("stretch") or [None] * 10)]
                same = got == want
                emit("PASS" if same else "FAIL", "hold=%s | spHold.stretch is %s" % (mode, "stretch for the no-rest scenes only in B, nowhere in A" ), "" if same else {"page": sp.get("stretch"), "want": want})
            todo = [(i, t) for i, t in enumerate(times) if t is not None]
            ts = []
            for i, t in todo: ts += [t, round(t + DT, 3)]
            frames = pg.evaluate(GRAB, ["media/phone.mp4", ts, W, H]) if ts else []
            for k, (i, t) in enumerate(todo):
                fa, fb = frames[2 * k], frames[2 * k + 1]
                d = diff(fa["px"], fb["px"]); good = d <= thr
                emit("PASS" if good else "FAIL", "hold=%s scene %d %s | t=%.2f vs %.2f" % (mode, i, NAMES[i], t, t + DT), "diff=%.4f (threshold %.4f)" % (d, thr))
                if not good: save(out, mode, i, fa, fb)
            if mode == "default": ctx.close(); continue
            # no-freeze check in real autoplay, voice off then voice on
            for voice in (False, True):
                if voice: pg.reload(); pg.wait_for_function("()=>typeof cuts!=='undefined'&&!!window.spHold")
                if voice: pg.evaluate("()=>document.querySelector('#narr-btn').click()")
                pg.evaluate(SAMPLE); pg.click("#play")
                try: pg.wait_for_function("()=>window.__done", timeout=180000, polling=500)
                except Exception: emit("FAIL", "hold=%s autoplay voice-%s | the film did not reach its end within 180 s" % (mode, "on" if voice else "off"))
                S = pg.evaluate("()=>window.__S"); fr = freezes(S, cuts)
                if fr:
                    fz = pg.evaluate(GRAB, ["media/phone.mp4", [x for f in fr for x in (round(f[0], 3), round(f[0] + DT, 3))], W, H])
                bad = {}; worst = {}; atcut = {}
                for k, (t, dur, sc) in enumerate(fr):
                    d = diff(fz[2 * k]["px"], fz[2 * k + 1]["px"])
                    worst[sc] = max(worst.get(sc, 0), dur)
                    if d > thr and mode == "A" and t >= cuts[sc + 1] - 0.15: atcut[sc] = atcut.get(sc, 0) + dur
                    elif d > thr: bad.setdefault(sc, []).append("t=%.2f %.1fs diff=%.4f" % (t, dur, d)); save(out, mode + ("-von" if voice else "-voff"), sc, fz[2 * k], fz[2 * k + 1])
                for sc in range(10):
                    if sc == 9: continue
                    rest = "rest %.2f" % times[sc] if times[sc] is not None else "no rest frame"
                    if sc in atcut: emit("HOLD-AT-CUT", "hold=%s scene %d %s | autoplay voice-%s | frozen on the last frame before the cut (a moving frame)" % (mode, sc, NAMES[sc], "on" if voice else "off"), "length %.1fs" % atcut[sc])
                    emit("FAIL" if sc in bad else "PASS", "hold=%s scene %d %s | autoplay voice-%s | %s | longest freeze %.1fs" % (mode, sc, NAMES[sc], "on" if voice else "off", rest, worst.get(sc, 0)),
                         ("frozen on a moving frame: " + "; ".join(bad[sc])) if sc in bad else "")
            ctx.close()
        br.close()
    srv.shutdown()
    print("SUMMARY | %d PASS, %d FAIL, %d HOLD-AT-CUT (reported, not failed)" % (R.count("PASS"), R.count("FAIL"), R.count("HOLD-AT-CUT")))
    sys.exit(1 if "FAIL" in R else 0)

if __name__ == "__main__": main()
