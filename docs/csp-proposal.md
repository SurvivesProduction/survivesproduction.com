# Content-Security-Policy (hash-based, meta tag)

Status: installed as `<meta http-equiv="Content-Security-Policy">` in all 6 pages (right after `<meta charset>`).
Regenerate after ANY inline script/style edit: `python3 tools/csp_build.py` (`--check` fails if stale).
Test: `NODE_PATH=$(npm root -g) node tests/csp.test.js` (headless Chromium, local server, external hosts faked).

## External hosts found (all pages)
- fonts.googleapis.com (stylesheet), fonts.gstatic.com (font files) - allowed; /assets/fonts (self-hosted Inter) via font-src 'self'
- static.cloudflareinsights.com (beacon script; it reports to cloudflareinsights.com) - allowed
- youtube.com, x.com, github.com, neccbuilds.com, roctattoos.com: plain links only, nothing loaded
- No iframes, no third-party images, no third-party fetch. Same-origin fetch of /data/*.json.

## Inline code inventory
| page | inline `<script>` | inline `<style>` | `style=""` attrs |
|---|---|---|---|
| index.html | 2 | 1 | 1 |
| leads.html (redirect) | 1 | 0 | 1 |
| jobs/ | 7 | 1 | 8 static (+2 data-driven moved to CSSOM) |
| offer/ | 1 | 0 | 0 |
| privacy/ | 1 | 1 | 2 |
| towns/ | 1 | 0 | 0 |
Hashes are in each page's meta tag (generated, not hand-copied).

## Policy shape
default-src 'self'; script-src 'self' <sha256 per inline script> https://static.cloudflareinsights.com;
style-src-elem 'self' https://fonts.googleapis.com <sha256 of <style>>; style-src-attr 'unsafe-hashes' <sha256 per style attr>;
font-src 'self' https://fonts.gstatic.com; media-src 'self'; img-src 'self' data:; connect-src 'self' https://cloudflareinsights.com;
object-src 'none'; base-uri 'self'; form-action 'self'

## Code changes needed to pass
- jobs/index.html: score-bar widths were `style="width:${x}"` in a template literal (unhashable); now `data-w` plus CSSOM `.style.width` after render.
- assets/towns.js: `style: "flex-grow:n"` attribute now `el.style.flexGrow = n`.

## Limits (meta tag)
`frame-ancestors`, `report-uri`/`report-to` and `sandbox` are ignored in a meta CSP; need a real header (not possible on static GitHub Pages).
`data:` in img-src is for the inline SVG favicon. Unverified, check first: Cloudflare may inject its own inline script at the edge if Web Analytics auto-injection is on (not seen in the repo files); the static beacon tag already present would then double-report. Verify on the live site after deploy.

## Update (sec-headers, Dec 22)
All inline JavaScript now lives in `assets/*.js` (theme-init, leads-redirect, index-offer-claim, jobs-*), so `script-src` carries no hashes
and the inline-code inventory above is out of date for scripts (style hashes unchanged). A `<meta name="referrer">` is also generated.
Guard: `python3 tests/headers/check_headers.py` (+ `--selftest`). Host-level items: `docs/headers-host-level.md`.
