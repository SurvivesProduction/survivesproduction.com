# Local check for the Victory demo. Needs: pip install playwright; playwright install chromium. Run from repo root: python3 demos/verify_victory.py (set CHROMIUM_PATH to use a preinstalled Chromium). Cloudflare beacon is faked locally.
import subprocess,time,sys,json
from urllib.parse import urlparse
from playwright.sync_api import sync_playwright
import os
ROOT=os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
srv=subprocess.Popen([sys.executable,'-m','http.server','8765','--bind','127.0.0.1'],cwd=ROOT,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
time.sleep(1)
B='http://127.0.0.1:8765/demos/'
SH=ROOT+'/demos/_shots/'
res=[];ok=True
def check(name,cond,extra=''):
    global ok
    res.append(('PASS' if cond else 'FAIL',name,extra))
    if not cond: ok=False
with sync_playwright() as p:
    br=p.chromium.launch(executable_path=os.environ.get('CHROMIUM_PATH') or None,args=['--no-sandbox'])
    for vw,vh,tag in [(390,844,'phone'),(1280,800,'desktop')]:
        ctx=br.new_context(viewport={'width':vw,'height':vh},device_scale_factor=1)
        pg=ctx.new_page()
        hosts={};cons=[];failed=[];posts=[]
        def onreq(r):
            h=urlparse(r.url).netloc; hosts[h]=hosts.get(h,0)+1
            if r.method!='GET': posts.append(r.method+' '+r.url)
        pg.on('request',onreq)
        pg.on('console',lambda m:cons.append(m.text) if m.type in('error','warning') else None)
        pg.on('pageerror',lambda e:cons.append('PAGEERROR '+str(e)))
        pg.on('requestfailed',lambda r:failed.append(r.url+' '+str(r.failure)))
        pg.route('**/static.cloudflareinsights.com/**',lambda r:r.fulfill(status=200,content_type='application/javascript',body=''))
        pg.route('**/cloudflareinsights.com/**',lambda r:r.fulfill(status=204,body=''))
        pg.goto(B+'victory-cigar/index.html'); pg.wait_for_load_state('networkidle')
        pg.screenshot(path=SH+f'victory-cigar-{tag}.jpg',type='jpeg',quality=60)
        check(f'{tag} vc noindex + CSP meta',pg.locator('meta[name=robots][content="noindex,nofollow"]').count()==1 and pg.locator('meta[http-equiv=Content-Security-Policy]').count()==1)
        check(f'{tag} vc demo pill present, no extra ribbon',pg.locator('.demo-ribbon').count()==1 and 'demo for mark' in pg.inner_text('.demo-ribbon').lower())
        check(f'{tag} vc no style attrs/inline scripts',pg.evaluate("()=>!document.querySelector('[style]')&&!Array.from(document.scripts).some(s=>!s.src)"))
        # polaroid tilt identical to original values
        rots=pg.eval_on_selector_all('.pol','e=>e.map(x=>getComputedStyle(x).getPropertyValue("--r").trim())')
        check(f'{tag} vc 8 polaroid tilts',rots==['-3deg','2.5deg','-1.5deg','3deg','-2deg','1.5deg','-2.5deg','2deg'],str(rots))
        if tag=='phone':
            for a in ['humidor','bar','fenway','archive','events','visit']:
                pg.goto(B+'victory-cigar/index.html'); pg.click('.burger'); check(f'{tag} vc menu opens',pg.is_visible('#menu'))
                pg.click(f'#menu a[href="#{a}"]'); time.sleep(2.5)
                top=pg.evaluate(f'document.getElementById("{a}").getBoundingClientRect().top')
                check(f'{tag} vc mobile nav #{a}',pg.url.endswith('#'+a) and not pg.is_visible('#menu') and -5<=top<=pg.viewport_size["height"]-100,str(round(top)))
            pg.goto(B+'victory-cigar/index.html'); pg.click('.burger'); pg.screenshot(path=SH+'victory-cigar-phone-menu.jpg',type='jpeg',quality=60)
            pg.keyboard.press('Escape'); check('phone vc Escape closes menu',not pg.is_visible('#menu'))
        else:
            for a in ['humidor','bar','fenway','archive','events','visit']:
                pg.goto(B+'victory-cigar/index.html'); pg.click(f'.nav a[href="#{a}"]'); time.sleep(2.5)
                top=pg.evaluate(f'document.getElementById("{a}").getBoundingClientRect().top')
                check(f'{tag} vc nav #{a}',pg.url.endswith('#'+a) and -5<=top<=pg.viewport_size["height"]-100,str(round(top)))
        pg.goto(B+'victory-cigar/index.html')
        pg.click('.hero a[href="#humidor"]'); time.sleep(.8); check(f'{tag} vc hero button',pg.url.endswith('#humidor'))
        # tabs
        pg.goto(B+'victory-cigar/index.html#bar'); time.sleep(.5)
        for t in pg.locator('[role=tab]').all():
            t.click(); pid=t.get_attribute('aria-controls')
            check(f'{tag} vc tab {t.inner_text()}',pg.is_visible('#'+pid) and t.get_attribute('aria-selected')=='true')
        # lightbox
        pg.goto(B+'victory-cigar/index.html#archive'); time.sleep(.8)
        n=pg.locator('.pol').count(); check(f'{tag} vc 8 polaroids',n==8)
        for i in range(n):
            pg.locator('.pol').nth(i).scroll_into_view_if_needed(); pg.locator('.pol').nth(i).click()
            ok_=pg.is_visible('.lightbox') and pg.evaluate('document.querySelector(".lightbox img").naturalWidth')>0
            if i==0: pg.screenshot(path=SH+f'victory-cigar-lightbox-{tag}.jpg',type='jpeg',quality=60)
            if i%2==0: pg.click('.lb-x')
            else: pg.keyboard.press('Escape')
            check(f'{tag} vc lightbox {i} opens w/ image and closes',ok_ and not pg.is_visible('.lightbox'))
        # links
        pg.goto(B+'victory-cigar/index.html')
        links=pg.eval_on_selector_all('a[href]','e=>e.map(a=>a.getAttribute("href"))')
        ext=sorted({l.split('/')[2] for l in links if l.startswith('http')})
        print(tag,'external link hosts',ext)
        check(f'{tag} vc external links only FB/IG/Maps',set(ext)<={'www.facebook.com','www.instagram.com','www.google.com'},str(ext))
        check(f'{tag} vc google links are maps',all('/maps/' in l for l in links if 'google.com' in l))
        check(f'{tag} vc tel/mailto',any(l=='tel:+15087564747' for l in links) and any(l.startswith('mailto:') for l in links))
        for l in set(links):
            if l.startswith('#'): check(f'{tag} vc anchor {l} exists',pg.locator('[id="%s"]'%l[1:]).count()==1)
        # images + fonts (scroll through so lazy loads fire)
        h=pg.evaluate('document.documentElement.scrollHeight')
        for y in range(0,h,500): pg.evaluate(f'window.scrollTo(0,{y})'); time.sleep(.05)
        time.sleep(.8)
        im=pg.evaluate('Array.from(document.images).map(i=>[i.getAttribute("src"),i.naturalWidth,i.alt.length>0])')
        check(f'{tag} vc images load ({len(im)})',all(w>0 for s,w,_ in im if s) and sum(1 for s,w,a in im if s and not a)<=1,str([x for x in im if x[1]==0 and x[0]]))
        fonts=pg.evaluate('Promise.all([...document.fonts].map(f=>f.load().then(()=>f.status,()=>"error"))).then(a=>a)')
        check(f'{tag} vc fonts load ({len(fonts)})',all(s=='loaded' for s in fonts),str(set(fonts)))
        check(f'{tag} vc no horizontal scroll',pg.evaluate('document.documentElement.scrollWidth<=innerWidth'))
        pg.goto(B+'victory-cigar/index.html#visit'); time.sleep(.8); pg.screenshot(path=SH+f'victory-cigar-visit-{tag}.jpg',type='jpeg',quality=60)
        pg.goto(B+'victory-cigar/index.html'); pg.screenshot(path=SH+f'victory-cigar-full-{tag}.jpg',type='jpeg',quality=50,full_page=True) if tag=='phone' else None
        time.sleep(.5)
        print(tag,'hosts',hosts); print(tag,'console errs/warns',cons); print(tag,'failed',failed); print(tag,'non-GET',posts)
        check(f'{tag} 0 console errors',not cons,str(cons)); check(f'{tag} 0 failed requests',not failed,str(failed))
        check(f'{tag} only localhost + beacon hosts',set(hosts)<= {'127.0.0.1:8765','static.cloudflareinsights.com','cloudflareinsights.com'},str(hosts))
        check(f'{tag} no non-GET',not posts)
        ctx.close()
    br.close()
srv.terminate()
for r in res: print(*r)
print('ALL PASS' if ok else 'SOME FAIL', sum(r[0]=='PASS' for r in res),'/',len(res))
