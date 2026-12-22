# PR note: W5-7 site review (branch crew/wsite-1221)

Positioning used (Noah's wording only): **production support for AI agents and automations**.
Repo has no build or check scripts (static site, no build step), so checks below are ad-hoc and targeted.

## BEFORE / AFTER

| Item | Before | After |
|---|---|---|
| Tracked bytes (all files) | 418,514 | 400,501 |
| assets/og.png | 73,182 | 54,841 (lossless, pixel-identical, verified with Pillow diff) |
| Internal link/anchor failures (66 refs, local) | 0 | 0 |
| External/live link failures (13 URLs, curl -sI) | 0 (all 200) | 0 |
| Pages missing description/canonical/og/twitter (indexable pages: /, /offer/, /towns/) | 0 | 0 |
| robots.txt / sitemap.xml | missing (404) | added (live 404 until deployed: unverified, check first) |
| Home title/description/og:title/og:description on current positioning | no | yes |
| Stale positioning left (see below) | many | many (needs Noah) |

## 10 heaviest files (before)
1. jobs/index.html 112,225
2. assets/og.png 73,182 (now 54,841)
3. assets/clients/roc.webp 41,532
4. assets/clients/necc-light.webp 24,866
5. assets/clients/necc-dark.webp 24,582
6. index.html 23,709
7. assets/offer.js 22,383
8. offer/index.html 13,728
9. assets/towns.js 13,022
10. assets/offer.css 10,245

webp logos: lossless status unknown, not touched (unverified, check first).

## Stale copy vs positioning (NOT rewritten: Noah's call, I will not invent positioning)
- assets/og.png headline "Websites & lead generation for small businesses." Needs a new image. Used by all 3 indexable pages, so the share card still contradicts the new home meta.
- og:image:alt on /, /offer/, /towns/ describes that old image text (left to match the image).
- index.html hero "Complete solutions for small businesses. Specializing in lead generation.", builds list, "Websites I build and host", "Want one for your business?", footer-ish contact CTA.
- /offer/, /towns/, /jobs/ are entirely contractor lead-gen (siding postcards, territories). Their titles/descriptions are on-topic for that offer but contradict the channel positioning if it is the whole site's pitch.
- The "Why the name" section (production support day job) already fits and could lead the page.

## Meta/social tags
- og:image https://survivesproduction.com/assets/og.png: HTTP 200 image/png; live file is 1200x630 (matches og:image:width/height). Live copy is still the old 73,182-byte file until this branch deploys.
- twitter:card summary_large_image present; no twitter:title/description (falls back to og, fine).
- /jobs/ and /privacy/ are noindex with no description/og: intentional.
- Analytics: Cloudflare Web Analytics beacon on 5 pages (disclosed in privacy page).

## CSP readiness (no CSP added)
- Third-party origins: fonts.googleapis.com (CSS), fonts.gstatic.com (font files), static.cloudflareinsights.com (beacon script; it also reports to cloudflareinsights.com, unverified, check first).
- Inline scripts: index 2, offer 1, jobs 8, privacy 1, towns 1, leads.html 1 (theme bootstrap, beacon, jobs logic). No on* handlers.
- Inline styles: `<style>` blocks in index, jobs, privacy; `style=` attributes: index 1, jobs 10, privacy 2, leads 1.
- Hash-based script-src is feasible; jobs/index.html is the hard page (8 inline scripts, 10 style attrs). Not added because I cannot run browsers against it here to prove every page still works. GitHub Pages cannot set headers, so it would be a meta tag (no frame-ancestors).

## Launch checklist items
- Share image: exists, 1200x630, 200. Content stale (above).
- Meta tags: present on indexable pages.
- Security baseline: no http:// endpoints (only the w3.org SVG namespace strings, not network calls). TLS: my curl negotiated TLSv1.3 but through the sandbox proxy, so origin TLS >= 1.2 is unverified, check first.
- Credit: not audited.

## Proven vs inferred
- Proven: byte numbers, pixel-identical og.png, local link check, live 200s listed above, og.png live dimensions.
- Unverified, check first: github.com links (3 repo links; proxy returned 403 to curl, not a site result), origin TLS, robots/sitemap after deploy, webp lossless status.
