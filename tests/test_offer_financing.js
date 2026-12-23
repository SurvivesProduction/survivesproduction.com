// Run: node tests/test_offer_financing.js   (no network, no browser)
const fs = require('fs'), path = require('path'), assert = require('assert');
const root = path.join(__dirname, '..');
const html = fs.readFileSync(path.join(root, 'offer/index.html'), 'utf8');
let n = 0;
function t(name, fn) { fn(); n++; console.log('ok - ' + name); }
const m = html.match(/<section[^>]*id="financing"[\s\S]*?<\/section>/);
const sec = m ? m[0] : '';
const visible = sec.replace(/<!--[\s\S]*?-->/g, '').replace(/<[^>]+>/g, ' ');

t('exactly one h1 on page', () => assert.strictEqual((html.match(/<h1[\s>]/g) || []).length, 1));
t('financing section exists with id', () => assert.ok(sec.length > 0));
t('section has a Financing heading', () => assert.ok(/<h2[^>]*>Financing<\/h2>/.test(sec)));
t('no "AI" word in financing copy', () => assert.ok(!/\bAI\b/.test(visible)));
t('no percent or APR numbers in financing copy', () => {
  assert.ok(!/%|percent|\bAPR\b|\d\s*pct/i.test(visible), visible);
});
t('lender not named publicly (Acorn only in comment)', () => {
  assert.ok(!/acorn/i.test(visible));
  assert.ok(/<!--[^>]*Acorn specifics: confirm with Darren/.test(sec));
});
t('no approval/rate promise wording', () => {
  assert.ok(/subject to approval/i.test(visible));
  assert.ok(!/guaranteed approval|instant approval|no credit check|pre-?approved/i.test(visible));
});
t('illustration is labelled and arithmetic is correct', () => {
  assert.ok(/Illustration, not an offer/.test(visible));
  const mm = visible.match(/\$([\d,]+) site split into (\d+) equal monthly payments would be \$([\d,]+)/);
  assert.ok(mm);
  assert.strictEqual(Number(mm[1].replace(/,/g, '')) / Number(mm[2]), Number(mm[3].replace(/,/g, '')));
});
t('public phone is (860) 634-7437', () => {
  assert.ok(sec.includes('(860) 634-7437') && sec.includes('tel:+18606347437'));
});
t('no inline script/style/handlers in section (CSP clean)', () => {
  assert.ok(!/<script|<style|\sstyle=|\son\w+=/i.test(sec));
});
t('local links on page resolve', () => {
  const re = /(?:href|src)="(\/[^"#?]*)/g; let x; const bad = [];
  while ((x = re.exec(html))) {
    let p = path.join(root, x[1]);
    if (x[1].endsWith('/')) p = path.join(p, 'index.html');
    if (!fs.existsSync(p)) bad.push(x[1]);
  }
  assert.deepStrictEqual(bad, []);
});
console.log(n + ' passed, 0 failed');
