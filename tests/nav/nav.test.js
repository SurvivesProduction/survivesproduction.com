// Browser matrix for the shared header + light/dark themes. Local static server, every external host faked, no real network.
// Needs Playwright + Chromium and the axe-core package:  NODE_PATH=<dir with playwright and axe-core> node tests/nav/nav.test.js
// Env: ONLY=offer,jobs (page filter)  AXE=0 (skip axe)  MEASURE=1 (only measure the one-row breakpoint, forcing desktop mode)
const http = require('http'), fs = require('fs'), path = require('path');
const { chromium } = require('playwright');
const ROOT = path.resolve(__dirname, '..', '..');
const PAGES = { index: '/', calm: '/calm.html', offer: '/offer/', jobs: '/jobs/', towns: '/towns/', privacy: '/privacy/', leads: '/leads.html' };
const WIDTHS = [360, 390, 768, 1024, 1280, 1440], AXE_WIDTHS = [390, 1280], THEMES = ['dark', 'light'];
const TYPES = { '.html': 'text/html', '.js': 'text/javascript', '.css': 'text/css', '.json': 'application/json', '.webp': 'image/webp', '.png': 'image/png', '.svg': 'image/svg+xml', '.woff2': 'font/woff2', '.mp4': 'video/mp4' };
const NAV_H = 64;
let axeSrc = null;
if (process.env.AXE !== '0') axeSrc = fs.readFileSync(require.resolve('axe-core/axe.min.js'), 'utf8');
const only = (process.env.ONLY || '').split(',').filter(Boolean);

const srv = http.createServer((q, r) => {
  let p = decodeURIComponent(q.url.split('?')[0]); if (p.endsWith('/')) p += 'index.html';
  if (p === '/__axe.js' && axeSrc) { r.writeHead(200, { 'content-type': 'text/javascript' }); return r.end(axeSrc); }   // test-only, served from the same origin so the page CSP stays untouched
  const f = path.join(ROOT, p);
  if (!f.startsWith(ROOT) || !fs.existsSync(f) || fs.statSync(f).isDirectory()) { r.writeHead(404); return r.end(); }
  r.writeHead(200, { 'content-type': TYPES[path.extname(f)] || 'application/octet-stream' }); r.end(fs.readFileSync(f));
});

const results = { checks: 0, fails: [], axe: [], heights: new Set() };
const ok = (cond, msg) => { results.checks++; if (!cond) { results.fails.push(msg); console.log('  FAIL ' + msg); } };

async function open(browser, base, name, w, theme) {
  const ctx = await browser.newContext({ viewport: { width: w, height: 800 } });
  await ctx.addInitScript(t => { try { localStorage.setItem('sp-theme', t); } catch (e) {} }, theme);
  const page = await ctx.newPage();
  const log = { csp: [], failed: [], beacon: 0 };
  if (name === 'leads') {   // leads.html is a redirect stub (meta refresh + script to /jobs/); hold it in place so its own header can be tested
    await page.route(base + '/jobs/**', r => r.fulfill({ status: 204 }));   // 204 keeps the current document
    await page.route(base + '/assets/leads-redirect.js', r => r.fulfill({ contentType: 'text/javascript', body: '' }));
  }
  await page.route(u => !u.href.startsWith(base), r => {
    const u = r.request().url();
    if (u.includes('fonts.googleapis.com')) return r.fulfill({ contentType: 'text/css', body: '' });
    if (u.includes('cloudflareinsights.com')) { log.beacon++; return r.abort(); }
    log.failed.push('external ' + u); return r.abort();
  });
  page.on('console', m => { if (/content security policy/i.test(m.text())) log.csp.push(m.text()); });
  page.on('pageerror', e => log.csp.push('pageerror ' + e.message));
  page.on('requestfailed', r => { const u = r.url(); if (u.startsWith(base) && !(name === 'leads' && u === base + '/jobs/')) log.failed.push(u + ' ' + (r.failure() || {}).errorText); });
  page.on('response', r => { if (r.url().startsWith(base) && r.status() >= 400 && r.status() !== 204) log.failed.push(r.status() + ' ' + r.url()); });
  await page.goto(base + PAGES[name], { waitUntil: 'load' });
  await page.evaluate(() => document.fonts.ready);
  await page.waitForTimeout(350);
  return { ctx, page, log };
}

const rowInfo = () => {
  const h = document.getElementById('sp-header');
  const vis = e => e && e.offsetParent !== null || (e && getComputedStyle(e).position === 'fixed');
  const wide = getComputedStyle(h.querySelector('.menu-btn')).display === 'none';
  const sel = wide ? '.brand,.sp-nav>a,.sp-nav .grp a,.sp-nav .theme-toggle,.talk-bar' : '.brand,.talk-bar,.menu-btn';
  const items = [...h.querySelectorAll(sel)].filter(vis);
  const mids = items.map(e => { const r = e.getBoundingClientRect(); return r.top + r.height / 2; });
  const rects = items.map(e => e.getBoundingClientRect());
  const overlap = rects.some((a, i) => rects.some((b, j) => j > i && a.left < b.right - 0.5 && b.left < a.right - 0.5 && a.top < b.bottom && b.top < a.bottom));
  return { wide, n: items.length, spread: Math.max(...mids) - Math.min(...mids), overlap,
    h: h.getBoundingClientRect().height, sw: document.documentElement.scrollWidth, iw: innerWidth,
    right: Math.max(...rects.map(r => r.right)), brandText: (() => { const b = h.querySelector('.brand-text').getBoundingClientRect(); return b.width > 20 && b.height > 10; })(), bodyLight: document.body.classList.contains('light') };
};

async function menuChecks(page, tag, theme) {
  const btn = page.locator('.menu-btn'), header = page.locator('#sp-header');
  const state = () => page.evaluate(() => ({ exp: document.querySelector('.menu-btn').getAttribute('aria-expanded'), lock: document.body.classList.contains('nav-open'),
    ov: getComputedStyle(document.body).overflow, open: document.getElementById('sp-header').classList.contains('is-open'),
    panelVis: getComputedStyle(document.getElementById('sp-nav')).display !== 'none', cw: document.documentElement.clientWidth,
    inPanel: document.getElementById('sp-nav').contains(document.activeElement), onBtn: document.activeElement === document.querySelector('.menu-btn') }));
  let s = await state();
  ok(s.exp === 'false' && !s.lock && !s.panelVis, tag + ' menu closed at start');
  const cw0 = s.cw;
  await btn.focus(); await page.keyboard.press('Enter'); s = await state();
  ok(s.exp === 'true' && s.lock && s.ov === 'hidden' && s.panelVis && s.open, tag + ' Enter opens (aria-expanded true, body lock)');
  ok(s.cw === cw0, tag + ' no layout shift when the page is locked (' + cw0 + ' -> ' + s.cw + ')');
  ok(s.inPanel, tag + ' focus moves into the panel');
  // panel content order
  const labels = await page.$$eval('#sp-nav a, #sp-nav button', els => els.filter(e => e.offsetParent).map(e => e.textContent.trim()));
  ok(JSON.stringify(labels) === JSON.stringify(['Services', 'How it works', 'Work', 'Crew offer', 'Job board', 'Town data', 'YouTube ↗', theme === 'light' ? 'Dark mode' : 'Light mode', 'Inquire']), tag + ' panel items ' + labels.join('|'));
  // Tab trap: 14 tabs and 14 shift-tabs never leave panel+button
  let leaked = 0;
  for (let i = 0; i < 14; i++) { await page.keyboard.press('Tab'); const t = await state(); if (!t.inPanel && !t.onBtn) leaked++; }
  for (let i = 0; i < 14; i++) { await page.keyboard.press('Shift+Tab'); const t = await state(); if (!t.inPanel && !t.onBtn) leaked++; }
  ok(leaked === 0, tag + ' focus trap (' + leaked + ' escapes)');
  await page.keyboard.press('Escape'); s = await state();
  ok(s.exp === 'false' && !s.lock && s.ov !== 'hidden' && !s.panelVis && s.onBtn, tag + ' Esc closes, returns focus to the button, unlocks scroll');
  await page.keyboard.press('Space'); s = await state();
  ok(s.exp === 'true' && s.lock, tag + ' Space opens');
  await page.mouse.click(cw0 / 2, 780); s = await state();   // scrim, below the panel
  ok(s.exp === 'false' && !s.lock, tag + ' click outside closes');
  await btn.click(); s = await state(); ok(s.exp === 'true', tag + ' click opens');
  await btn.click(); s = await state(); ok(s.exp === 'false' && !s.lock, tag + ' button click closes');
  // header height while open
  await btn.click();
  const hh = await header.evaluate(e => e.getBoundingClientRect().height); ok(hh === NAV_H, tag + ' header height while open ' + hh);
  // theme toggle from the panel
  const before = await page.evaluate(() => document.body.classList.contains('light'));
  await page.click('#sp-nav .theme-toggle');
  const after = await page.evaluate(() => ({ l: document.body.classList.contains('light'), k: localStorage.getItem('sp-theme'), open: document.getElementById('sp-header').classList.contains('is-open') }));
  ok(after.l === !before && after.k === (before ? 'dark' : 'light') && after.open, tag + ' theme toggle in panel flips and persists, panel stays open');
  await page.click('#sp-nav .theme-toggle');
  await page.keyboard.press('Escape');
}

async function main() {
  await new Promise(r => srv.listen(0, '127.0.0.1', r));
  const base = 'http://127.0.0.1:' + srv.address().port;
  const browser = await chromium.launch();
  for (const name of Object.keys(PAGES)) {
    if (only.length && !only.includes(name)) continue;
    for (const theme of THEMES) for (const w of WIDTHS) {
      const tag = `[${name} ${theme} ${w}]`;
      const { ctx, page, log } = await open(browser, base, name, w, theme);
      const r = await page.evaluate(rowInfo);
      results.heights.add(r.h);
      ok(r.h === NAV_H, tag + ' header height ' + r.h);
      ok(r.sw <= r.iw, tag + ' horizontal overflow scrollWidth ' + r.sw + ' > ' + r.iw);
      ok(r.spread <= 2 && !r.overlap && r.right <= r.iw, tag + ` header items on one row (spread ${r.spread.toFixed(1)}, overlap ${r.overlap}, right ${r.right.toFixed(0)}/${r.iw})`);
      ok(r.wide === (w >= 1080), tag + ' mode ' + (r.wide ? 'full nav' : 'hamburger'));
      ok(r.brandText, tag + ' brand name visible next to the logo');
      ok(r.bodyLight === (theme === 'light'), tag + ' theme class');
      if (!r.wide) await menuChecks(page, tag, theme);
      else {
        const cur = await page.$$eval('#sp-nav a[aria-current=page]', a => a.length);
        ok(cur === ({ offer: 1, jobs: 1, towns: 1 }[name] || 0), tag + ' aria-current count ' + cur);
        const hidden = await page.evaluate(() => getComputedStyle(document.querySelector('.menu-btn')).display === 'none' && getComputedStyle(document.querySelector('.talk-panel')).display === 'none');
        ok(hidden, tag + ' hamburger and panel Inquire hidden on desktop');
      }
      if (w === 1280) {   // desktop theme toggle
        const before = await page.evaluate(() => document.body.classList.contains('light'));
        await page.click('.sp-nav .theme-toggle');
        const a = await page.evaluate(() => [document.body.classList.contains('light'), localStorage.getItem('sp-theme'), document.documentElement.getAttribute('data-theme')]);
        ok(a[0] === !before && a[1] === (before ? 'dark' : 'light') && a[2] === a[1], tag + ' desktop toggle ' + JSON.stringify(a));
        await page.click('.sp-nav .theme-toggle');
      }
      ok(log.csp.length === 0, tag + ' CSP/page errors: ' + log.csp.slice(0, 2).join(' | '));
      ok(log.failed.length === 0, tag + ' failed requests: ' + log.failed.slice(0, 3).join(' | '));
      if (axeSrc && AXE_WIDTHS.includes(w)) {   // after the CSP check: axe itself fetches cross-origin stylesheets, which the page CSP blocks
        await page.addScriptTag({ url: base + '/__axe.js' });
        const res = await page.evaluate(() => axe.run(document, { resultTypes: ['violations'] }));
        const bad = res.violations.filter(v => v.impact === 'critical' || v.impact === 'serious' || v.id === 'color-contrast');
        results.axe.push({ tag, violations: res.violations.length, bad: bad.length });
        bad.forEach(v => ok(false, tag + ` axe ${v.id} (${v.impact}) x${v.nodes.length}: ` + v.nodes.slice(0, 3).map(n => n.target.join(' ') + ' ' + ((n.any[0] || {}).message || '').slice(0, 90)).join(' || ')));
        res.violations.filter(v => !bad.includes(v)).forEach(v => console.log('  note ' + tag + ' axe ' + v.id + ' (' + v.impact + ') x' + v.nodes.length));
      }
      await ctx.close();
    }
    console.log('done ' + name + ' (checks so far ' + results.checks + ', fails ' + results.fails.length + ')');
  }
  await browser.close(); srv.close();
  console.log('\nheader heights seen: ' + [...results.heights].join(','));
  console.log('axe runs: ' + results.axe.length + ', runs with critical/serious/contrast violations: ' + results.axe.filter(a => a.bad).length + ', total violations of any impact: ' + results.axe.reduce((s, a) => s + a.violations, 0));
  console.log(results.checks + ' checks, ' + results.fails.length + ' failures');
  process.exit(results.fails.length ? 1 : 0);
}
main().catch(e => { console.error(e); process.exit(2); });
