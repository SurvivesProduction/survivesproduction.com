# Local check for the two demos. Needs: pip install playwright; playwright install chromium. Run from repo root: python3 demos/verify_demos.py (set CHROMIUM_PATH to use a preinstalled Chromium). Network is faked: the Cloudflare beacon is answered locally.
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
        # --- GR
        pg.goto(B+'gr-appliance/index.html')
        for label,href in [('Services','services.html'),('About','about.html'),('Contact','contact.html'),('Home','index.html')]:
            pg.click('.site-nav a:text-is("%s")'%label); pg.wait_for_load_state()
            check(f'{tag} gr nav {label}',pg.url.endswith(href) and pg.locator('h1').count()==1)
        pg.screenshot(path=SH+f'gr-home-{tag}.png')
        pg.goto(B+'gr-appliance/services.html'); pg.screenshot(path=SH+f'gr-services-{tag}.png')
        pg.goto(B+'gr-appliance/about.html'); pg.screenshot(path=SH+f'gr-about-{tag}.png')
        pg.goto(B+'gr-appliance/index.html')
        pg.click('text=Pick a day & window'); pg.wait_for_load_state()
        check(f'{tag} gr home->book link',pg.url.endswith('contact.html#book'))
        pg.goto(B+'gr-appliance/index.html'); pg.click('text=Or send a service request'); check(f'{tag} gr home->request link',pg.url.endswith('contact.html#request'))
        calls=pg.eval_on_selector_all('a[href^="tel:"]','e=>e.map(a=>a.getAttribute("href"))')
        check(f'{tag} gr tel hrefs all tel:5555550100',len(calls)>=3 and set(calls)=={'tel:5555550100'},str(len(calls)))
        pg.goto(B+'gr-appliance/contact.html')
        check(f'{tag} gr form has no action/method',pg.eval_on_selector_all('form','f=>f.every(x=>!x.hasAttribute("action")&&!x.hasAttribute("method"))'))
        pg.screenshot(path=SH+f'gr-contact-{tag}.png',full_page=True)
        pg.click('#request-form button[type=submit]'); check(f'{tag} gr empty form shows error',pg.is_visible('#request-error'))
        pg.fill('#req-name','Test Person'); pg.fill('#req-phone','5555550123'); pg.select_option('#req-appliance','Washer')
        n0=sum(hosts.values())
        pg.click('#request-form button[type=submit]')
        check(f'{tag} gr request confirmation',pg.is_visible('#request-confirm') and 'Demo: in the live version this lands in ServiceDesk' in pg.inner_text('#request-confirm'))
        pg.locator('#request-confirm').scroll_into_view_if_needed(); pg.screenshot(path=SH+f'gr-request-confirmation-{tag}.png')
        check(f'{tag} gr no network on submit',sum(hosts.values())==n0)
        check(f'{tag} gr url unchanged after submit',pg.url.endswith('contact.html'))
        bs=pg.locator('#book-submit'); check(f'{tag} gr book disabled initially',bs.is_disabled())
        pg.locator('#day-options label').nth(1).click(); check(f'{tag} gr still disabled after day only',bs.is_disabled())
        pg.locator('.pickopt:has-text("Afternoon")').click(); check(f'{tag} gr enabled after both',bs.is_enabled())
        pg.locator('#book-form').scroll_into_view_if_needed(); pg.screenshot(path=SH+f'gr-booking-picker-{tag}.png')
        n0=sum(hosts.values()); bs.click()
        check(f'{tag} gr booking confirmation',pg.is_visible('#book-confirm') and 'Demo: in the live version this lands in ServiceDesk' in pg.inner_text('#book-confirm') and 'afternoon' in pg.inner_text('#book-summary'),pg.inner_text('#book-summary'))
        pg.locator('#book-confirm').scroll_into_view_if_needed(); pg.screenshot(path=SH+f'gr-booking-confirmation-{tag}.png')
        check(f'{tag} gr no network on booking',sum(hosts.values())==n0)
        ls=pg.evaluate('localStorage.length+sessionStorage.length+document.cookie.length'); check(f'{tag} gr nothing stored',ls==0)
        # all internal links on all gr pages resolve
        for f in ['index','services','about','contact']:
            pg.goto(B+f'gr-appliance/{f}.html')
            for h in pg.eval_on_selector_all('a[href]','e=>e.map(a=>a.getAttribute("href"))'):
                if h.startswith('tel:') or h.startswith('#'): continue
                r=pg.request.get(B+'gr-appliance/'+h.split('#')[0]); check(f'{tag} gr link {f}->{h}',r.status==200)
            imgs=pg.evaluate('Array.from(document.images).map(i=>i.naturalWidth)'); check(f'{tag} gr {f} images load',all(x>0 for x in imgs),str(imgs))
            check(f'{tag} gr {f} no inline style/script/handlers',pg.evaluate('''()=>!document.querySelector('[style]')&&!Array.from(document.scripts).some(s=>!s.src)&&!Array.from(document.querySelectorAll('*')).some(e=>Array.from(e.attributes).some(a=>a.name.startsWith('on')))'''))
            check(f'{tag} gr {f} ribbon+noindex',pg.is_visible('.demo-ribbon') and pg.locator('meta[name=robots][content="noindex,nofollow"]').count()==1)
            check(f'{tag} gr {f} no bracket text',('[confirm' not in pg.content()))
            check(f'{tag} gr {f} no horizontal scroll',pg.evaluate('document.documentElement.scrollWidth<=innerWidth'))
        # --- Victory
        pg.goto(B+'victory-cigar/index.html')
        pg.screenshot(path=SH+f'victory-cigar-{tag}.png')
        pg.screenshot(path=SH+f'victory-cigar-{tag}-full.png',full_page=True)
        for a in ['cigars','bar','fenway','events','lounge']:
            pg.goto(B+'victory-cigar/index.html')
            pg.click(f'.nav a[href="#{a}"]'); time.sleep(.8)
            top=pg.evaluate(f'document.getElementById("{a}").getBoundingClientRect().top')
            check(f'{tag} vc nav #{a} scrolls to section',pg.url.endswith('#'+a) and -5<=top<=pg.viewport_size["height"]-100,str(round(top)))
        for t,a in [('Hours & directions','visit'),('See the humidors','cigars')]:
            pg.goto(B+'victory-cigar/index.html'); pg.click(f'.hero a:text-is("{t}")'); time.sleep(.6)
            check(f'{tag} vc button {t}',pg.url.endswith('#'+a))
        check(f'{tag} vc tel href',pg.eval_on_selector('a.call','e=>e.getAttribute("href")')=='tel:+15087564747')
        pg.goto(B+'victory-cigar/index.html')
        im=pg.evaluate('Array.from(document.images).map(i=>[i.getAttribute("src"),i.naturalWidth,i.alt.length>0])')
        check(f'{tag} vc images load + alt',all(w>0 and a for _,w,a in im),str(im))
        check(f'{tag} vc no inline style/script',pg.evaluate('''()=>!document.querySelector('[style]')&&!Array.from(document.scripts).some(s=>!s.src)'''))
        check(f'{tag} vc ribbon+noindex',pg.is_visible('.demo-ribbon') and pg.locator('meta[name=robots][content="noindex,nofollow"]').count()==1)
        check(f'{tag} vc no horizontal scroll',pg.evaluate('document.documentElement.scrollWidth<=innerWidth'))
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
