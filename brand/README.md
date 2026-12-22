# Survives Production brand kit

Everything in `out/` is generated from `assets/logo.svg` and `assets/fonts/Inter.woff2`
(Inter, variable). Do not edit the PNGs by hand.

## Regenerate

```
pip install -r brand/requirements.txt
python3 brand/make_brand.py
python3 -m unittest discover -s brand -p 'test_*.py'
```

Output is deterministic (running twice gives byte-identical files) and needs no network.
`cairosvg` needs the system Cairo library.

## Files (exact pixel sizes)

| File | Size | Use |
|---|---|---|
| `out/youtube-avatar-800x800.png` | 800x800 | YouTube channel picture (logo padded for the circle crop) |
| `out/youtube-banner-2560x1440.png` | 2560x1440 | YouTube channel banner |
| `out/x-header-1500x500.png` | 1500x500 | X profile header |
| `out/linkedin-banner-1584x396.png` | 1584x396 | LinkedIn profile banner |
| `out/og-1200x630.png` | 1200x630 | Social share image (Open Graph) |
| `out/favicon-32.png` | 32x32 | Browser tab icon (transparent corners) |
| `out/favicon-180.png` | 180x180 | Touch icon (navy square) |
| `out/favicon-512.png` | 512x512 | Large app icon (navy square) |

## Platform rules versus our choices

Platform rules:
- YouTube banner is 2560x1440, and text and logo must sit inside the central
  1546x423 safe area (x 507-2053, y 508-931 here). The test checks that every pixel
  outside that box is the plain navy fill.
- The sizes of the avatar, X header, LinkedIn banner and OG image follow each
  platform's published recommendation as we understand it (unverified, check first
  against each platform's current help page).

Our choices:
- Colours: navy `#0a1424`, green `#3ddc84`, red `#ff5a5f`, gold `#ffbc78`, text `#f7f8fb`.
- Layout (logo left, name, tagline in gold, three accent bars), font weights and sizes.
- Favicon sizes 32/180/512, and which of them are transparent.
- Wording: the name "Survives Production" and the tagline
  "Websites and lead generation for small businesses".
