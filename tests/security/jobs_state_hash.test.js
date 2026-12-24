// A crafted URL hash must not smuggle markup or wrong types into the job board state.
// Usage: node tests/security/jobs_state_hash.test.js
const assert = require('assert');
const { encodeState, decodeState } = require('../../assets/jobs-state.js');
const enc = (o) => Buffer.from(JSON.stringify(o), 'utf-8').toString('base64').replace(/\+/g, '-').replace(/\//g, '_').replace(/=+$/, '');
let n = 0; const t = (name, fn) => { fn(); n++; console.log('ok  ' + name); };

t('round trip of a normal state', () => {
  const s = { towns: new Set(['Norwich']), sidingMaterials: null, roofCoverMaterials: null, yearBuiltMin: 1900, showStateOnly: true,
    weights: { property: 0.5, canopy: 0.2, siding: 0.1, storm: 0.1, jobSize: 0.1 }, activePreset: 'default_weights', topN: 20 };
  const d = decodeState(encodeState(s));
  assert.deepStrictEqual([...d.towns], ['Norwich']); assert.strictEqual(d.yearBuiltMin, 1900);
  assert.strictEqual(d.weights.property, 0.5); assert.strictEqual(d.topN, 20); assert.strictEqual(d.showStateOnly, true);
});
t('markup in a weight value is dropped', () => {
  const d = decodeState(enc({ weights: { property: '1" autofocus onfocus="alert(1)', canopy: '<img src=x onerror=alert(1)>', siding: 0.3 } }));
  assert.deepStrictEqual(d.weights, { siding: 0.3 });
});
t('unknown fields and prototype keys are dropped', () => {
  const d = decodeState('{"__proto__":{"x":1}}'.length ? enc(JSON.parse('{"__proto__":{"polluted":1},"evil":"<script>","weights":{"__proto__":1}}')) : '');
  assert.strictEqual(d.evil, undefined); assert.strictEqual({}.polluted, undefined); assert.deepStrictEqual(d.weights, {});
});
t('weights are clamped to 0..1, non-finite dropped', () => {
  const d = decodeState(enc({ weights: { property: 99, canopy: -5, siding: null } }));
  assert.deepStrictEqual(d.weights, { property: 1, canopy: 0 });
});
t('town set keeps only short strings', () => {
  const d = decodeState(enc({ towns: ['A', 5, { a: 1 }, 'x'.repeat(500)] }));
  assert.deepStrictEqual([...d.towns], ['A']);
});
t('bad preset, topN, booleans, ranges', () => {
  const d = decodeState(enc({ activePreset: '"><script>', topN: 1e9, showStateOnly: 'yes', yearBuiltMin: '1900' }));
  assert.strictEqual(d.activePreset, undefined); assert.strictEqual(d.topN, undefined);
  assert.strictEqual(d.showStateOnly, undefined); assert.strictEqual(d.yearBuiltMin, undefined);
});
t('non-object JSON, arrays, garbage, oversized hash return null', () => {
  for (const x of [enc(5), enc([1]), enc('str'), 'not-base64!!', '', 'A'.repeat(5000)]) assert.strictEqual(decodeState(x), null);
});
console.log(n + ' tests passed');
