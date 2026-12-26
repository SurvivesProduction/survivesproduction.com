"""Layout checks for the home story on phones (crew/sp-mobile-1225). Prints one 'PASS | name' or 'FAIL | name | detail' per assertion.
Usage: ~/work/orbit/test/.venv/bin/python test/t_sp_mobile_layout.py --out DIR     (a screenshot is saved to DIR for every FAIL group)

HOW SCENES ARE DRIVEN (deterministic, no video decoding): the story is a film scrubbed by scroll. story.js reads the film clock
(vid.currentTime), and scene(t) / paint(t) map a time to scene 0..9. This test replaces the clock with window.__T (sp_common.FAKE_FILM),
sets loaded/motion, and calls the page's own paint(t) at the middle of each scene (cuts[i]..cuts[i+1]), plus t=27.9 (the "months later"
interlude peak). narrator.js then writes the subtitle line #narr exactly as in production.
NARRATOR "on / off": the page has no switch that hides the subtitle line (#narr always shows while the story plays). The only narrator switch
is the voice button #narr-btn (label 🔇/🔊, which changes the control row width). So "off" = voice off (default), "on" = voice on (audio stubbed).
BOTTOM BAR: no 'bar83' assertion any more. The page lays the stage out in svh (the small viewport, which already excludes the browser bar) and the owner's
screenshots show the controls ending about 746 css px down with the bar starting near 790. The real requirement is 'inside the stage', checked at every size,
plus the extra profile 402x791 (= 874 minus an ASSUMED 83 px bar) where the stage must still hold every control and text line.
PROFILE 402x703: the visible page the owner's phone screenshots show (about 402 by 703 css px with the browser bars in view). Measured from screenshots, not on a device.

ASSERTION COUNT, before (d0c63cc) -> after (be0c1be): 318 -> 288, difference 30, by cause (counted from the diff, not run):
  22  removed 'ASSUMED-bar83 clear' lines: 11 scene times x 2 voice states, only at 402x874.
   8  fewer 'text-vs-text' lines: the check prints that line only when more than one text element is visible, and be0c1be made the visibility test
      multiply opacity through the ancestors, so an element hidden by a faded parent no longer counts as visible. Before, every one of the 88 text
      times (4 profiles x 22) printed it (318 = 22 + 4 x 52 + 88); after, 80 do. Which 8 is not known without a run (expected: the interlude, both voice states, at each of the 4 profiles).
With 402x703 added (5 profiles) expect 52 fixed lines per profile (44 scene lines + 8 galaxy lines) plus 22 text-vs-text lines minus any skipped: about 288 + 52 + 20..22 = 360..362."""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from playwright.sync_api import sync_playwright
import sp_common as C

R = []
def ok(name, cond, detail=""):
    R.append(("PASS" if cond else "FAIL", name, detail)); print(("PASS | " if cond else "FAIL | ") + name + ((" | " + str(detail)[:300]) if (detail and not cond) else ""), flush=True)

# scene text = what the visitor reads (narrator line, active scene headline, months-later card); controls = every visible child of .controls
SCENE_JS = """()=>{
 const eff=e=>{let o=1;for(let n=e;n&&n.nodeType===1;n=n.parentElement)o*=+getComputedStyle(n).opacity;return o};
 const vis=e=>{if(!e)return false;const c=getComputedStyle(e),r=e.getBoundingClientRect();return c.display!=='none'&&c.visibility!=='hidden'&&eff(e)>.05&&r.width>1&&r.height>1&&!e.hidden&&!e.closest('[hidden]')};
 const box=e=>{const r=e.getBoundingClientRect();return {l:r.left,t:r.top,r:r.right,b:r.bottom}};
 const text=[],ctl=[];
 const add=(n,e)=>{if(vis(e))text.push([n,box(e)])};
 add('narr',document.querySelector('#narr'));
 add('headline',document.querySelector('article.on h2'));
 add('interlude',document.querySelector('#interlude p'));
 document.querySelectorAll('.controls > *').forEach(e=>{if(vis(e))ctl.push([(e.id||e.textContent.trim().slice(0,10)),box(e)])});
 const st=document.querySelector('.stage').getBoundingClientRect();
 return {text,ctl,stage:{t:st.top,b:st.bottom},H:innerHeight,W:innerWidth,narrText:(document.querySelector('#narr').textContent||'').length}}"""
HIT = lambda a, b: a["l"] < b["r"] and b["l"] < a["r"] and a["t"] < b["b"] and b["t"] < a["b"]

def scene_times(pg):
    cuts = pg.evaluate("()=>cuts")
    return [("scene%d" % i, (cuts[i] + cuts[i + 1]) / 2) for i in range(10)] + [("interlude", 27.9)]

def run_profile(br, base, prof, out, bar):
    pname, w, h, dpr = prof
    ctx = C.context(br, w, h, dpr, True, [C.FAKE_FILM])
    pg = ctx.new_page(); pg.goto(base + "/index.html")
    pg.wait_for_function("()=>document.body.classList.contains('motion')")
    pg.evaluate("scrollTo(0,10)")  # the 2.6 s autoplay only starts at the very top
    for voice in (False, True):
        pg.evaluate("v=>{const b=document.querySelector('#narr-btn');if((b.getAttribute('aria-pressed')==='true')!==v)b.click()}", voice)
        vname = "voice-on" if voice else "voice-off"
        for sname, t in scene_times(pg):
            pg.evaluate(C.SET_SCENE, t)
            d = pg.evaluate(SCENE_JS)
            tag = "%s %s %s" % (pname, sname, vname)
            bad = []
            for tn, tb in d["text"]:
                for cn, cb in d["ctl"]:
                    if HIT(tb, cb): bad.append("%s x %s" % (tn, cn))
            ok("text-vs-controls | %s" % tag, not bad, bad)
            if len(d["text"]) > 1:
                hh = [(a[0], b[0]) for i, a in enumerate(d["text"]) for b in d["text"][i + 1:] if HIT(a[1], b[1])]
                ok("text-vs-text | %s" % tag, not hh, hh)
            inside = all(b["b"] <= d["stage"]["b"] + 1 and b["t"] >= d["stage"]["t"] - 1 and b["l"] >= -1 and b["r"] <= d["W"] + 1 for _, b in d["text"] + d["ctl"])
            ok("inside-stage | %s" % tag, inside, d)
            if bad or not inside:
                pg.screenshot(path=os.path.join(out, "FAIL-layout-%s-%s-%s.png" % (pname, sname, vname)))
    # ---- galaxy section (#how): the sticky map must not overlap headline, paragraph, three chips, or the list
    pg.evaluate("scrollTo(0,10)")
    GAL = """sel=>{const how=document.querySelector('#how'),map=how.querySelector('.how-map canvas');
      const rs=e=>{const r=e.getBoundingClientRect();return {l:r.left,t:r.top,r:r.right,b:r.bottom}};
      const els={headline:how.querySelector('.how-copy h2'),paragraph:how.querySelector('.how-copy > p'),list:how.querySelector('#links')};
      const chips=[...how.querySelectorAll('.stats li')];chips.forEach((c,i)=>els['chip'+(i+1)]=c);
      const e=els[sel];e.scrollIntoView({block:'center'});return new Promise(r=>setTimeout(()=>r({map:rs(map),el:rs(e),H:innerHeight,n:chips.length}),350))}"""
    for sel in ["headline", "paragraph", "chip1", "chip2", "chip3", "list"]:
        d = pg.evaluate(GAL, sel)
        x = HIT(d["map"], d["el"])
        ok("galaxy-vs-%s | %s | element centred in view" % (sel, pname), not x, (d["map"], d["el"]))
        if x: pg.screenshot(path=os.path.join(out, "FAIL-galaxy-%s-%s.png" % (pname, sel)))
    ok("galaxy section has three number chips | %s" % pname, d["n"] == 3, d["n"])
    # while the visitor scrolls through the section the map must never cover headline/paragraph/chips/list in the viewport
    ys = pg.evaluate("()=>{const r=document.querySelector('#how').getBoundingClientRect();return [scrollY+r.top-innerHeight*.5,scrollY+r.bottom-innerHeight*.5]}")
    step = max(60, h // 8); y = ys[0]; hits = []
    while y < ys[1]:
        pg.evaluate("y=>scrollTo(0,y)", y); pg.wait_for_timeout(60)
        r = pg.evaluate("""()=>{const how=document.querySelector('#how'),m=how.querySelector('.how-map canvas').getBoundingClientRect();
          const q=[['headline','.how-copy h2'],['paragraph','.how-copy > p'],['list','#links']].map(([n,s])=>[n,how.querySelector(s).getBoundingClientRect()]);
          how.querySelectorAll('.stats li').forEach((c,i)=>q.push(['chip'+(i+1),c.getBoundingClientRect()]));
          return q.filter(([n,b])=>m.left<b.right&&b.left<m.right&&m.top<b.bottom&&b.top<m.bottom&&b.bottom>0&&b.top<innerHeight).map(a=>a[0])}""")
        if r: hits.append((int(y), r))
        y += step
    ok("galaxy-never-covers-text-while-scrolling | %s" % pname, not hits, hits[:4])
    if hits: pg.screenshot(path=os.path.join(out, "FAIL-galaxy-scroll-%s.png" % pname))
    ctx.close()

def main():
    out = C.arg_out(); srv, base = C.serve()
    with sync_playwright() as p:
        br = C.launch(p)
        for prof in C.PROFILES + [("402x791", 402, 791, 3), ("402x703", 402, 703, 3)]:
            run_profile(br, base, prof, out, bar=(prof[0] == "402x874"))
        br.close()
    srv.shutdown()
    f = [r for r in R if r[0] == "FAIL"]
    print("SUMMARY | %d assertions, %d FAIL" % (len(R), len(f))); sys.exit(1 if f else 0)

if __name__ == "__main__": main()
