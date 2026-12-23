// Static (no browser, no network) checks: 404 page, canonical/OG per page, no "AI" word in copy,
// region notes agree with data/offer.json. Run: node tests/meta.test.js
const fs = require('fs'), path = require('path');
const ROOT = path.resolve(__dirname, '..');
const read = f => fs.readFileSync(path.join(ROOT, f), 'utf8');
const PAGES = { 'index.html': '/', 'offer/index.html': '/offer/', 'towns/index.html': '/towns/', 'jobs/index.html': '/jobs/', '404.html': null };
let fails = 0, passes = 0;
const ok = (c, m) => { if (c) passes++; else { fails++; console.log('FAIL ' + m); } };
const visible = h => h.replace(/<script[\s\S]*?<\/script>|<style[\s\S]*?<\/style>|<!--[\s\S]*?-->|<[^>]+>/g, ' ');

// 404
const nf = read('404.html');
ok(/<meta name="robots" content="[^"]*noindex/.test(nf), '404 must be noindex');
ok(![...nf.matchAll(/(?:src|href)="([^"]*)"/g)].some(m => !/^(\/|https?:|mailto:|#)/.test(m[1])), '404 assets/links must be root-relative');
ok(/<h1>[^<]*not found/i.test(nf), '404 has a page-not-found h1');
for (const l of ['/', '/offer/', '/towns/', '/jobs/']) ok(nf.includes('href="' + l + '"'), '404 links ' + l);
ok(!/<link rel="canonical"/.test(nf), '404 must not declare a canonical');
ok(!/404\.html/.test(read('sitemap.xml')), '404 must not be in sitemap');
ok(!/Disallow:\s*\/404/.test(read('robots.txt')), '404 must stay crawlable so noindex is seen');
ok((nf.match(/<main[\s>]/g) || []).length === 1 && (nf.match(/<h1[\s>]/g) || []).length === 1, '404 one main, one h1');

// canonical + OG + twitter
for (const [f, p] of Object.entries(PAGES)) {
  const h = read(f);
  if (p === null) continue;
  const url = 'https://survivesproduction.com' + p;
  ok(h.includes('<link rel="canonical" href="' + url + '">'), f + ' canonical ' + url);
  ok(h.includes('<meta property="og:url" content="' + url + '">'), f + ' og:url');
  for (const k of ['og:title', 'og:description', 'og:image', 'og:image:alt']) ok(new RegExp('<meta property="' + k + '" content="[^"]+"').test(h), f + ' ' + k);
  ok(h.includes('<meta name="twitter:card" content="summary_large_image">'), f + ' twitter:card');
  ok(/<meta name="description" content="[^"]+"/.test(h), f + ' description');
}
ok(/<meta name="robots" content="noindex">/.test(read('jobs/index.html')), 'jobs stays noindex (not in sitemap)');
ok(!/jobs/.test(read('sitemap.xml')), 'jobs not in sitemap while noindex');

// no "AI" as a word in visible copy or meta text
for (const f of [...Object.keys(PAGES), 'privacy/index.html']) {
  const h = read(f);
  const metas = (h.match(/<meta[^>]+content="[^"]*"/g) || []).join(' ');
  const txt = visible(h) + ' ' + metas + ' ' + (h.match(/<title>[^<]*/) || [''])[0];
  ok(!/\bAI\b/.test(txt), f + ' has the word "AI" in public copy');
}

// jobs: static landmark shape
const jobs = read('jobs/index.html');
ok((jobs.match(/<main[\s>]/g) || []).length === 1, 'jobs exactly one <main>');
ok((jobs.match(/<header[\s>]/g) || []).length === 1, 'jobs exactly one <header> (no duplicate banner)');
ok((jobs.match(/<h1[\s>]/g) || []).length === 1, 'jobs exactly one h1');
for (const m of jobs.match(/<nav[^>]*>/g) || []) ok(/aria-label="[^"]+"/.test(m), 'jobs nav labelled: ' + m);

// region notes vs data/offer.json
const offer = JSON.parse(read('data/offer.json'));
const towns = visible(read('towns/index.html'));
const notes = read('towns/index.html').match(/id="region-notes"[\s\S]*?<\/section>/);
ok(!!notes, 'towns has region notes section');
if (notes) {
  const n = notes[0];
  for (const t of offer.territories) {
    const head = t.name + ': ' + t.towns.join(', ');
    ok(n.includes('<h3>' + head + '</h3>'), 'region note heading matches offer.json: ' + head);
    const sec = n.split('<h3>').find(x => x.startsWith(head)) || '';
    ok(t.status === 'taken' ? /claimed/.test(sec) : /is open/.test(sec), 'region status matches offer.json: ' + t.name);
  }
  // exact permit-history sentences (guard against drift)
  const pd = t => offer.towns[t].permitData;
  ok(pd('Brooklyn') && pd('Plainfield') && !pd('Canterbury'), 'East permit facts');
  ok(pd('Putnam') && !pd('Thompson') && !pd('Pomfret'), 'North permit facts');
  ok(!['Windham', 'Hampton', 'Chaplin', 'Scotland'].some(pd), 'West permit facts');
  ok(['Killingly', 'Woodstock', 'Ashford'].every(pd), 'Taken permit facts');
}
console.log((fails ? 'FAILED ' : 'PASS ') + passes + ' passed, ' + fails + ' failed');
process.exit(fails ? 1 : 0);
