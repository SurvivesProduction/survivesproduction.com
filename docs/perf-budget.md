# Performance budget

Measured 2026-12-23 from branch `cloud/base-1221` (commit 9e0660a). Tool: `tools/perf_budget.py`. Budget: `tests/perf/budget.json`. Tests: `tests/perf/test_perf_budget.py`.

## Using it

```
python3 tools/perf_budget.py measure         # numbers per page, largest files first
python3 tools/perf_budget.py check           # exit 1 if any page is over budget
python3 tools/perf_budget.py update          # rewrite the budget from the current tree (do this on purpose, in its own commit)
python3 -m unittest tests/perf/test_perf_budget.py
```

`check` fails when a page grows past its ceiling in any of: total/gzip/html/image/script/css/data bytes, request count, external hosts, render-blocking CSS/JS in `<head>`, images without width/height, images without `loading="lazy"`. Going under budget prints a "run update to ratchet" note and does not fail. It is not wired into CI (nothing in the repo runs it automatically; `.github/` does not exist). Wiring it is a decision for Noah, below.

How a page is sized: its HTML, plus local CSS, JS and images it references, plus every `/data/*.json` string literal found inside its linked scripts (those are fetched at run time). External files (Google Fonts, Cloudflare beacon) are counted, not sized. `gzip_bytes` is gzip level 6 of the same bytes, an estimate: on the live site `site.css` is 1273 B and `offer.json` 1385 B over the wire, against 1282 and 1392 estimated (within 1%).

## Part 1: what was measured

### Per page (raw bytes on disk; `measure` output, verified by running it)

| Page | HTML | CSS | JS | Images | Data JSON | Total | gzip est. | Requests |
|---|---|---|---|---|---|---|---|---|
| `/` | 23,709 | 3,548 | 2,326 | 90,980 | 3,953 | 124,516 | 102,111 | 9 |
| `/offer/` | 13,728 | 20,366 | 31,405 | 0 | 20,669 | 86,168 | 26,817 | 12 |
| `/jobs/` | 112,225 | 3,548 | 2,326 | 0 | 3,953 | 122,052 | 22,994 | 6 |
| `/towns/` | 8,425 | 20,366 | 22,044 | 0 | 20,669 | 71,504 | 22,836 | 12 |
| `/privacy/` | 5,796 | 13,793 | 2,326 | 0 | 3,953 | 25,868 | 8,844 | 7 |

Requests include the HTML, one Google Fonts stylesheet and the Cloudflare beacon on every page. Totals exclude the fonts themselves and the beacon (not reachable from this VM).

A headless Chromium against a local copy confirmed the request lists match the tool's, on all five pages: `/data/offer.json` is requested on every page (by `site.js`), and `/offer/` and `/towns/` also fetch `site_aggregates.json` and `ct_towns.json`.

### Largest files
`jobs/index.html` 112,225 (99,585 of it is inline `<script>`, one block of 62,491 B at line 248, one of 20,917 at line 665; 6,909 inline CSS); `assets/og.png` 73,182 (not loaded by any page, only by link previews); `clients/roc.webp` 41,532; `clients/necc-light.webp` 24,866; `clients/necc-dark.webp` 24,582; `index.html` 23,709 (8,844 inline CSS); `offer.js` 22,383; `towns.js` 13,022; `offer.css` 10,245; `site_aggregates.json` 9,954.

### Image size vs display (home page, headless Chromium, measured)

| Image | Natural | Displayed 1280 px wide | Displayed 390 px wide |
|---|---|---|---|
| necc (the visible one) | 448x140 | 205x64 | 154x48 |
| roc | 310x170 | 157x86 | 120x66 |
| the other necc variant | 448x140 | not shown (`display:none`), still downloaded | same |

Natural size is about 2x display on desktop, so the dimensions are fine for retina; mobile gets 2.9x for necc. All three `<img>` have width and height set (no layout shift). None has `loading`; they are above the fold, so lazy loading is not wanted. `og.png` is 1200x630, which is right for its job.

The WebP logos are mostly alpha: in `necc-light.webp` the lossless alpha chunk is 16,611 of 24,866 B; in `roc.webp` 21,724 of 41,532 B.

### Render-blocking
- Every page: one Google Fonts stylesheet in `<head>` (render-blocking, third-party, two `preconnect` hints). Plus `site.css` and, per page, `offer.css` / `towns.css` (2 to 4 blocking stylesheets per page; the tool counts the fonts one).
- No `<head>` script without `defer`/`async`/`module` except a 247-byte inline theme script at line 6 (it must run before paint to avoid a theme flash; keep it). `site.js`, `offer.js`, `towns*.js` are at the end of `<body>`: parser-blocking for that point only, not for first paint.
- The Cloudflare beacon is `type=module` (deferred).
- Font files themselves: not measured. `fonts.googleapis.com` is not reachable from this VM, so the CSS that names the font files could not be fetched. Archivo is requested with axes `wdth 62..125, wght 400..900` and JetBrains Mono 400 and 600. The CSS uses `font-stretch` at 72, 75, 85 and 100 percent and weights 600 to 850, so the width axis is in use.

### Cache hints
- The repo has no host config: no `_headers`, `netlify.toml`, `vercel.json`, or `.github/`. It is served by GitHub Pages (README, `CNAME`).
- Live headers (curl to survivesproduction.com, HTTP/2): every file I fetched (`/`, `site.css`, `og.png`, `roc.webp`, `offer.json`, `/jobs/`) returned `cache-control: max-age=600` and an `etag`. Text responses had `content-encoding: gzip`; `og.png` and `roc.webp` are sent raw. I believe 10 minutes is a fixed GitHub Pages value that the repo cannot change (unverified, check first).
- `site.js` and `towns-map.js` fetch their JSON with `cache: "no-cache"`, so every page view makes a conditional request for `offer.json` (and the two town files) even inside the 10 minute window.
- Live differs from this branch: live `og.png` is 54,841 B against 73,182 B here, and live `/` gzips to 6,956 B against my 7,403 estimate. The deployed site is a different commit than the one measured. Totals above describe the branch.

## Part 3: five biggest wins (no page files were changed)

Savings are per first visit to `/` unless stated. "Measured" means I ran it; "estimated" means it follows from measured numbers by reasoning, not by a run.

| # | Win | Bytes saved | Status |
|---|---|---|---|
| 1 | The hidden theme logo is downloaded anyway. `necc-light` and `necc-dark` are both `<img>` and one is `display:none`; Chromium requested both. Load only the one for the active theme (a `<picture media="(prefers-color-scheme)">` does not follow the manual toggle, so a small script that sets `src`, or one SVG using `currentColor`, is needed). | 24,582 to 24,866 B per `/` view (about 24% of the page) | Download of both: measured. Saving after the fix: estimated. |
| 2 | Re-encode the logo WebPs. Test encodes in the scratch dir at `quality=80, alpha_quality=50`: `roc.webp` 41,532 to 23,086 B, `necc` 24,866 to 9,888 B. | 18,446 (roc) + 14,978 (necc, the one that loads) = 33,424 B | Sizes: measured. Whether the logos still look right: not reviewed, unverified, check first. |
| 3 | Shrink `og.png` to an 8-bit palette PNG: 73,182 to 23,934 B in a test encode (JPEG at q85 was 72,509, no use). Costs nothing at page load; helps link-preview crawlers and bandwidth. | 49,248 B on the file, 0 B per page view | Size: measured. Look of the card: unverified. Live file is already 54,841 B, so the real gain over live is about 30,900 B. |
| 4 | Take Google Fonts off the critical path: self-host a subset woff2 of Archivo and JetBrains Mono, same origin, `font-display: swap`, `preload` the main file. Removes one render-blocking cross-origin CSS fetch plus two connection setups on every page. | Latency win more than bytes. Bytes: unmeasured, I could not fetch the font CSS. | Estimated. Not sized, do not quote a number. |
| 5 | Move the 99.6 KB of inline script in `/jobs/` into cacheable files. First visit: no saving (about 19 KB gzip either way). Repeat visits inside 10 minutes and 304s after: the HTML stops re-sending about 17 to 19 KB gzip each time. | about 17 to 19 KB gzip per repeat view | Estimated (gzip of the whole page measured at 19,271 B; the script share is inferred from raw bytes). |

Checked and not worth doing: minifying the JSON. `site_aggregates.json` 9,954 to 6,636 B raw, but gzip 1,783 to 1,628 B (155 B). `offer.json` 76 B gzip. `ct_towns.json` already minified.

Smaller, not ranked: the `offer.json` request on every page is a round trip (about 1.4 KB gzip) even where the page may not need the data; `privacy` loads `offer.css` (10,245 B) and `offer/` + `towns/` each load both `offer.css` and `towns.css`, which is 13 to 17 KB of CSS that could be checked for unused rules (unverified, no coverage run).

## What was NOT run
- Lighthouse, WebPageTest, real-network timings, LCP/CLS/INP: not run and no scores are given. Chromium is present, but `which lighthouse` finds nothing, and the VM's network blocks fonts.googleapis.com and static.cloudflareinsights.com (the proxy refused the beacon six times during the local-server run).
- Font file sizes (see above). Cloudflare beacon size.
- Any visual comparison of re-encoded images.

## Tool limits
It does not see inline-script fetches, CSS `@import` or `url()` targets (none exist today, unverified beyond `grep` of the fonts line), or run-time injected resources other than `/data/*.json` string literals inside linked scripts. The 12-metric budget is exact-at-today with no headroom, so any growth fails until someone runs `update`.
