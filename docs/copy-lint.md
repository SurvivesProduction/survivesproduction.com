# Copy lint

`python3 tools/copy_lint.py [--json] [--include-noindex] [paths...]` checks built HTML pages (default: every
`.html` under the repo root, skipping `assets/ data/ docs/ tests/ tools/`). Stdlib only. Exit 0 clean, 1 findings, 2 usage/read error.
Tests: `python3 -m unittest discover -s tests/copy -v` (no network, no timers, no browser).

"Public copy" = body text, `<title>`, `alt`, `title=`, `aria-label`, `placeholder=`, and the description/og/twitter meta content.
Scripts, styles and HTML comments are not copy.

## Part 1: copy rules visible in the repo

Sources are the files named here, read in this session. There is no copy style guide, no `common.md`, and no tone doc in the repo
(searched README, `docs/`, `CLAUDE.md` and page comments).

| Rule seen | Where | Enforced by the lint? |
|---|---|---|
| Counts only, nothing below town level; "No addresses, no names" | `towns/index.html` meta description and og:description; `CLAUDE.md` ("counts only") | No. Needs data-level checks, not copy checks |
| Offer page states limits plainly, e.g. "No promise of jobs." | `offer/index.html` Limits list | No (claims review is a human job) |
| Every number on the offer page lives in `data/offer.json`, on /towns in `data/site_aggregates.json`; do not hand-edit the HTML numbers | `README.md` | No |
| "Taken" towns on the Job Board must equal those in `data/offer.json` (Killingly, Woodstock, Ashford) | HTML comment `jobs/index.html:12` | No |
| Titles use the brand name with a pipe: `<topic> | Survives Production` on offer, towns, privacy; the home title is `Survives Production | <tagline>`; Job Board and redirect titles have none | the `<title>` of each page | No. A pattern in the pages, not a written rule. Unverified, check first |
| Public pages carry description, og:title/description/type/url/image and og image alt; image is 1200x630 | `index.html`, `offer/`, `towns/` head | Yes, presence only (META_DESC, OG_TAGS) |
| Job Board, privacy and the leads redirect are `noindex` | their `<meta name="robots">` | Used: these skip META_DESC and OG_TAGS |
| No http:// or protocol-relative URLs | `tests/headers/check_headers.py` | Yes (LINK_HTTP); that script also covers it |
| The word "AI" must not appear in public copy | Not found in any file. The task states it. **Unverified, check first** (source and exact scope: "AI" only, or also "A.I." / "artificial intelligence") | Yes: `AI` and `A.I.`, case-sensitive |
| No placeholder text (lorem, TODO, TBD) | Not found in any file. The task states it | Yes |
| Content images need alt text | Not found in any file. The task states it | Yes (ALT_EMPTY) |

README says the header/footer are copied into "all five" pages; the repo has six HTML files. Unverified, check first whether README is stale.

## Part 2: rules in the tool

| Rule id | Fails when | Notes |
|---|---|---|
| `AI_WORD` | `AI` or `A.I.` as a whole word in public copy | Case-sensitive, so `ai`, `Said`, `MAIL` pass. `AI-powered` fails |
| `ALT_EMPTY` | `<img>` has no `alt`, or a blank one while not decorative and not inside a named link/button | Empty alt is accepted with `role="presentation"`/`"none"`, `aria-hidden="true"`, or inside an `<a>`/`<button>` that has an `aria-label`, `title`, `aria-labelledby` or text. A missing `alt` attribute always fails |
| `META_DESC` | no non-blank `<meta name="description">` | Indexable pages only |
| `OG_TAGS` | missing or blank `og:title`, `og:description`, `og:type`, `og:url`, `og:image` | Indexable pages only. Twitter tags are not required |
| `DUP_TITLE` | two pages share a title (trimmed, case-insensitive), or a page has no title | Cross-file; checked for all pages including noindex |
| `LINK_LOCALHOST` | URL host is `localhost`, `*.localhost`, `127.x.x.x`, `0.0.0.0`, `::1` | Any scheme. Checked on a/link/script/img/iframe/form/source/media/embed/object and og:url, og:image, twitter:image |
| `LINK_HTTP` | URL starts `http://` (non-localhost) | Same attributes. XML namespaces such as `xmlns="http://www.w3.org/..."` are not links |
| `PLACEHOLDER` | whole word `lorem`, `todo`, `tbd` (any case) in public copy | HTML comments ignored |

Not covered: text built by JavaScript (`assets/*.js`), strings in `data/*.json`, and the rendered page. The tool reads source HTML only.

## Decisions for Noah

1. noindex pages skip the meta/og rules. Recommended: keep (they are not meant to be shared). `--include-noindex` checks them anyway.
2. Scope of the `AI` rule. Recommended: keep `AI` and `A.I.`; add "artificial intelligence" only if you want it.
3. Wire into CI or a pre-commit step? Not done (outside the files this task owns). Recommended: run it next to `tests/headers/check_headers.py`.
