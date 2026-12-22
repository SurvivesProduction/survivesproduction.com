#!/usr/bin/env python3
"""Regenerate the Survives Production brand kit into brand/out/.

    python3 brand/make_brand.py

Inputs : assets/logo.svg, assets/fonts/Inter.woff2
Outputs: brand/out/*.png (deterministic; no network; no timestamps).
Needs the packages in brand/requirements.txt.
"""
import io
import os
import sys
import tempfile

import cairosvg
from fontTools.ttLib import TTFont
from PIL import Image, ImageDraw, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
LOGO = os.path.join(ROOT, "assets", "logo.svg")
FONT = os.path.join(ROOT, "assets", "fonts", "Inter.woff2")
OUT = os.path.join(HERE, "out")

NAVY = (0x0A, 0x14, 0x24)
GREEN = (0x3D, 0xDC, 0x84)
RED = (0xFF, 0x5A, 0x5F)
GOLD = (0xFF, 0xBC, 0x78)
TEXT = (0xF7, 0xF8, 0xFB)

NAME = "Survives Production"
TAGLINE = "Websites and lead generation for small businesses"

# YouTube rule: text and logo must sit inside this centred box on a 2560x1440 banner.
YT_W, YT_H = 2560, 1440
SAFE_W, SAFE_H = 1546, 423
SAFE_BOX = ((YT_W - SAFE_W) // 2, (YT_H - SAFE_H) // 2,
            (YT_W - SAFE_W) // 2 + SAFE_W, (YT_H - SAFE_H) // 2 + SAFE_H)

OUTPUTS = {
    "youtube-avatar-800x800.png": (800, 800),
    "youtube-banner-2560x1440.png": (2560, 1440),
    "x-header-1500x500.png": (1500, 500),
    "linkedin-banner-1584x396.png": (1584, 396),
    "og-1200x630.png": (1200, 630),
    "favicon-32.png": (32, 32),
    "favicon-180.png": (180, 180),
    "favicon-512.png": (512, 512),
}


def load_ttf(tmpdir):
    path = os.path.join(tmpdir, "Inter.ttf")
    f = TTFont(FONT)
    f.flavor = None
    f.save(path)
    return path


class Fonts:
    def __init__(self, ttf):
        self.ttf = ttf

    def get(self, size, weight):
        f = ImageFont.truetype(self.ttf, size)
        f.set_variation_by_axes([min(32, max(14, size)), weight])  # opsz, wght
        return f


def logo_img(size):
    png = cairosvg.svg2png(url=LOGO, output_width=size, output_height=size)
    return Image.open(io.BytesIO(png)).convert("RGBA")


def text_w(font, s):
    return font.getlength(s)


def fit(fonts, s, weight, size, max_w):
    while size > 8 and text_w(fonts.get(size, weight), s) > max_w:
        size -= 2
    return fonts.get(size, weight), size


def lockup(canvas, box, fonts, name_size, logo_size, gap):
    """Logo left, name + tagline + accent bar right; whole group centred in box."""
    x0, y0, x1, y1 = box
    avail = x1 - x0
    tag_size = max(12, round(name_size * 0.36))
    name_f = fonts.get(name_size, 800)
    tag_f = fonts.get(tag_size, 500)
    tw = max(text_w(name_f, NAME), text_w(tag_f, TAGLINE))
    if logo_size + gap + tw > avail:
        raise SystemExit("lockup does not fit its box")
    gw = logo_size + gap + tw
    gx = x0 + (avail - gw) / 2
    cy = (y0 + y1) / 2
    canvas.alpha_composite(logo_img(logo_size), (round(gx), round(cy - logo_size / 2)))
    d = ImageDraw.Draw(canvas)
    tx = round(gx + logo_size + gap)
    nb = name_f.getbbox(NAME)
    tb = tag_f.getbbox(TAGLINE)
    bar_h = max(3, name_size // 18)
    sp = round(name_size * 0.28)
    block = (nb[3] - nb[1]) + sp + (tb[3] - tb[1]) + sp + bar_h
    top = round(cy - block / 2)
    d.text((tx, top - nb[1]), NAME, font=name_f, fill=TEXT)
    y = top + (nb[3] - nb[1]) + sp
    d.text((tx, y - tb[1]), TAGLINE, font=tag_f, fill=GOLD)
    y += (tb[3] - tb[1]) + sp
    seg = round(name_size * 0.9)
    for i, c in enumerate((GREEN, RED, GOLD)):
        d.rounded_rectangle((tx + i * (seg + 8), y, tx + i * (seg + 8) + seg, y + bar_h),
                            radius=bar_h // 2, fill=c)


def new_canvas(w, h):
    return Image.new("RGBA", (w, h), NAVY + (255,))


def make_avatar(fonts):
    c = new_canvas(800, 800)
    c.alpha_composite(logo_img(560), (120, 120))  # padding survives YouTube's circle crop
    return c


def make_banner(fonts):
    c = new_canvas(YT_W, YT_H)
    lockup(c, SAFE_BOX, fonts, name_size=110, logo_size=260, gap=48)
    return c


def make_x(fonts):
    c = new_canvas(1500, 500)
    lockup(c, (60, 0, 1440, 500), fonts, name_size=88, logo_size=220, gap=40)
    return c


def make_linkedin(fonts):
    c = new_canvas(1584, 396)
    lockup(c, (60, 0, 1524, 396), fonts, name_size=84, logo_size=190, gap=40)
    return c


def make_og(fonts):
    c = new_canvas(1200, 630)
    lockup(c, (60, 0, 1140, 630), fonts, name_size=72, logo_size=230, gap=40)
    return c


def make_favicon(size):
    def make(fonts):
        if size == 32:  # transparent corners
            return logo_img(32)
        c = new_canvas(size, size)
        c.alpha_composite(logo_img(size), (0, 0))
        return c
    return make


MAKERS = {
    "youtube-avatar-800x800.png": make_avatar,
    "youtube-banner-2560x1440.png": make_banner,
    "x-header-1500x500.png": make_x,
    "linkedin-banner-1584x396.png": make_linkedin,
    "og-1200x630.png": make_og,
    "favicon-32.png": make_favicon(32),
    "favicon-180.png": make_favicon(180),
    "favicon-512.png": make_favicon(512),
}


def save(img, path, keep_alpha):
    if not keep_alpha:
        img = img.convert("RGB")
    img.save(path, "PNG", optimize=False)


def main(out_dir=OUT):
    os.makedirs(out_dir, exist_ok=True)
    with tempfile.TemporaryDirectory() as tmp:
        fonts = Fonts(load_ttf(tmp))
        for name, maker in MAKERS.items():
            img = maker(fonts)
            assert img.size == OUTPUTS[name], (name, img.size)
            save(img, os.path.join(out_dir, name), keep_alpha=(name == "favicon-32.png"))
            print("wrote", os.path.join(os.path.relpath(out_dir, ROOT), name), "%dx%d" % img.size)


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else OUT)
