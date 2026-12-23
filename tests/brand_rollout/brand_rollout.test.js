// Run: node --test tests/brand_rollout/   (needs playwright + chromium; no network, nothing is posted)
const test = require('node:test'), assert = require('node:assert');
const fs = require('fs'), os = require('os'), path = require('path'), crypto = require('crypto');
const { build, tokens, SPECS } = require('../../brand-rollout/build.js');
const COMMITTED = path.resolve(__dirname, '../../brand-rollout/out');
const tmp = () => fs.mkdtempSync(path.join(os.tmpdir(), 'brand-'));
const sha = f => crypto.createHash('sha256').update(fs.readFileSync(f)).digest('hex');
const dims = f => { const b = fs.readFileSync(f); assert.equal(b.toString('latin1', 1, 4), 'PNG'); return [b.readUInt32BE(16), b.readUInt32BE(20)]; };
let A, rep;
test.before(async () => { A = tmp(); rep = await build(A); });

test('kit tokens come from assets/brand.css', () => {
  const t = tokens(); assert.equal(t.ink, '#0a1424'); assert.equal(t.green, '#3ddc84'); assert.equal(t.gold, '#ffbc78');
});
test('eight assets, one per platform role, every size marked unverified', () => {
  assert.equal(SPECS.length, 8);
  assert.deepEqual([...new Set(SPECS.map(s => s.platform))].sort(), ['Facebook', 'LinkedIn', 'X', 'YouTube']);
  for (const s of SPECS) assert.match(s.source, /unverified, check first/, s.file);
});
test('pixel dimensions match the spec', () => {
  for (const s of SPECS) assert.deepEqual(dims(path.join(A, s.file)), [s.w, s.h], s.file);
});
test('file sizes are under each platform limit and non-trivial', () => {
  for (const s of SPECS) { const n = fs.statSync(path.join(A, s.file)).size; assert.ok(n < s.maxBytes && n > 5000, `${s.file} ${n}`); }
});
test('no text overflow: text and lockup stay inside canvas and safe area', () => {
  for (const s of SPECS) assert.equal(rep[s.file].overflow, false, s.file);
  assert.ok(Object.keys(rep).filter(f => rep[f].fs).length >= 4); // lockup assets were measured, not skipped
});
test('regression: a long name shrinks to fit instead of overflowing', async () => {
  const d = tmp(), f = ['x-header.png'];
  const r = await build(d, { only: f, name: 'Survives Production Websites And Lead Generation Studio' });
  assert.equal(r[f[0]].overflow, false);
  assert.ok(r[f[0]].fs < rep[f[0]].fs, 'font must shrink for a longer name');
});
test('deterministic: a second build is byte-identical', async () => {
  const B = tmp(); await build(B);
  for (const s of SPECS) assert.equal(sha(path.join(A, s.file)), sha(path.join(B, s.file)), s.file);
});
test('committed out/ files exist with the spec dimensions', () => {
  for (const s of SPECS) { const c = path.join(COMMITTED, s.file); assert.ok(fs.existsSync(c), 'missing ' + s.file); assert.deepEqual(dims(c), [s.w, s.h]); }
});
test('every doc filename exists and the checklist names every asset', () => {
  const doc = fs.readFileSync(path.resolve(__dirname, '../../brand-rollout/UPLOAD-CHECKLIST.md'), 'utf8');
  for (const s of SPECS) assert.ok(doc.includes('`' + s.file + '`'), s.file);
  assert.match(doc, /unverified, check first/);
});
