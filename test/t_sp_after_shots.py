"""Saves 402-wide screenshots of every scene of the home story and of the galaxy section.
Usage: ~/work/orbit/test/.venv/bin/python test/t_sp_after_shots.py --out DIR
Uses the REAL film (needs the Google Chrome app: H.264) scrubbed by scroll to the middle of each scene, 402x874 mobile emulation, scale 2.
Chromium phone emulation is not Safari: these are not iOS screenshots. Files: scene0.png .. scene9.png, interlude.png, galaxy-headline.png,
galaxy-chips.png, galaxy-list.png, plus the same scenes with the voice button on (scene*-voice-on.png)."""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from playwright.sync_api import sync_playwright
import sp_common as C

def main():
    out = C.arg_out(); srv, base = C.serve(); n = 0
    with sync_playwright() as p:
        br = C.launch(p); ctx = C.context(br, 402, 874, 2, True); pg = ctx.new_page(); pg.goto(base + "/index.html")
        pg.wait_for_function("()=>document.body.classList.contains('motion')")
        if not pg.evaluate("()=>!!document.createElement('video').canPlayType('video/mp4; codecs=\"avc1.42E01E\"')"):
            print("FAIL | shots | browser cannot decode H.264"); sys.exit(2)
        pg.evaluate("scrollTo(0,10)"); pg.evaluate("()=>pause()")
        for voice in (False, True):
            pg.evaluate("v=>{const b=document.querySelector('#narr-btn');if((b.getAttribute('aria-pressed')==='true')!==v)b.click()}", voice)
            cuts = pg.evaluate("()=>cuts")
            for name, t in [("scene%d" % i, (cuts[i] + cuts[i + 1]) / 2) for i in range(10)] + [("interlude", 27.9)]:
                pg.evaluate("t=>{pause();scrollTo(0,posFor(t)/7*len())}", t)
                try: pg.wait_for_function("t=>loaded&&!vid.seeking&&Math.abs(vid.currentTime-t)<.25&&document.body.classList.contains('playingStory')", arg=t, timeout=20000)
                except Exception as e: print("WARN | %s film did not settle: %s" % (name, str(e)[:80]))
                pg.wait_for_timeout(1200)  # subtitle fade, pop cards, tracker transitions
                f = os.path.join(out, name + ("-voice-on" if voice else "") + ".png"); pg.screenshot(path=f); n += 1; print("SHOT |", f)
        for name, sel in [("galaxy-headline", ".how-copy h2"), ("galaxy-chips", ".stats"), ("galaxy-list", "#links")]:
            pg.evaluate("s=>document.querySelector(s).scrollIntoView({block:'center'})", sel); pg.wait_for_timeout(700)
            f = os.path.join(out, name + ".png"); pg.screenshot(path=f); n += 1; print("SHOT |", f)
        br.close()
    srv.shutdown(); print("DONE | %d screenshots in %s" % (n, out))

if __name__ == "__main__": main()
