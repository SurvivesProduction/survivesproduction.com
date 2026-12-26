
'use strict';
// Every filter-state field that is a `Set` in memory (vs. a plain array
// once serialized through JSON, which has no `Set` type) -- named
// explicitly rather than type-sniffed, so `decodeState` knows exactly
// which array fields to rehydrate back into `Set`s. Keep in sync with
// `filters.js`'s `DEFAULT_FILTER_STATE` whenever a new Set-valued filter
// is added (`sidingMaterials`/`roofCoverMaterials` added 2026-10-29
// alongside those two filters).
const SET_FIELDS = ['towns', 'sidingMaterials', 'roofCoverMaterials'];
function toSerializable(state) {
  const serializable = Object.assign({}, state);
  for (const field of SET_FIELDS) {
    serializable[field] = state[field] ? Array.from(state[field]).sort() : null;
  }
  return serializable;
}
function encodeState(state) {
  const json = JSON.stringify(toSerializable(state));
  return base64UrlEncode(json);
}
// The URL hash is attacker-controlled (a shared link). Only known fields with the right type survive; everything
// else is dropped, so a crafted hash cannot put markup into the templates that render weights and filters.
const NUM_OR_NULL_FIELDS = ['yearBuiltMin', 'yearBuiltMax', 'canopyMin', 'canopyMax', 'jobSizePctMin', 'jobSizePctMax'];
const BOOL_FIELDS = ['requireRealPermitHistory', 'showStateOnly'];
const WEIGHT_KEYS = ['property', 'canopy', 'siding', 'storm', 'jobSize', 'saleRecency'];
function isNum(x) { return typeof x === 'number' && Number.isFinite(x); }
function sanitizeDecoded(parsed) {
  if (!parsed || typeof parsed !== 'object' || Array.isArray(parsed)) return null;
  const out = {};
  for (const f of SET_FIELDS) {
    const v = parsed[f];
    if (Array.isArray(v)) out[f] = new Set(v.filter((x) => typeof x === 'string' && x.length <= 80).slice(0, 200));
    else if (v === null) out[f] = null;
  }
  for (const f of NUM_OR_NULL_FIELDS) {
    if (isNum(parsed[f]) || parsed[f] === null) out[f] = parsed[f];
  }
  for (const f of BOOL_FIELDS) {
    if (typeof parsed[f] === 'boolean') out[f] = parsed[f];
  }
  if (parsed.weights && typeof parsed.weights === 'object' && !Array.isArray(parsed.weights)) {
    const w = {};
    for (const k of WEIGHT_KEYS) {
      if (isNum(parsed.weights[k])) w[k] = Math.min(1, Math.max(0, parsed.weights[k]));
    }
    out.weights = w;
  }
  if (typeof parsed.activePreset === 'string' && /^[A-Za-z0-9_]{1,40}$/.test(parsed.activePreset)) out.activePreset = parsed.activePreset;
  else if (parsed.activePreset === null) out.activePreset = null;
  if (Number.isInteger(parsed.topN) && parsed.topN >= 1 && parsed.topN <= 500) out.topN = parsed.topN;
  return out;
}
function decodeState(hash) {
  try {
    if (typeof hash !== 'string' || hash.length > 4000) return null;
    return sanitizeDecoded(JSON.parse(base64UrlDecode(hash)));
  } catch (err) {
    return null;
  }
}
function base64UrlEncode(str) {
  const base64 =
    typeof Buffer !== 'undefined'
      ? Buffer.from(str, 'utf-8').toString('base64')
      : btoa(unescape(encodeURIComponent(str)));
  return base64.replace(/\+/g, '-').replace(/\//g, '_').replace(/=+$/, '');
}
function base64UrlDecode(encoded) {
  let base64 = encoded.replace(/-/g, '+').replace(/_/g, '/');
  while (base64.length % 4) base64 += '=';
  return typeof Buffer !== 'undefined'
    ? Buffer.from(base64, 'base64').toString('utf-8')
    : decodeURIComponent(escape(atob(base64)));
}
function settingsToClipboardJson(state) {
  return JSON.stringify(toSerializable(state), null, 2);
}
if (typeof module !== 'undefined') {
  module.exports = { encodeState, decodeState, settingsToClipboardJson };
}
