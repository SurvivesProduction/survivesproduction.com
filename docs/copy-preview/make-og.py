#!/usr/bin/env python3
"""Re-make the Survives Production share image (og.png, 1200x630).

assets/og.png has no source in the repo, so this redraws it from what the
rendered PNG shows: navy field with a 60px grid, red bar on the left, badge +
"SURVIVES PRODUCTION" wordmark in JetBrains Mono, a heavy wide Archivo
headline (last line green), a rule, and five chips.

Usage:  python3 docs/copy-preview/make-og.py            # writes both options
Needs:  Pillow, fontTools + brotli (pip), npm (for the Archivo font), and
        JetBrains Mono (system font, or JETBRAINS_MONO=/path/to.ttf).
Archivo (SIL OFL) is fetched with `npm pack @fontsource-variable/archivo`
into a cache dir and converted woff2 -> ttf. Override with ARCHIVO_TTF=...
"""
import os
import subprocess
import sys
import tarfile
import tempfile
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

W, H = 1200, 630
BG, GRID, RED = (14, 26, 43), (21, 36, 57), (240, 84, 90)
INK, GREEN, DIM = (233, 238, 244), (63, 212, 141), (152, 170, 192)
LINE, BADGE = (35, 56, 83), (19, 35, 58)
CHIPS = ["Websites", "Hosting", "Security", "Automation", "Maintenance"]
OPTIONS = {
    "option-a": "Production support for AI agents and automations.",
    "option-b": "Your AI agent works in the demo. We keep it working in production.",
}
LEFT, RIGHT = 80, 1120
SS = 2  # supersample factor for smooth edges


def archivo_ttf():
    if os.environ.get("ARCHIVO_TTF"):
        return os.environ["ARCHIVO_TTF"]
    cache = Path(tempfile.gettempdir()) / "sp-og-fonts"
    ttf = cache / "Archivo-var.ttf"
    if ttf.exists():
        return str(ttf)
    cache.mkdir(parents=True, exist_ok=True)
    subprocess.run(["npm", "pack", "@fontsource-variable/archivo"], cwd=cache, check=True,
                   stdout=subprocess.DEVNULL)
    tgz = next(cache.glob("fontsource-variable-archivo-*.tgz"))
    with tarfile.open(tgz) as t:
        member = t.getmember("package/files/archivo-latin-wdth-normal.woff2")
        member.name = "archivo.woff2"
        t.extract(member, cache)
    from fontTools.ttLib import TTFont
    f = TTFont(cache / "archivo.woff2")
    f.flavor = None
    f.save(ttf)
    return str(ttf)


def mono_ttf():
    p = os.environ.get("JETBRAINS_MONO", "/usr/share/fonts/truetype/jetbrains-mono/JetBrainsMono-Medium.ttf")
    if not Path(p).exists():
        sys.exit("JetBrains Mono not found; set JETBRAINS_MONO=/path/to.ttf")
    return p


def display(path, size):
    f = ImageFont.truetype(path, size)
    f.set_variation_by_axes([850, 112])  # wght, wdth (order from fvar: wght, wdth)
    return f


def wrap(draw, text, font, maxw):
    lines, cur = [], ""
    for word in text.split():
        t = (cur + " " + word).strip()
        if draw.textlength(t, font=font) <= maxw or not cur:
            cur = t
        else:
            lines.append(cur)
            cur = word
    lines.append(cur)
    return lines


def check(d, x, y, s, color):
    d.line([(x, y + 0.55 * s), (x + 0.38 * s, y + 0.9 * s), (x + s, y + 0.1 * s)],
           fill=color, width=max(2, int(s * 0.2)), joint="curve")


def render(headline, out):
    S = SS
    im = Image.new("RGB", (W * S, H * S), BG)
    d = ImageDraw.Draw(im)
    for x in range(60, W, 60):
        d.line([(x * S, 0), (x * S, H * S)], fill=GRID, width=S)
    for y in range(0, H, 60):
        d.line([(0, y * S), (W * S, y * S)], fill=GRID, width=S)
    d.rectangle([0, 0, 10 * S - 1, H * S], fill=RED)

    # badge + wordmark
    d.rounded_rectangle([80 * S, 72 * S, 136 * S, 128 * S], radius=10 * S, fill=BADGE, outline=LINE, width=2 * S)
    check(d, 98 * S, 91 * S, 20 * S, GREEN)
    mono = ImageFont.truetype(mono_ttf(), 26 * S)
    x = 155 * S  # wordmark is letter-spaced (~+3px per glyph)
    for ch in "SURVIVES PRODUCTION":
        d.text((x, 101 * S), ch, font=mono, fill=INK, anchor="lm")
        x += d.textlength(ch, font=mono) + 3 * S

    # headline: largest size whose wrap fits 3 lines inside the block
    path = archivo_ttf()
    top, bottom = 180, 460
    for size in range(110, 40, -2):
        f = display(path, size * S)
        lines = wrap(d, headline, f, (RIGHT - LEFT) * S)
        lh = int(size * 0.98)
        if len(lines) <= 3 and lh * len(lines) <= bottom - top:
            break
    y0 = top + ((bottom - top) - lh * len(lines)) // 2
    for i, ln in enumerate(lines):
        col = GREEN if i == len(lines) - 1 else INK
        d.text((LEFT * S, (y0 + i * lh) * S), ln, font=f, fill=col, anchor="la")

    # rule + chips
    d.line([(LEFT * S, 507 * S), (RIGHT * S, 507 * S)], fill=LINE, width=2 * S)
    cf = ImageFont.truetype(mono_ttf(), 24 * S)
    x = LEFT
    for c in CHIPS:
        check(d, x * S, 543 * S, 16 * S, GREEN)
        d.text(((x + 28) * S, 552 * S), c, font=cf, fill=DIM, anchor="lm")
        x += 28 + int(d.textlength(c, font=cf) / S) + 30
    im = im.resize((W, H), Image.LANCZOS)
    # palette-quantise: flat colours, keeps files small (well under 100 KB)
    im.quantize(colors=48, method=Image.Quantize.MEDIANCUT, dither=Image.Dither.NONE).save(
        out, optimize=True)
    return lines, size


if __name__ == "__main__":
    here = Path(__file__).parent
    for name, text in OPTIONS.items():
        lines, size = render(text, here / name / "og.png")
        print(name, size, lines)
