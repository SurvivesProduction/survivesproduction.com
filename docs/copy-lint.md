# Copy lint

`tools/copy_lint.py` (stdlib, read only) checks the built pages. The site has no build step (README), so "built" means the committed `*.html` files.

```
python3 tools/copy_lint.py            # whole repo, exit 1 if any finding
python3 tools/copy_lint.py --json     # machine readable
python3 -m unittest discover -s tests/copy -v
```

## Part 1: copy rules visible in the repo

Searched: `README.md`, `CLAUDE.md`, `data/offer.json`, HTML comments and the six pages (`index.html`, `offer/`, `jobs/`, `towns/`, `privacy/`, `leads.html`). There is no style guide, no `docs/` copy notes and no `common.md` on `cloud/base-1221`.

| Rule | Where it is written | Status |
|---|---|---|
| No homeowner data in public output: "Counts only. No addresses, no names." | `towns/index.html` meta description; CLAUDE.md (no homeowner data in commits) | Verified in file |
| Numbers on the offer page come from `data/offer.json`, not hand-typed HTML | README | Verified in file |
| Numbers on /towns come from `data/site_aggregates.json`, not hand-edited | README | Verified in file |
| Header and footer markup is copied into each page and must match | README ("change it in all five") | Verified in file (README says five, there are now six HTML files incl. the `leads.html` stub: unverified, check first) |
| "Territory already claimed" must equal the taken towns in `data/offer.json` | HTML comment `jobs/index.html:9` | Verified in file |
| Public pages carry title, meta description, canonical, og:title/description/image/url/type, twitter card | Present on `index.html`, `offer/`, `towns/` | Observed pattern, not a written rule |
| No em dashes in page copy | 0 on five pages, 2 in `jobs/` (not inspected) | Observed pattern only. Unverified, check first |
| Never say "AI" in public copy | Not in any file. Zero hits on pages | **Unverified, check first** (comes from the task) |
| No localhost or http:// links; no placeholder text | Not in any file | **Unverified, check first** (comes from the task) |

## Part 2: lint rules

| Id | Flags | Notes |
|---|---|---|
| `ai-word` | `\bAI\b`, case sensitive | Visible text, title, meta description, og/twitter text, `alt`, `title`, `aria-label`. `<script>`/`<style>` are skipped |
| `img-alt` | `<img>` with no alt or empty alt | Exempt: `role="presentation"`/`none` or `aria-hidden="true"` |
| `meta-description` | missing or empty | Skipped on `noindex` stubs |
| `og-tags` | missing or empty og:title, og:description, og:image, og:url, og:type | Skipped on `noindex` stubs |
| `duplicate-title` | same `<title>` on 2+ pages (case and space insensitive) | `noindex` stubs ignored |
| `bad-link` | `href/src/action/poster/data-src` or og:url/og:image/twitter:image on localhost, 127.0.0.1, 0.0.0.0, [::1], or any `http://` | The `xmlns="http://www.w3.org/2000/svg"` namespace is not a link and is not checked |
| `placeholder` | lorem, TODO, TBD (whole word, any case) | Copy, attributes and HTML comments. Scripts skipped |

## Part 3: run on the repo (no page edited)

Run on branch `crew/site-copy-lint-1223`: 4 findings, exit 1.

| File:line | Rule | Finding |
|---|---|---|
| `index.html:252` | img-alt | empty alt, `/assets/clients/necc-light.webp` |
| `index.html:253` | img-alt | empty alt, `/assets/clients/necc-dark.webp` |
| `index.html:256` | img-alt | empty alt, `/assets/clients/roc.webp` |
| `jobs/index.html:9` | placeholder | `TODO(noah)` in an HTML comment (source only, not visible) |

Context: the three logos sit inside links that have an `aria-label` naming the client, so they may be intentionally decorative. The TODO is a real reminder about `sold_towns`. Neither was changed.

Clean: ai-word, meta-description, og-tags, duplicate-title, bad-link.

Not checked by design: `privacy/index.html` and `jobs/index.html` carry `<meta name="robots" content="noindex">` (verified with grep), and `leads.html` does too, so meta-description, og-tags and duplicate-title skip all three. Neither of the first two has a meta description or og tags. If they should have them, drop the noindex exemption (decision for Noah).
