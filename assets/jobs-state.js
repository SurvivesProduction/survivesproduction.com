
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
function decodeState(hash) {
  try {
    const json = base64UrlDecode(hash);
    const parsed = JSON.parse(json);
    for (const field of SET_FIELDS) {
      if (parsed[field]) {
        parsed[field] = new Set(parsed[field]);
      }
    }
    return parsed;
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
