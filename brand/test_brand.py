import os
import re
import struct
import sys
import tempfile
import unittest

from PIL import Image, ImageChops

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import make_brand  # noqa: E402

OUT = os.path.join(HERE, "out")
NAVY = make_brand.NAVY
SAFE = make_brand.SAFE_BOX
# The forbidden two-letter word, assembled so this file does not contain it itself.
FORBIDDEN = re.compile(r"\b" + "A" + "I" + r"\b", re.IGNORECASE)


def png_size(path):
    with open(path, "rb") as f:
        head = f.read(24)
    assert head[:8] == b"\x89PNG\r\n\x1a\n", "not a PNG: " + path
    assert head[12:16] == b"IHDR"
    return struct.unpack(">II", head[16:24])


def outside_safe_violations(img, box=SAFE, bg=NAVY):
    """Count pixels outside `box` that differ from the plain background fill."""
    img = img.convert("RGB")
    w, h = img.size
    px = img.load()
    x0, y0, x1, y1 = box
    bad = 0
    for y in range(h):
        inside_y = y0 <= y < y1
        for x in range(w):
            if inside_y and x0 <= x < x1:
                continue
            if px[x, y] != bg:
                bad += 1
    return bad


class OutputsTest(unittest.TestCase):
    def test_every_output_exists_with_exact_size(self):
        for name, size in make_brand.OUTPUTS.items():
            p = os.path.join(OUT, name)
            self.assertTrue(os.path.isfile(p), name)
            self.assertEqual(png_size(p), size, name)

    def test_no_stray_outputs(self):
        self.assertEqual(sorted(os.listdir(OUT)), sorted(make_brand.OUTPUTS))

    def test_safe_box_is_centred_1546x423(self):
        x0, y0, x1, y1 = SAFE
        self.assertEqual((x1 - x0, y1 - y0), (1546, 423))
        self.assertEqual(x0, 2560 - x1)
        self.assertLessEqual(abs(y0 - (1440 - y1)), 1)  # 1440-423 is odd

    def test_banner_content_only_inside_safe_area(self):
        img = Image.open(os.path.join(OUT, "youtube-banner-2560x1440.png"))
        self.assertEqual(outside_safe_violations(img), 0)
        # and the safe area is not empty
        inner = img.convert("RGB").crop(SAFE)
        self.assertTrue(any(p != NAVY for p in inner.getdata()))

    def test_negative_control_detects_pixel_outside_safe_area(self):
        img = Image.open(os.path.join(OUT, "youtube-banner-2560x1440.png")).convert("RGB")
        img.putpixel((SAFE[0] - 1, SAFE[1] + 10), make_brand.TEXT)  # one px left of the box
        self.assertEqual(outside_safe_violations(img), 1)
        img2 = Image.new("RGB", (2560, 1440), NAVY)
        img2.putpixel((5, 5), make_brand.RED)
        self.assertGreater(outside_safe_violations(img2), 0)

    def test_background_is_brand_navy(self):
        for name in ("og-1200x630.png", "youtube-avatar-800x800.png"):
            img = Image.open(os.path.join(OUT, name)).convert("RGB")
            self.assertEqual(img.getpixel((2, 2)), NAVY, name)

    def test_no_forbidden_word_in_text_files_or_names(self):
        hits = []
        for root, _, files in os.walk(HERE):
            if "__pycache__" in root:
                continue
            for f in files:
                if FORBIDDEN.search(f):
                    hits.append(f)
                if f.endswith(".png"):
                    continue
                with open(os.path.join(root, f), encoding="utf-8") as fh:
                    if FORBIDDEN.search(fh.read()):
                        hits.append(os.path.join(root, f))
        self.assertEqual(hits, [])

    def test_forbidden_word_negative_control(self):
        self.assertTrue(FORBIDDEN.search("an " + "A" + "I" + " tool"))
        self.assertFalse(FORBIDDEN.search("maintain said again"))


def same_pixels(path_a, path_b):
    a = Image.open(path_a).convert("RGBA")
    b = Image.open(path_b).convert("RGBA")
    return a.size == b.size and ImageChops.difference(a, b).getbbox(alpha_only=False) is None


class DeterminismTest(unittest.TestCase):
    def _regen_twice(self):
        import contextlib
        import io
        a = tempfile.TemporaryDirectory()
        b = tempfile.TemporaryDirectory()
        with contextlib.redirect_stdout(io.StringIO()):
            make_brand.main(a.name)
            make_brand.main(b.name)
        return a, b

    def test_two_runs_same_environment_byte_identical(self):
        a, b = self._regen_twice()
        with a, b:
            for name in make_brand.OUTPUTS:
                self.assertEqual(open(os.path.join(a.name, name), "rb").read(),
                                 open(os.path.join(b.name, name), "rb").read(), name)

    def test_regenerated_pixels_match_committed(self):
        # Pixels, not bytes: cairo/zlib builds differ across machines.
        a, b = self._regen_twice()
        with a, b:
            for name in make_brand.OUTPUTS:
                self.assertTrue(same_pixels(os.path.join(a.name, name), os.path.join(OUT, name)),
                                "committed " + name)

    def test_negative_control_one_pixel_difference_is_caught(self):
        with tempfile.TemporaryDirectory() as d:
            src = os.path.join(OUT, "og-1200x630.png")
            img = Image.open(src).convert("RGBA")
            x = os.path.join(d, "x.png")
            img.save(x)
            self.assertTrue(same_pixels(src, x))  # control: identical pixels pass
            img.putpixel((3, 3), (NAVY[0] + 1, NAVY[1], NAVY[2], 255))  # off by 1 in one channel
            y = os.path.join(d, "y.png")
            img.save(y)
            self.assertFalse(same_pixels(src, y))


if __name__ == "__main__":
    unittest.main()
