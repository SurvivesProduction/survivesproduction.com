# demos/ (private, shareable demo pages)

**Not for indexing.** Both demos carry `<meta name="robots" content="noindex,nofollow">`, a fixed "Demo — not live" ribbon, are not linked from any site page, nav or the sitemap, and `robots.txt` has `Disallow: /demos/`. Share the direct link only.

- `gr-appliance/` — fictional, phone-first prototype for G&R Appliance Repair (a demo for George). Pages: home, services, about, contact. The service-request form and the day + morning/afternoon booking picker run client-side only (`demo.js`), end on a confirmation screen ("Demo: in the live version this lands in ServiceDesk"), make no network calls and store nothing. Phone is the fictional (555) 555-0100. Anything labelled "Sample" is a placeholder, not a fact.
- `victory-cigar/` — site mock-up for Victory Bar & Cigar, built only from the existing mock-up text and four optimised photos. `style.css` is external; no inline styles or scripts.
- `_shots/` — phone (390px) and desktop (1280px) screenshots from the last check.
- `verify_demos.py` — headless Chromium click-path check (see its first line).

Both pages use the site's standard CSP meta (self only) and the standard Cloudflare analytics beacon, copied from `index.html`.

## Remove them

```
git rm -r demos
# then delete the "Disallow: /demos/" line from robots.txt
```
