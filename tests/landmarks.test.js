// Rendered-DOM landmark/heading checks in headless Chromium against a local static server
// (external hosts aborted: no real network). Optional axe run: AXE_PATH=/path/to/axe.min.js node tests/landmarks.test.js
const http = require('http'), fs = require('fs'), path = require('path');
const { chromium } = require('playwright');
const ROOT = path.resolve(__dirname, '..');
const TYPES = { '.html': 'text/html', '.js': 'text/javascript', '.css': 'text/css', '.json': 'application/json', '.webp': 'image/webp', '.png': 'image/png', '.svg': 'image/svg+xml' };
const srv = http.createServer((q, r) => {
  let p = decodeURIComponent(q.url.split('?')[0]); if (p.endsWith('/')) p += 'index.html';
  let f = path.join(ROOT, p), status = 200;
  if (!f.startsWith(ROOT) || !fs.existsSync(f) || fs.statSync(f).isDirectory()) { f = path.join(ROOT, '404.html'); status = 404; }
  r.writeHead(status, { 'content-type': TYPES[path.extname(f)] || 'application/octet-stream' }); r.end(fs.readFileSync(f));
});
const PAGES = ['/', '/offer/', '/towns/', '/jobs/', '/privacy/', '/no/such/page'];
(async () => {
  await new Promise(ok => srv.listen(0, '127.0.0.1', ok));
  const base = 'http://127.0.0.1:' + srv.address().port;
  const browser = await chromium.launch();
  let bad = 0, n = 0;
  const axeSrc = process.env.AXE_PATH ? fs.readFileSync(process.env.AXE_PATH, 'utf8') : null;
  for (const pg of PAGES) {
    for (const scheme of ['dark', 'light']) {
      const ctx = await browser.newContext({ colorScheme: scheme });
      const page = await ctx.newPage();
      await page.route(u => !u.href.startsWith(base), r => {
        const u = r.request().url();
        if (u.includes('fonts.googleapis.com')) return r.fulfill({ contentType: 'text/css', body: '' });
        return r.abort();
      });
      await page.goto(base + pg, { waitUntil: 'load' });
      await page.waitForTimeout(400);
      const info = await page.evaluate(() => {
        const q = s => document.querySelectorAll(s).length;
        // a header/footer is a banner/contentinfo landmark only when not inside sectioning content
        const top = s => [...document.querySelectorAll(s)].filter(e => !e.closest('main,article,section,aside,nav')).length;
        const levels = [...document.querySelectorAll('h1,h2,h3,h4,h5,h6')].filter(h => h.getClientRects().length).map(h => +h.tagName[1]);
        const jumps = levels.filter((l, i) => i && l > levels[i - 1] + 1);
        const navs = [...document.querySelectorAll('nav')].map(n => n.getAttribute('aria-label') || '');
        return { main: q('main'), banner: top('header'), contentinfo: top('footer'), h1: levels.filter(l => l === 1).length, jumps: jumps.length, navs };
      });
      const problems = [];
      if (info.main !== 1) problems.push('main=' + info.main);
      if (info.banner !== 1) problems.push('banner=' + info.banner);
      if (info.contentinfo !== 1) problems.push('contentinfo=' + info.contentinfo);
      if (info.h1 !== 1) problems.push('h1=' + info.h1);
      if (info.jumps) problems.push('heading level jumps=' + info.jumps);
      if (info.navs.some(l => !l)) problems.push('unlabelled nav');
      if (new Set(info.navs).size !== info.navs.length) problems.push('duplicate nav labels ' + info.navs);
      if (axeSrc) {
        await page.evaluate(axeSrc);
        const res = await page.evaluate(() => axe.run(document, { runOnly: ['wcag2a', 'wcag2aa', 'wcag21aa', 'best-practice'] }));
        for (const v of res.violations) problems.push('axe ' + v.id + ' (' + v.impact + ') x' + v.nodes.length);
      }
      n++;
      console.log((problems.length ? 'FAIL ' : 'ok   ') + pg + ' [' + scheme + '] ' + JSON.stringify(info) + (problems.length ? '\n  ' + problems.join('\n  ') : ''));
      bad += problems.length ? 1 : 0;
      await ctx.close();
    }
  }
  await browser.close(); srv.close();
  console.log((bad ? 'FAILED ' : 'PASS ') + (n - bad) + '/' + n + ' page-scheme checks' + (axeSrc ? ' (axe on)' : ' (axe off)'));
  process.exit(bad ? 1 : 0);
})();
