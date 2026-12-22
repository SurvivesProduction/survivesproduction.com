// Job board sliders: same states and same re-ranking as a reference checkout (the pre-change branch).
// Usage: BASE_URL=http://localhost:8766 NEW_URL=http://localhost:8765 NODE_PATH=... node tests/nav/jobs_sliders.test.js
// Both URLs are plain local static servers (python3 -m http.server) of two checkouts; no external network.
const { chromium } = require('playwright');
const BASE = process.env.BASE_URL, NEW = process.env.NEW_URL;
if (!BASE || !NEW) { console.error('set BASE_URL and NEW_URL'); process.exit(2); }
async function snap(browser, url, w) {
  const ctx = await browser.newContext({ viewport: { width: w, height: 900 } });
  const page = await ctx.newPage(); const origin = new URL(url).origin;
  await page.route(u => !u.href.startsWith(origin), r => r.href && r.request().url().includes('fonts.googleapis.com') ? r.fulfill({ contentType: 'text/css', body: '' }) : r.abort());
  await page.goto(url + '/jobs/', { waitUntil: 'load' }); await page.waitForSelector('#results-list > li', { timeout: 15000 });
  const read = () => page.evaluate(() => ({
    sliders: [...document.querySelectorAll('input[type=range]')].map(s => [s.id, s.min, s.max, s.step, s.value, s.disabled]),
    labels: [...document.querySelectorAll('#weight-sliders .control')].map(c => c.textContent.replace(/\s+/g, ' ').trim()),
    count: (document.getElementById('result-count') || {}).textContent,
    rows: [...document.querySelectorAll('#results-list > li')].slice(0, 12).map(r => r.textContent.replace(/\s+/g, ' ').trim().slice(0, 140)) }));
  const initial = await read();
  const vals = { 'w-property': 0.9, 'w-canopy': 0.1, 'w-siding': 0.55, 'w-jobsize': 0.3 };
  for (const [id, v] of Object.entries(vals)) {
    await page.$eval('#' + id, (el, v) => { el.value = v; el.dispatchEvent(new Event('input', { bubbles: true })); el.dispatchEvent(new Event('change', { bubbles: true })); }, v);
  }
  await page.waitForTimeout(400);
  const moved = await read();
  await ctx.close(); return { initial, moved };
}
(async () => {
  const b = await chromium.launch(); let bad = 0, n = 0;
  for (const w of [1280, 390]) {
    const a = await snap(b, BASE, w), c = await snap(b, NEW, w);
    for (const k of ['initial', 'moved']) {
      n++; const same = JSON.stringify(a[k]) === JSON.stringify(c[k]);
      console.log((same ? 'same ' : 'DIFF ') + `width ${w} ${k}: ${a[k].sliders.length} sliders, ${a[k].rows.length} result rows`);
      if (!same) { bad++; console.log(JSON.stringify(a[k]).slice(0, 400)); console.log(JSON.stringify(c[k]).slice(0, 400)); }
    }
    const changed = JSON.stringify(a.initial.rows) !== JSON.stringify(a.moved.rows) || JSON.stringify(a.initial.sliders) !== JSON.stringify(a.moved.sliders);
    n++; if (!changed) { bad++; console.log('FAIL: moving sliders changed nothing (test is not exercising them)'); }
    else console.log(`width ${w}: moving the sliders changes values/rows (so the comparison is meaningful)`);
  }
  await b.close(); console.log(n + ' comparisons, ' + bad + ' differences'); process.exit(bad ? 1 : 0);
})();
