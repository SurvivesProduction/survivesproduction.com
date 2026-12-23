# Performance budget

Measured on branch `crew/site-perf-1223` (started from `cloud/base-1221`, commit `9e0660a`), 2026-12-23.
Every number below is marked **measured** (a command in this VM printed it), **estimated** (reasoned, not run), or
**unverified, check first**.

**Not run, and no scores invented:** Lighthouse, WebPageTest, real-network timings, Core Web Vitals. None of them can run
in this VM (no Lighthouse install attempted; real-network timing is not meaningful through the session proxy).
Nothing here is a score or a load time.

## The tool

```
python3 tools/perf_budget.py measure [--json]   # what every page costs now
python3 tools/perf_budget.py check              # exit 1 if any page is over its budget
python3 tools/perf_budget.py update             # rewrite tests/perf/budget.json from the tree (ratchet down)
python3 -m unittest discover -s tests/perf -v   # the tool's own tests
```

- Budget file: `tests/perf/budget.json`. Byte metrics may exceed the budget by `tolerance_pct` (default 5%); counts
  (blocking scripts or stylesheets, external requests, oversize or unsized images) get no slack.
- A new page with no budget entry, a budgeted page that vanished, and a reference to a missing local file all fail.
- Improvements print a `note:` and do not fail; run `update` to lock them in.
- Exit codes: 0 ok, 1 regression, 2 usage or bad budget file.
- It sees repo files only. Third-party bytes (Google Fonts, the Cloudflare beacon) are counted as requests, not bytes.
- "gzip" is Python's gzip level 9 on text types; GitHub Pages' own level may differ a little (live home page: see below).
- A `/data/*.json` file is counted for a page when a script the page loads names it in a string literal. `/data/offer.json`
  is gated on `SP.offer(` being called, as `assets/site.js` does for every page that has a `[data-compliance]` slot.
- **Not wired into CI or a pre-push hook** (I may not touch those files). Until it is, the check only runs when someone runs it.

## Part 1: measurements (all measured unless noted)

Local files only, per page. "Total" = HTML plus every repo file the page loads, including JSON the scripts fetch.

| Page | HTML B | Total B | Total gzip B | Blocking CSS (external) | Blocking sync JS in head |
|---|---:|---:|---:|---:|---:|
| `/` (index.html) | 23,709 | 124,516 | 101,999 | 2 (1) | 0 |
| `/jobs/` | 112,225 | 122,052 | 22,690 | 2 (1) | 0 |
| `/offer/` | 13,728 | 86,168 | 26,761 | 4 (1) | 0 |
| `/towns/` | 8,425 | 71,504 | 22,783 | 4 (1) | 0 |
| `/privacy/` | 5,796 | 25,868 | 8,827 | 3 (1) | 0 |
| `leads.html` (redirect) | 578 | 578 | 360 | 0 | 0 |

Plus, on every page except `leads.html`, third-party bytes the tool cannot see (fetched through the allowed proxy host):

- Google Fonts CSS response: 6,293 B. Latin woff2 files: Archivo 90,104 B, JetBrains Mono 31,432 B, **121,536 B together**
  (more than all repo bytes on every page but the home page). The CSS also lists vietnamese, latin-ext, cyrillic and greek
  subsets; a browser fetches those only when a character needs them (inferred; the pages use only ASCII plus `· – — …`).
- Cloudflare Insights `beacon.min.js`: **unverified, check first.** The host is blocked in this VM, so no size was measured.

Largest repo assets (bytes): `assets/clients/roc.webp` 41,532; `assets/og.png` 73,182 (not loaded by any page, only by share
previews); `necc-light.webp` 24,866; `necc-dark.webp` 24,582; `jobs/index.html` 112,225 (of which one inline line is 62,489
raw / 3,226 gzip, 250 parcel records); `assets/offer.js` 22,383; `assets/towns.js` 13,022.

Images (intrinsic size vs the `width`/`height` attributes; display size comes from CSS and is not computed):

| File | Intrinsic | HTML attrs | CSS height (index.html) | Verdict |
|---|---|---|---|---|
| `necc-light.webp`, `necc-dark.webp` | 448x140 | 224x70 | 64px (48px under 600px wide) | exactly 2x the attrs, fine for retina |
| `roc.webp` | 310x170 | 155x85 | 86px (66px small) | about 2x, fine |
| `og.png` | 1200x630 | none (meta tag only) | n/a | standard share size |

No image is oversize and none is unsized. No `<img>` has `loading="lazy"` (measured with grep).

Render blocking (measured from the HTML): no script in `<head>` is render-blocking. The only head script is a ~250-byte inline
theme setter, which is correct to keep inline. Blocking stylesheets are the Google Fonts stylesheet (cross-origin, every page)
plus `site.css` and, on three pages, `offer.css` and `towns.css`. `site.js` and the page scripts sit at the end of `<body>`.
The Cloudflare beacon is `type=module`, so it is deferred.

Cache hints: **no host config in the repo** (checked for `_headers`, `_redirects`, `netlify.toml`, `vercel.json`, `.htaccess`,
`nginx.conf`, `firebase.json`, `staticwebapp.config.json`, `wrangler.*`; none exist). Live response headers (measured with
`curl -I`): `server: GitHub.com`, `cache-control: max-age=600` on the home page, `site.css` and `roc.webp`;
`content-encoding: gzip` on HTML. GitHub Pages sets that header itself and does not let a repo change it.
The live home page was 21,337 B raw / 6,956 B gzip, versus 23,709 / 7,340 here: the live site was not identical to this
branch's base, so live numbers are a cross-check, not the baseline.

## Part 3: the five biggest wins (nothing was changed in the page files)

| # | Win | Bytes saved per page view | Status |
|---|---|---:|---|
| 1 | Self-host a latin subset of the two fonts and drop the Google Fonts stylesheet | about 78,900 B plus the 6,293 B stylesheet, 5 pages | font sizes **measured**; subset sizes **measured** on a local fontTools run; applying it on the live pages **estimated** |
| 2 | Stop loading the hidden second NECC logo | 24,582 to 24,866 B, home page | **measured** in Chromium |
| 3 | Shrink `og.png` | 18,341 B (lossless repack) up to 49,248 B (256-colour) per share-preview fetch | sizes **measured**; the 256-colour look is **unverified, check first** |
| 4 | Re-encode the three logo WebPs at quality 80 | 13,756 B, home page | sizes **measured**; the look is **unverified, check first** |
| 5 | Stop fetching `offer.json` on every page just for the registration line | 1,376 B gzip and one request per page, 5 pages | **measured** size; behaviour read from `assets/site.js` |

1. **Fonts.** Latin woff2 files cost 121,536 B on every page. Local test: `fontTools` limited Archivo to `wdth` 62 to 100 (the
   CSS uses `font-stretch` 64% to 100%) and to ASCII plus `· – — … ‘ ’ “ ” • → € −`, giving 33,128 B (from 90,104); JetBrains
   Mono to the same set, 9,516 B (from 31,432). Total 42,644 B, saving 78,892 B. Self-hosting also removes the render-blocking
   cross-origin stylesheet, the two `preconnect` hints and two TLS handshakes. Risks: `font-weight` 400 to 900 is used so the
   `wght` axis must stay; glyphs outside the subset (`▸ ▾ ▲ ▼` appear once each in the source) fall back to the system font as
   they already likely do. Whether Archivo has those arrows: unverified, check first. The self-hosted Inter commit `af4cc66`
   exists in this repo's history on a different branch; it is not in this base.
2. **Hidden logo.** `index.html` has both `necc-light.webp` and `necc-dark.webp` as `<img>` and hides one with CSS. Chromium
   (Playwright, local server, external hosts aborted) fetched **both** in dark and in light colour scheme. Fix options, not
   applied: `loading="lazy"` on the hidden one (needs the toggle to still work; unverified, check first), or one image with a
   CSS filter.
3. **`og.png`.** 73,182 B. `PIL` `optimize=True` gives 54,841 B; 256-colour quantise gives 23,934 B. Only crawlers and
   share previews load it, so this does not speed a page load.
4. **Logos.** Pillow re-encode at q80 with alpha: roc 41,532 to 35,822; necc-light 24,866 to 20,676; necc-dark 24,582 to
   20,726. Lossless would be larger (72,134 for roc), so the files are already lossy; the gain is modest.
5. **`offer.json`.** `assets/site.js` calls `SP.offer()` on every page that has a `[data-compliance]` slot (all five), with
   `cache: "no-cache"`, to show a registration number only if one is set. That is a revalidation request on each visit.
   Writing the value into the HTML at edit time would remove it. Needs a decision on how `offer.json` is the single source.

Considered and left out: inline parcel data in `/jobs/` is 62 KB raw but 3.2 KB gzip, so little is gained by moving it;
minifying CSS and JS is **estimated** to save about 1 to 2 KB gzip in total and was not run; cache lifetimes cannot be changed
on GitHub Pages (a CDN in front would be needed).

## Decisions for Noah

- Wire `python3 tools/perf_budget.py check` into the push check or CI? Recommended: yes, in the same place as the CSP test,
  because until then the budget is advisory.
- Self-host fonts (win 1)? Recommended: yes, it is the one change worth tens of kilobytes on every page; a separate crew owning
  the page files should do it, then run `update` to ratchet the budget.
- Tolerance 5%: keep? Recommended: keep, counts have zero slack.
