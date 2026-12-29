// The public job board must not promise addresses to anyone (lane 2B piece 2: from Jan 1, 2027,
// no scored addresses to a client, paid or free, unless registered or answered in writing).
// Plain file read, no browser, no packages.  Usage: node tests/security/jobs_no_address_promise.test.js
const assert = require('assert'), fs = require('fs'), path = require('path');
const ROOT = path.resolve(__dirname, '..', '..');
const read = (f) => fs.readFileSync(path.join(ROOT, f), 'utf8');
let n = 0; const t = (name, fn) => { fn(); n++; console.log('ok  ' + name); };

const FILES = ['jobs/index.html', 'leads.html', 'assets/jobs-app.js', 'assets/jobs-data.js', 'assets/jobs-filters.js', 'assets/jobs-presets.js'];
const PROMISES = [/unlock when we work together/i, /addresses? (?:\+ record card )?unlocks?/i];

for (const f of FILES) {
  t(f + ': no "addresses unlock" promise', () => {
    const s = read(f);
    for (const re of PROMISES) assert.ok(!re.test(s), f + ' still matches ' + re);
  });
}

t('jobs-data.js tagline says addresses stay with us', () => {
  global.window = {}; const src = read('assets/jobs-data.js');
  const DATA = new Function(src + '; return LEAD_BOARD_DATA;')();
  assert.strictEqual(DATA.metadata.tagline, 'Addresses stay with us. We mail for you; you get the homeowners who reply.');
});

t('row link fallback says the address stays with us', () => {
  assert.ok(read('assets/jobs-app.js').includes('<span class="verify-link verify-link-none">Address and record card stay with us.</span>'));
});

console.log(n + ' checks passed');
