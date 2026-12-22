# demos/ (private, shareable demo pages)

**Not for indexing.** Both demos carry `<meta name="robots" content="noindex,nofollow">`, a fixed "Demo — not live" ribbon, are not linked from any site page, nav or the sitemap, and `robots.txt` has `Disallow: /demos/`. Share the direct link only.

- `gr-appliance/` — fictional, phone-first prototype for G&R Appliance Repair (a demo for George). Pages: home, services, about, contact. The service-request form and the day + morning/afternoon booking picker run client-side only (`demo.js`), end on a confirmation screen ("Demo: in the live version this lands in ServiceDesk"), make no network calls and store nothing. Phone is the fictional (555) 555-0100. Anything labelled "Sample" is a placeholder, not a fact.
- `victory-cigar/` — site demo for Victory Bar & Cigar ("Demo for Mark · not live" pill), static HTML/CSS plus `site.js`, self-hosted fonts and images. Outbound links are plain links to Facebook, Instagram and Google Maps only.
- `_shots/` — phone (390px) and desktop (1280px) screenshots from the last check.
- `verify_demos.py` (G&R) and `verify_victory.py` — headless Chromium click-path checks (see their first lines).

Both pages use the site's standard CSP meta (self only) and the standard Cloudflare analytics beacon, copied from `index.html`.

## Remove them

```
git rm -r demos
# then delete the "Disallow: /demos/" line from robots.txt
```
