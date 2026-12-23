# Removing inline code from the CSP (backlog: "Remove unsafe-inline from the CSP")

Measured on branch base `b8a8c79` (origin/cloud/base-1221) on 2026-12-23, and cross-checked against `origin/main` at `d4e5eff`.
Every number below came from a command listed here. Reproduce with `python3 tools/csp_check.py` (add `--json` for a machine-readable list).

## Headline

- No page and no CSP meta contains `'unsafe-inline'` today (`grep -rn "unsafe-inline" --exclude-dir=.git .` matches only the guard text in `tests/headers/check_headers.py`).
- Inline JavaScript: **0** `<script>` blocks, **0** `on*=` handlers, **0** `javascript:` URLs. All 31 script tags are `src=` tags.
- What still needs hashes in the CSP is **style only**: 3 `<style>` blocks and 12 `style=""` attributes. They are why `style-src-elem` carries hashes and `style-src-attr` carries `'unsafe-hashes'`.
- Live check (unverified beyond this one fetch): `curl -s https://survivesproduction.com/` served a CSP with `style-src-attr 'none'` and no style hashes, which matches the current `origin/main` home page, not this base.

## Part 1: inventory (base b8a8c79)

Commands: `grep -n '<script' <page>` (all hits have `src=`), `grep -n '<style' <page>`, `grep -no ' style="[^"]*"' <page>`, `grep -noiE '\son[a-z]+\s*=' <page>`, `grep -n 'javascript:' <page>`.

| page | script tags (all `src=`) | inline scripts | on-handlers | `<style>` blocks | `style=""` attrs |
|---|---|---|---|---|---|
| index.html | 4 | 0 | 0 | 1 (line 29) | 1 (line 262, `margin:0`) |
| leads.html | 1 | 0 | 0 | 0 | 1 (line 17, body font/padding) |
| jobs/index.html | 10 | 0 | 0 | 1 (line 18) | 8 (lines 167, 172, 190, 198, 202, 205, 214, 217) |
| offer/index.html | 6 | 0 | 0 | 0 | 0 |
| privacy/index.html | 4 | 0 | 0 | 1 (line 18) | 2 (lines 25, 26) |
| towns/index.html | 6 | 0 | 0 | 0 | 0 |
| **total** | **31** | **0** | **0** | **3** | **12** |

Header files: the repo has no header-config file (`find` for `_headers`, `vercel.json`, `netlify.toml`, `.htaccess`, `*.conf` found none); the policy is a `<meta http-equiv>` tag written by `tools/csp_build.py`. Shared header/footer markup is copied into each page (README), so any change to it belongs to the nav crew.

JavaScript that touches styles (`grep -n "style" assets/*.js`): only CSSOM writes (`el.style.display`, `el.style.flexGrow`, `n.style.width`). CSSOM writes are not blocked by CSP, so they stay. No JS builds `style="..."` strings or `<style>` elements (grep found none).

`origin/main` (d4e5eff), same tool: 12 pages, 0 script/handler violations, 2 `<style>` blocks and 10 style attributes (jobs: 1 + 8; privacy: 1 + 2). The home page there no longer has inline style.

## Part 2: the checker

`tools/csp_check.py` (stdlib). Fails (exit 1) on inline `<script>` (JSON data blocks are noted, not failed), any `on*` attribute, `javascript:` URLs, a missing CSP meta, and `'unsafe-inline'`/`'unsafe-eval'` reaching script-src (with default-src fallback). Style blocks, style attributes and `'unsafe-inline'` reaching style directives are reported separately and do not fail; `--strict-style` makes them fail (use it once the style work below lands).
Tests: `python3 -m unittest tests/csp/test_csp_check.py`.

## Part 3: scripts, move or hash

| item | verdict |
|---|---|
| inline scripts | None left. They were already moved to `assets/*.js` (theme-init, leads-redirect, index-offer-claim, jobs-*). Nothing to move, nothing to hash. Nothing was moved in this change. |
| Cloudflare beacon (index, jobs, offer, privacy, towns) | External `src` on `static.cloudflareinsights.com`, already allowed. Unverified, check first: if Web Analytics auto-injection is on at the edge, check on the live page that nothing inline gets added. |

Style items, not applied here (this task covers scripts only). Each can move to a CSS file with no hash needed:

| where | what | proposal |
|---|---|---|
| index.html:29 | `<style>` block | move to `assets/*.css` |
| index.html:262 | `margin:0` | class |
| leads.html:17 | font-family, padding on body | class in a small linked CSS file (page is a redirect stub) |
| jobs/index.html:18 | `<style>` block | move to `assets/jobs.css` |
| jobs/index.html:167,172,190,198,202,205,214,217 | 8 attributes; `margin-top:16px` appears 5 times | 4 to 5 utility classes |
| privacy/index.html:18 | `<style>` block | move to a CSS file |
| privacy/index.html:25,26 | padding-block, max-width | classes |

Left alone because the nav/header is owned by another crew: the shared header/footer markup copied into all pages and `tools/build_header.py` (on main). None of the 15 style items above is inside that markup, as far as the line numbers show (unverified for the header's own classes on main, check first).

## Part 4: proposed CSP and rollout

Target (one line):

```
default-src 'self'; script-src 'self' https://static.cloudflareinsights.com; style-src 'self' https://fonts.googleapis.com; font-src 'self' https://fonts.gstatic.com; media-src 'self'; img-src 'self' data:; connect-src 'self' https://cloudflareinsights.com; object-src 'none'; base-uri 'self'; form-action 'self'
```

No hashes, no `'unsafe-inline'`, no `'unsafe-hashes'`. `fonts.googleapis.com` stays because index, jobs, offer, privacy and towns still link the Archivo/JetBrains stylesheet (verified by grep on this base).

Evidence: I loaded all 6 pages in headless Chromium (external hosts faked) with that exact policy swapped in. Violations: index 2, jobs 9, privacy 3, offer 0, towns 0 (leads redirects to jobs, so it repeats 9). That is exactly the 3 style blocks + 12 attributes above, and nothing else, so no script, font, image or fetch breaks. This ran from a scratch script, not a committed test.

Rollout order:
1. Land `tools/csp_check.py` and its tests (no behaviour change).
2. Move the 12 style attributes into CSS classes. Re-run `python3 tools/csp_build.py`; it then emits `style-src-attr 'none'` by itself (drops `'unsafe-hashes'`). Gate: `python3 tools/csp_check.py` and `NODE_PATH=$(npm root -g) node tests/csp.test.js`.
3. Move the 3 `<style>` blocks to linked CSS files. Re-run csp_build; `style-src-elem` loses its hashes.
4. Change `tools/csp_build.py` to emit the single `style-src` form above and the check/tests to use `--strict-style`. That file is shared (nav and other crews edit it), so Noah should order it after their merges.
5. After deploy, run `curl -s https://survivesproduction.com/<page> | grep -io 'content-security-policy[^>]*'` on all pages. A page missing the tag has no CSP.
6. Separate follow-up, not solved by this work: a meta CSP ignores `frame-ancestors`, `report-uri` and `sandbox`. See `docs/headers-host-level.md`.

Why this order: attributes first because `'unsafe-hashes'` is the weakest piece in the current policy; blocks second because their hashes are exact-match and break on any edit.
