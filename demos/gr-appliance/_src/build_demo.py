"""Build the G&R demo: kit build, then a small post-process that stays inside examples/gr-demo/.

The kit has no noindex, no custom footer text and no hero call button, so this script adds them
to the built pages (kit/ is not edited), then re-runs the kit's own lint on every page.

Run from the repo root: python3 examples/gr-demo/build_demo.py
"""
import re
import shutil
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent.parent
sys.path.insert(0, str(ROOT))

from kit import build as kit_build  # noqa: E402
from kit.lint import lint_html  # noqa: E402

FOOTER_TEXT = "Demo for George \u2014 not live"
NOINDEX = '<meta name="robots" content="noindex, nofollow">'
EXTRA_CSS = """
/* gr-demo additions: phone-first tap targets and demo form layout */
.button { min-height: 3rem; line-height: 1.5rem; }
.demo-form input[type=text], .demo-form input[type=tel], .demo-form select, .demo-form textarea { width: 100%; max-width: 28rem; padding: 0.6rem; font: inherit; }
.demo-form fieldset { border: 1px dashed var(--line); margin: 0 0 1rem; padding: 0.5rem 1rem; }
.demo-form label { display: inline-block; padding: 0.4rem 1rem 0.4rem 0; }
.demo-form button[disabled] { opacity: 0.6; cursor: not-allowed; }
.demo-note { font-weight: 700; }
"""


def main(out=None):
    out = Path(out) if out else HERE / "dist"
    kit_build.build(HERE / "site.json", out, booking_dir=HERE / "booking-fragment")
    import json
    phone = json.loads((HERE / "site.json").read_text(encoding="utf-8"))["phone"]
    tel = "".join(c for c in phone if c.isdigit() or c == "+")
    problems = []
    for page in sorted(out.glob("*.html")):
        html = page.read_text(encoding="utf-8")
        html = html.replace("</head>", NOINDEX + "\n</head>", 1)
        html = html.replace("</div></footer>", f'<p class="demo-note">{FOOTER_TEXT}</p>\n</div></footer>', 1)
        if page.name == "index.html":
            old = '<p><a class="button" href="contact.html">Contact us</a></p>'
            assert old in html, "hero button markup changed in kit"
            html = html.replace(
                old,
                f'<p><a class="button" href="tel:{tel}">Tap to call [confirm with George]</a></p>\n'
                '<p><a href="contact.html">Request service or see the booking preview</a></p>')
        page.write_text(html, encoding="utf-8")
        problems += lint_html(page.name, html, "grappliance.com")
    with (out / "assets" / "style.css").open("a", encoding="utf-8") as f:
        f.write(EXTRA_CSS)
    (out / "robots.txt").write_text("User-agent: *\nDisallow: /\n", encoding="utf-8")
    sm = out / "sitemap.xml"
    if sm.exists():
        sm.unlink()
    if problems:
        print("\n".join(problems), file=sys.stderr)
        return 1
    print(f"built {len(list(out.glob('*.html')))} pages in {out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
