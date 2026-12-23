# Bug hunt 1223: survivesproduction.com

Branch `claude/crew-20-x6-bughunt-site-wq6m82`. Counts only, no homeowner data.

## What was run (all in this VM, no real network; external hosts aborted)
| Check | Result |
|---|---|
| `python3 tests/headers/check_headers.py` and `--selftest` | 6 pages, 0 violations; selftest catches all |
| `node tests/csp.test.js` (Playwright + Chromium) | `CSP test passed: 6 pages, 0 violations` |
| `node --check assets/*.js` | all parse; `json.load` of `data/*.json` ok |
| Sweep: 6 pages x dark/light x widths 320, 375, 768, 1280, 1920, 2560 (72 loads): console errors, page errors, 4xx, horizontal overflow, theme attr | only the overflow at 320 below; 0 console/page errors |
| Per page (1280): duplicate ids, broken `#anchors`, missing alt, unlabeled inputs, h1 count, broken images, "NaN/undefined/TODO" text | clean except the LinkedIn placeholder |
| Offer calculator inputs fed `""`, `-5`, `0`, `abc`, `99999999`, `1e9` | no NaN/Infinity/undefined rendered, no page errors |
| `/leads.html?a=1#h` | redirects to `/jobs/?a=1` (hash replaced by the jobs app's own state; expected) |

Not run: mobile real-device rendering; real network (Cloudflare beacon, Google Fonts, YouTube/X links were not fetched); `/demos` does not exist in this repo (`git ls-files` shows no such path, so nothing to test); visual contrast audit of both themes (no screenshots reviewed).

## Ranked findings
| # | Sev | Where | Proof | Proposed fix | Status |
|---|---|---|---|---|---|
| 1 | High | `jobs/index.html:223`, `offer/index.html:214`, `privacy/index.html:54`, `towns/index.html:117` footer `<a href="LINKEDIN_URL">` | `grep -rn LINKEDIN_URL`; page text sweep; resolves to `/LINKEDIN_URL` (404) | Remove link until a real URL exists | FIXED d489f08; `test_no_placeholder_hrefs` fails before, passes after |
| 2 | Medium | `offer/index.html:198-200` + `assets/offer.js:308` form | Inputs had no `required`; handler builds a mailto from whatever is typed, so empty submit opens a blank email | `required` on name, town, phone | FIXED 10292b4; `test_offer_form_requires_contact_fields` fails before, passes after |
| 3 | Medium | `.sp-header .talk` in `assets/site.css` (shared header) | Sweep at 320 px, all 5 subpages, both themes: `scrollWidth` 334 (dark) / 332 (light) vs `clientWidth` 320; `.talk` right edge 333.8 px, `white-space:nowrap`, brand + theme toggle + Menu fill the row | Let header wrap or shrink `.talk`/toggle padding below ~360 px | LEFT FOR OWNER (shared header files; site-theme crew, unverified, check first) |
| 4 | Low | `assets/theme-toggle.js` vs `assets/site.js` | Code read: subpages default dark and ignore `prefers-color-scheme`; home follows the system setting until a choice is saved. Not run in a light-OS browser | Make subpages use the same default as home | LEFT FOR OWNER (shared theme files; unverified, check first) |
| 5 | Low | `sitemap.xml` | Lists `/`, `/offer/`, `/towns/`; `/privacy/` and `/jobs/` are `noindex` so this looks intended | None; noting only | No action |
| 6 | Low | repo root | No `404.html` (`ls`); GitHub Pages shows its default 404 | Add a branded 404 if wanted | Decision for Noah |

Files in other crews' lanes (`tools/csp_check.py`, `tools/copy_lint.py`, `tools/perf_budget.py`, `tests/csp`, `tests/copy`, `tests/perf`) were not touched; none exist in this base, so nothing to report on them.
