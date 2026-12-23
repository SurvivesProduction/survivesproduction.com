#!/usr/bin/env node
// Deterministic social asset renderer. Reads tokens from ../assets/brand.css and the mark from ../assets/logo.svg.
// Usage: node brand-rollout/build.js [outDir]   (default brand-rollout/out). Needs playwright + chromium. No network.
const fs = require('fs'), path = require('path');
const ROOT = path.resolve(__dirname, '..');
const SPECS = require('./specs.json').assets;

function tokens() {
  const css = fs.readFileSync(path.join(ROOT, 'assets/brand.css'), 'utf8');
  const m = css.match(/:root\{([^}]*)\}/); if (!m) throw new Error('no :root tokens in brand.css');
  const t = {}; for (const [, k, v] of m[1].matchAll(/--([\w-]+):([^;]+)/g)) t[k] = v.trim();
  for (const k of ['ink', 'text', 'muted', 'gold', 'blue', 'green', 'red']) if (!t[k]) throw new Error('missing token ' + k);
  return t;
}
function logoSvg() { // inline mark without the c2pa metadata block
  return fs.readFileSync(path.join(ROOT, 'assets/logo.svg'), 'utf8').replace(/<metadata>[\s\S]*?<\/metadata>/, '')
    .replace(/<svg /, '<svg class="mark" ');
}
const NAME0 = 'Survives Production', TAG = 'Websites and lead generation for small businesses';

function avail(s) { // box the lockup must fit inside, with margin
  const m = Math.round(s.h * .08);
  if (s.safe) return { x: Math.round((s.w - s.safe.w) / 2), y: Math.round((s.h - s.safe.h) / 2), w: s.safe.w, h: s.safe.h };
  if (s.avatarOverlap) { const x = s.avatarOverlap.w + 40; return { x, y: m, w: s.w - x - 40, h: s.avatarOverlap.y - 2 * m }; }
  return { x: Math.round(s.w * .04), y: m, w: Math.round(s.w * .92), h: s.h - 2 * m - Math.round(s.h * .012) };
}
function html(s, t, mark, fontB64, NAME = NAME0) {
  const lockup = !s.circle && s.kind !== 'logo';
  const base = Math.min(s.w, s.h * 2.4);
  let body = `<div class="solo">${mark}</div>`;
  if (lockup) {
    body = `<div class="stage" id="stage"><div class="mk" id="mk">${mark}</div>
      <div class="tx"><div id="name" class="name">${NAME}</div><div id="tag" class="tag">${TAG}</div></div></div>`;
  }
  return `<!doctype html><meta charset=utf-8><style>
@font-face{font-family:InterB;src:url(data:font/woff2;base64,${fontB64}) format("woff2");font-weight:100 900}
*{margin:0;box-sizing:border-box}html,body{width:${s.w}px;height:${s.h}px;overflow:hidden}
body{font-family:InterB,sans-serif;color:${t.text};position:relative;
background:radial-gradient(ellipse at 20% 0%,${t.panel} 0%,${t.ink} 70%)}
.mark{width:100%;height:100%;display:block}
.solo{position:absolute;inset:0;display:grid;place-items:center}
.solo .mark{width:${s.circle ? '100%' : '78%'};height:${s.circle ? '100%' : '78%'}}
.stage{position:absolute;display:flex;align-items:center;gap:calc(var(--fs)*.5);white-space:nowrap;width:max-content}
.name{font-size:var(--fs)}.tag{font-size:calc(var(--fs)*.42)}.mk{width:calc(var(--fs)*2.1);height:calc(var(--fs)*2.1)}
.mk{flex:none}.tx{min-width:0}
.name{font-weight:700;letter-spacing:-.04em;color:#fff;line-height:1.05}
.tag{color:${t.muted};margin-top:.5em;line-height:1.2}
.bar{position:absolute;left:0;right:0;bottom:0;height:${Math.max(4, Math.round(s.h * .012))}px;background:linear-gradient(90deg,${t.green},${t.blue},${t.gold})}
</style>${body}${lockup ? '<div class=bar></div>' : ''}`;
}

async function build(outDir, opts = {}) {
  const { chromium } = require('playwright');
  const only = opts.only; const t = tokens(), mark = logoSvg();
  const fontB64 = fs.readFileSync(path.join(ROOT, 'assets/fonts/Inter.woff2')).toString('base64');
  fs.mkdirSync(outDir, { recursive: true });
  const browser = await chromium.launch({ args: ['--font-render-hinting=none', '--disable-lcd-text', '--force-color-profile=srgb'] });
  const report = {};
  try {
    for (const s of SPECS) {
      if (only && !only.includes(s.file)) continue;
      const page = await browser.newPage({ viewport: { width: s.w, height: s.h }, deviceScaleFactor: 1 });
      await page.route('**/*', r => r.request().url().startsWith('data:') || r.request().url() === 'about:blank' ? r.continue() : r.abort());
      await page.setContent(html(s, t, mark, fontB64, opts.name || NAME0));
      await page.evaluate(() => document.fonts.ready);
      report[s.file] = await page.evaluate(([av, isLockup]) => {
        const out = { overflow: false, boxes: {}, fs: null };
        if (!isLockup) return out;
        const st = document.getElementById('stage');
        let fs = av.h / 2.3; // start from the height budget
        for (let i = 0; i < 200; i++) {
          st.style.setProperty('--fs', fs + 'px');
          const r = st.getBoundingClientRect();
          if (r.width <= av.w && r.height <= av.h) break;
          fs -= 0.5;
        }
        const r = st.getBoundingClientRect();
        st.style.left = (av.x + (av.w - r.width) / 2) + 'px'; st.style.top = (av.y + (av.h - r.height) / 2) + 'px';
        out.fs = fs;
        // measure real text extents with Range, not block widths
        for (const id of ['name', 'tag']) {
          const e = document.getElementById(id), rg = document.createRange(); rg.selectNodeContents(e);
          const b = rg.getBoundingClientRect(); out.boxes[id] = [b.left, b.top, b.right, b.bottom].map(n => Math.round(n * 100) / 100);
        }
        const sb = st.getBoundingClientRect(); out.stage = [sb.left, sb.top, sb.right, sb.bottom].map(n => Math.round(n * 100) / 100);
        const all = [...Object.values(out.boxes), out.stage];
        out.overflow = all.some(b => b[0] < 0 || b[1] < 0 || b[2] > innerWidth || b[3] > innerHeight) ||
          all.some(b => b[0] < av.x - 0.5 || b[1] < av.y - 0.5 || b[2] > av.x + av.w + 0.5 || b[3] > av.y + av.h + 0.5);
        return out;
      }, [avail(s), !s.circle && s.kind !== 'logo']);
      await page.screenshot({ path: path.join(outDir, s.file), type: 'png', omitBackground: false });
      await page.close();
    }
  } finally { await browser.close(); }
  fs.writeFileSync(path.join(outDir, 'layout-report.json'), JSON.stringify(report, null, 1) + '\n');
  return report;
}
module.exports = { avail, build, tokens, SPECS };
if (require.main === module) {
  const out = path.resolve(process.argv[2] || path.join(__dirname, 'out'));
  build(out).then(r => { console.log('built ' + Object.keys(r).length + ' assets into ' + out); }).catch(e => { console.error(e); process.exit(1); });
}
