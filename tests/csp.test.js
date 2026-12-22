// Opens every page headless against a local static server; all external hosts are
// faked (aborted/stubbed), so no real network. Fails on any CSP violation.
const http = require('http'), fs = require('fs'), path = require('path');
const { chromium } = require('playwright');
const ROOT = path.resolve(__dirname, '..');
const PAGES = ['/', '/leads.html', '/jobs/', '/offer/', '/privacy/', '/towns/'];
const TYPES = { '.html': 'text/html', '.js': 'text/javascript', '.css': 'text/css', '.json': 'application/json', '.webp': 'image/webp', '.png': 'image/png' };
const srv = http.createServer((q, r) => {
  let p = decodeURIComponent(q.url.split('?')[0]); if (p.endsWith('/')) p += 'index.html';
  const f = path.join(ROOT, p);
  if (!f.startsWith(ROOT) || !fs.existsSync(f)) { r.writeHead(404); return r.end(); }
  r.writeHead(200, { 'content-type': TYPES[path.extname(f)] || 'application/octet-stream' }); r.end(fs.readFileSync(f));
});
(async () => {
  await new Promise(ok => srv.listen(0, '127.0.0.1', ok));
  const base = 'http://127.0.0.1:' + srv.address().port;
  const browser = await chromium.launch();
  let bad = 0;
  for (const pg of PAGES) {
    const page = await browser.newPage();
    const v = [];
    await page.route(u => !u.href.startsWith(base), r => {
      const u = r.request().url();
      if (u.includes('fonts.googleapis.com')) return r.fulfill({ contentType: 'text/css', body: '' });
      if (u.includes('cloudflareinsights.com/beacon')) return r.fulfill({ contentType: 'text/javascript', body: '' });
      return r.abort();
    });
    page.on('console', m => { if (/content security policy/i.test(m.text())) v.push(m.text()); });
    page.on('pageerror', e => { if (/content security policy/i.test(e.message)) v.push(e.message); });
    await page.goto(base + pg, { waitUntil: 'load' });
    await page.waitForTimeout(500);
    if (pg === '/') { // the inline theme script must have run
      const t = await page.evaluate(() => document.documentElement.getAttribute('data-theme'));
      if (!t) { v.push('inline theme script did not run'); }
    }
    console.log((v.length ? 'FAIL ' : 'ok   ') + pg + (v.length ? '\n  ' + v.join('\n  ') : ''));
    bad += v.length; await page.close();
  }
  await browser.close(); srv.close();
  if (bad) { console.log('CSP test FAILED'); process.exit(1); }
  console.log('CSP test passed: ' + PAGES.length + ' pages, 0 violations');
})();
