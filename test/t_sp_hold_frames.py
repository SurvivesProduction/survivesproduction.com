"""Hold-frame check for autoplay of the home story (crew/sp-lag-1225). Local only; not run by the crew that wrote it.
Usage: ~/work/orbit/test/.venv/bin/python test/t_sp_hold_frames.py --out DIR [--hold default,A,B,off] [--thr 0.012] [--calm 0.08]

WHAT IT CHECKS. In autoplay narrator.js pauses the film on a "hold" frame until the scene has been up long enough (3.8 s, and with the narrator on its voice line has ended).
A held frame must be (1) READABLE, (2) CALM and (3) NOT INSIDE A ZOOM; and the film must never play below 0.70x in the variants. All frames are read from media/phone.mp4 in a fresh <video>
in Chrome (H.264), seeked to t and t+0.08, drawn at 180x320.
  EDGE MEASURE = mean over pixels of (|dx| + |dy|) of the luma (0..255), the same measure for every frame (the advisor's numbers: readable frames 20..25, the zoom 4..5, the blank amber frame 0.3).
  (1) READABLE: edge(hold frame) >= 0.5 * edge of the sharpest frame of its scene (scene scanned every 0.25 s). A blank or blurred frame FAILS even with zero motion.
  (2) CALM (REQUIRED ONLY FOR SCENES 3 AND 5; for the other scenes it is reported, never failed: scenes 0,1,2,4,6,7 are a continuous camera move, motion 6..15 at every frame, so
      no frame is both readable and motionless and the hold relies on the slow scale drift; scene 8 is reported too): mean absolute RGB difference between t and t+0.08, divided by 255, <= --calm (default 0.08). It is also compared with the strict --thr (default 0.012) and printed as settled=yes|no.
      WHY TWO LEVELS: the advisor found no frame of scene 3 that is both readable and motionless (15.2 s is readable, the camera still moves, earlier diff .0744), so a paused frame may drift a little
      (the page also scales it slowly while it holds). BOTH THRESHOLDS ARE UNCALIBRATED: every value is printed.
  (3) NOT IN A ZOOM: t < cut - ZOOM_LEAD (0.85 s: the advisor sees scene 3 inside the zoom from 15.8 s, cut 16.65), the last stretch of film before the cut.
  (4) MIN RATE: in A and B autoplay the film's playbackRate must never be below 0.70 while playing (sampled every 50 ms).
Prints 'INFO | ...' for the off scenes (informational) and 'PASS | ...' / 'FAIL | ...' (readable / calm / zoom values on every line) or 'UNSET | ...' (the variant has no hold frame for that scene yet: not tested, not a fail).
--out DIR: on a FAIL both frames are saved as DIR/HOLDFAIL-<mode>-scene<N>-a.png and -b.png.

WHICH HOLD TIMES:
  default (no ?hold=): behaves as B (the owner chose B after the phone check). The page's window.spHold must report mode B, minRate 0.70, stretch true for scenes 0..8, and its hold
          times are judged like B's. The autoplay run is not repeated for default (same code path as ?hold=B, covered by the B scenes).
  ?hold=<anything else than A, B, off> (e.g. x): falls back to B (checked with ?hold=x, mode/minRate/stretch only).
  off (?hold=off): the OLD timing, cuts[i+1] - 0.25 for scenes 0..8 (narrator.js 'end - 0.25', 'i < 9'), duplicated here (HOLD_LEAD, LAST_HELD_SCENE) with a tie-check against the source.
          EXPECTED RED on the pixel conditions: every old hold lies inside the zoom and most are moving (first run: diffs .0627 .0618 .0871 .0278 .0920 .0396 .0534 .0610 .0128).
          That documents the old behaviour: off scenes print INFO, never FAIL, and do not count in the summary's FAIL. Only the tie-checks on 'off' (source text, spHold mode 'off', times) can FAIL.
  ?hold=A / ?hold=B: window.spHold.times (number = the hold frame, null = UNSET), window.spHold.minRate (A 1.0, B 0.70), window.spHold.stretch (B true for scenes 0..8, A false).
  A: film at 1.0x, holds only. B: stretches down to 0.70x first, then holds for the remainder.
AUTOPLAY FREEZE CHECK (A and B, voice off and on): the page is put in real autoplay (click #play), vid.currentTime is sampled every 50 ms, a stretch where it stays unchanged > 0.3 s is a freeze.
Each freeze is judged by (1)-(3) at its frozen time; a freeze on a hold frame that passes is fine; a freeze that fails, or any freeze inside a zoom (the film must play through it), is a FAIL.
A freeze in a scene with no hold frame yet (UNSET) is reported 'UNSET', not failed. One line per scene 0..8 and voice state, with the longest freeze.
EXPECTED (unrun) with the provisional table (edge/motion tables of 18:37): readable and outside the zoom at every scene; calm required and expected to pass at scene 3 (15.15, motion about 13 in the motion
table, diff must be <= 0.08: borderline) and scene 5 (22.85, motion 0.3); scene 8's provisional frame is the latest readable one in the edge table (no motion data there)."""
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

GRAB = """async ([src,times,W,H,keep])=>{
 const v=document.createElement('video'); v.muted=true; v.playsInline=true; v.preload='auto'; v.src=src;
 await new Promise((res,rej)=>{v.onloadeddata=res; v.onerror=()=>rej(new Error('video error '+(v.error&&v.error.code)))});
 const c=document.createElement('canvas'); c.width=W; c.height=H; const x=c.getContext('2d',{willReadFrequently:true});
 const out=[];
 for(let k=0;k<times.length;k++){
   v.currentTime=times[k]; await new Promise(r=>v.addEventListener('seeked',r,{once:true}));
   await new Promise(r=>setTimeout(r,80));            // let the frame be presented
   x.drawImage(v,0,0,W,H);
   const d=x.getImageData(0,0,W,H).data, g=new Float32Array(W*H);
   for(let i=0;i<W*H;i++) g[i]=.299*d[4*i]+.587*d[4*i+1]+.114*d[4*i+2];
   let e=0; for(let y=0;y<H-1;y++) for(let q=0;q<W-1;q++){const i=y*W+q; e+=Math.abs(g[i+1]-g[i])+Math.abs(g[i+W]-g[i])}
   out.push({edge:e/((W-1)*(H-1)), px:keep[k]?Array.from(d):null, png:keep[k]?c.toDataURL('image/png'):null});
 }
 return out}"""

SAMPLE = """()=>{window.__S=[];window.__done=false;let started=false;
 const iv=setInterval(()=>{const t=vid.currentTime;window.__S.push([Math.round(performance.now()),t,vid.playbackRate,vid.paused?1:0]);
  if(t>0.1)started=true; if(started&&(vid.ended||t>40.5)){window.__done=true;clearInterval(iv)}},50)}"""

ZOOM_LEAD = 0.85; SCAN_STEP = 0.25; READ_FRAC = 0.5; MIN_RATE = 0.70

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

# Scenes 0,1,2,4,6,7 are one continuous camera move (motion 6..15 on every frame of the motion table): no frame there is both readable and motionless, so the hold
# relies on the slow scale drift and CALM is only REPORTED for them. Scenes 3 and 5 have settled/near-settled frames: CALM must pass there. Scene 8: reported (motion about 2 at best).
CALM_REQUIRED = (3, 5)

def judge(t, cut, edge, emax, d, thr, calm, sc):
    """(ok, text) for one held frame: readable and outside the zoom always; calm only where CALM_REQUIRED (else reported)."""
    rd = edge >= READ_FRAC * emax; req = sc in CALM_REQUIRED; cm = d <= calm or not req; nz = t < cut - ZOOM_LEAD
    txt = "edge=%.1f (scene max %.1f, need >= %.1f) %s | diff=%.4f settled=%s calm<=%.3f %s | %s" % (
        edge, emax, READ_FRAC * emax, "readable" if rd else "NOT READABLE", d, "yes" if d <= thr else "no", calm,
        ("calm" if d <= calm else "MOVING (required)") if req else ("calm" if d <= calm else "moving (reported, not required: continuous camera move)"),
        "outside the zoom" if nz else "INSIDE THE ZOOM (last %.2f s before the cut %.2f)" % (ZOOM_LEAD, cut))
    return rd and cm and nz, txt

def main():
    out = C.arg_out(); a = sys.argv[1:]
    modes = (a[a.index("--hold") + 1] if "--hold" in a else "default,A,B,off").split(",")
    thr = float(a[a.index("--thr") + 1]) if "--thr" in a else 0.012
    calm = float(a[a.index("--calm") + 1]) if "--calm" in a else 0.08
    tie_check()
    srv, base = C.serve()
    with sync_playwright() as p:
        br = C.launch(p)
        emax = None
        for mode in modes:
            ctx = C.context(br, 402, 874, 3, True); pg = ctx.new_page()
            pg.goto(base + "/index.html" + ("" if mode == "default" else "?hold=" + mode))
            eff = "B" if mode == "default" else mode      # the mode the page must report
            pg.wait_for_function("()=>typeof cuts!=='undefined'")
            # v3.js clicks #play by itself 2.6 s after load when the page is at the very top: a later test click would then PAUSE the film (the cause of the
            # 180 s stall at t=1.15 in the first voice-off runs). Scrolling 10 px right away switches that off; the test starts autoplay itself.
            pg.evaluate("scrollTo(0,10)")
            cuts = pg.evaluate("()=>cuts")
            if not pg.evaluate("()=>!!document.createElement('video').canPlayType('video/mp4; codecs=\"avc1.42E01E\"')"):
                emit("FAIL", "hold=%s | this browser cannot decode H.264" % mode); ctx.close(); continue
            if emax is None:   # sharpest frame of every scene, scanned once
                grid = [(i, round(cuts[i] + 0.1 + k * SCAN_STEP, 3)) for i in range(9) for k in range(int((cuts[i + 1] - cuts[i] - 0.15) / SCAN_STEP) + 1)]
                fr = pg.evaluate(GRAB, ["media/phone.mp4", [t for _, t in grid], W, H, [False] * len(grid)])
                emax = [max([f["edge"] for (i, _), f in zip(grid, fr) if i == sc] or [1.0]) for sc in range(9)]
                print("INFO | sharpest-frame edge per scene 0..8: " + " ".join("%.1f" % e for e in emax), flush=True)
            default_times = [round(cuts[i + 1] - HOLD_LEAD, 3) if i <= LAST_HELD_SCENE else None for i in range(10)]
            sp = pg.evaluate("()=>window.spHold||null")
            if mode == "off":
                times = default_times
                if not sp or sp.get("mode") != "off":
                    emit("FAIL", "hold=off | tie-check: window.spHold missing or mode is not 'off'", sp); ctx.close(); continue
                same = [None if x is None else round(x, 3) for x in sp["times"]] == default_times
                emit("PASS" if same else "FAIL", "tie-check hold=off page hold times equal the duplicated old ones", "" if same else {"page": sp["times"], "test": default_times})
                emit("PASS" if sp.get("minRate") is None else "FAIL", "tie-check hold=off | spHold.minRate is null (old timing has no variant rate floor)", sp.get("minRate"))
            else:
                if not sp or sp.get("mode") != eff:
                    emit("FAIL", "hold=%s | window.spHold missing or wrong mode (want %s)" % (mode, eff), sp); ctx.close(); continue
                times = sp["times"]
                want_st = [eff == "B" and i < 9 for i in range(10)]; got_st = [bool(x) for x in (sp.get("stretch") or [None] * 10)]
                emit("PASS" if got_st == want_st else "FAIL", "hold=%s | spHold.stretch: B stretches every scene 0..8, A none" % mode, "" if got_st == want_st else {"page": sp.get("stretch")})
                want_r = 1.0 if eff == "A" else MIN_RATE
                emit("PASS" if abs((sp.get("minRate") or 0) - want_r) < 1e-6 else "FAIL", "hold=%s | spHold.minRate is %s (never below 0.70x)" % (mode, want_r), sp.get("minRate"))
                if mode == "default":      # no switch = B, and an unknown value falls back to B
                    pg2 = ctx.new_page(); pg2.goto(base + "/index.html?hold=x"); pg2.wait_for_function("()=>!!window.spHold")
                    sx = pg2.evaluate("()=>window.spHold"); okx = sx.get("mode") == "B" and abs((sx.get("minRate") or 0) - MIN_RATE) < 1e-6 and all(sx.get("stretch")[:9])
                    emit("PASS" if okx else "FAIL", "hold=x (unknown value) falls back to B", "" if okx else sx); pg2.close()
            todo = [(i, t) for i, t in enumerate(times) if t is not None]
            for i in range(9):
                if times[i] is None and mode != "off":
                    emit("UNSET", "hold=%s scene %d %s | no hold frame yet: fill REST[%d] in narrator.js from the extract table (tools/extract_hold_frames.sh edge.csv)" % (mode, i, NAMES[i], i))
            ts = []
            for i, t in todo: ts += [t, round(t + DT, 3)]
            frames = pg.evaluate(GRAB, ["media/phone.mp4", ts, W, H, [True] * len(ts)]) if ts else []
            for k, (i, t) in enumerate(todo):
                fa, fb = frames[2 * k], frames[2 * k + 1]
                d = diff(fa["px"], fb["px"]); good, txt = judge(t, cuts[i + 1], fa["edge"], emax[i], d, thr, calm, i)
                kind = ("PASS" if good else "FAIL") if mode != "off" else "INFO"   # off = the old timing, documented, never failed
                emit(kind, "hold=%s scene %d %s | t=%.2f%s" % (mode, i, NAMES[i], t, "" if mode != "off" else " | old timing (informational): " + ("would pass" if good else "would fail")), txt)
                if not good: save(out, mode, i, fa, fb)
            if mode in ("default", "off"): ctx.close(); continue
            # real autoplay: no freeze outside a passing hold frame, never below 0.70x; voice off then on
            for voice in (False, True):
                vname = "on" if voice else "off"
                if voice:
                    pg.reload(); pg.wait_for_function("()=>typeof cuts!=='undefined'&&!!window.spHold"); pg.evaluate("scrollTo(0,10)")
                    pg.evaluate("()=>document.querySelector('#narr-btn').click()")
                pg.wait_for_function("()=>document.body.classList.contains('motion')")
                pg.evaluate(SAMPLE)
                if not pg.evaluate("()=>auto"): pg.click("#play")      # only start it when the page has not started it (a click while playing pauses)
                try: pg.wait_for_function("()=>vid.currentTime>0.3&&!vid.paused", timeout=3000)
                except Exception:
                    emit("FAIL", "hold=%s autoplay voice-%s | autoplay did not start (film clock did not advance within 3 s)" % (mode, vname), pg.evaluate("()=>({auto,t:vid.currentTime,paused:vid.paused,src:vid.currentSrc,err:vid.error&&vid.error.code})"))
                    continue
                try: pg.wait_for_function("()=>window.__done", timeout=180000, polling=500)
                except Exception: emit("FAIL", "hold=%s autoplay voice-%s | the film did not reach its end within 180 s" % (mode, vname))
                S = pg.evaluate("()=>window.__S")
                slow = [x for x in S if not x[3] and 0.1 < x[1] < 40.5 and x[2] < MIN_RATE - 0.005]
                emit("FAIL" if slow else "PASS", "hold=%s autoplay voice-%s | playbackRate never below %.2f while playing" % (mode, vname, MIN_RATE), ("lowest %.3f at film t=%.2f, %d samples" % (min(x[2] for x in slow), slow[0][1], len(slow))) if slow else "")
                fr = freezes(S, cuts); fz = []
                if fr: fz = pg.evaluate(GRAB, ["media/phone.mp4", [x for f in fr for x in (round(f[0], 3), round(f[0] + DT, 3))], W, H, [True] * (2 * len(fr))])
                bad = {}; worst = {}; unset = {}
                for k, (t, dur, sc) in enumerate(fr):
                    worst[sc] = max(worst.get(sc, 0), dur)
                    if sc > 8: continue
                    if times[sc] is None: unset[sc] = unset.get(sc, 0) + dur; continue
                    good, txt = judge(t, cuts[sc + 1], fz[2 * k]["edge"], emax[sc], diff(fz[2 * k]["px"], fz[2 * k + 1]["px"]), thr, calm, sc)
                    if not good: bad.setdefault(sc, []).append("t=%.2f %.1fs %s" % (t, dur, txt)); save(out, mode + "-v" + vname, sc, fz[2 * k], fz[2 * k + 1])
                for sc in range(9):
                    if sc in unset: emit("UNSET", "hold=%s scene %d %s | autoplay voice-%s | froze %.1fs with no hold frame set (the fallback hold is on the last frame before the cut)" % (mode, sc, NAMES[sc], vname, unset[sc]))
                    else: emit("FAIL" if sc in bad else "PASS", "hold=%s scene %d %s | autoplay voice-%s | longest freeze %.1fs" % (mode, sc, NAMES[sc], vname, worst.get(sc, 0)), ("; ".join(bad[sc])) if sc in bad else "")
            ctx.close()
        br.close()
    srv.shutdown()
    print("SUMMARY | %d PASS, %d FAIL, %d UNSET, %d INFO (hold=off is informational, not failed)" % (R.count("PASS"), R.count("FAIL"), R.count("UNSET"), R.count("INFO")))
    sys.exit(1 if "FAIL" in R else 0)

if __name__ == "__main__": main()
