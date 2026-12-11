# -*- coding: utf-8 -*-
"""اختبارات RTL والنص المختلط والأرقام."""
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "engine"))

import config  # noqa: E402
import render as R  # noqa: E402


def build(fmt_id="1x1"):
    project = config.load(ROOT / "engine" / "tests" / "fixtures" / "project-confirmed.json")
    design = config.load_design()
    tpl = config.compose(project, design, ROOT)
    fmt = [f for f in tpl["formats"] if f["id"] == fmt_id][0]
    book = R.FontBook(tpl["fonts"], ROOT / tpl["fonts_dir"])
    return R.Renderer(tpl, fmt, book, tpl["assets"])


class TestRTL(unittest.TestCase):
    def test_split_photo_left_text_right(self):
        r = build("1x1")
        text_box, photo_box = r.composition()
        self.assertEqual(photo_box[0], 0, "الصورة لازم تبدأ من الشمال (x=0)")
        self.assertGreater(text_box[0], photo_box[2] - 1, "النص لازم يكون على يمين الصورة")
        side, _, _, _ = r.safe()
        self.assertEqual(text_box[2], r.W - side)

    def test_stacked_bottom_photo_below_text(self):
        r = build("9x16")
        text_box, photo_box = r.composition()
        self.assertGreater(photo_box[1], text_box[1])
        self.assertLessEqual(text_box[3], photo_box[1], "مفيش تداخل بين النص والصورة")

    def test_mixed_arabic_latin_measures(self):
        book = R.FontBook(config.load_design()["fonts"], ROOT / "engine" / "assets" / "fonts")
        sh = R.Shaper(book, config.load_design())
        w_ar = sh.width("شقتك", "headline", 100)
        w_mixed = sh.width("شقتك 150 م²", "headline", 100)
        self.assertGreater(w_mixed, w_ar, "النص المختلط لازم يكون أعرض من العربي لوحده")

    def test_numbers_not_broken(self):
        book = R.FontBook(config.load_design()["fonts"], ROOT / "engine" / "assets" / "fonts")
        sh = R.Shaper(book, config.load_design())
        w = sh.width("2,400,000 جنيه", "detail", 60)
        self.assertGreater(w, 0)
        self.assertGreater(w, sh.width("2,400,000", "detail", 60))

    def test_disclaimer_drawn_on_every_format(self):
        for fid in ("1x1", "4x5", "9x16", "16x9"):
            r = build(fid)
            r.render()
            line = [l for l in r.report["lines"] if l["field"] == "disclaimer"]
            self.assertTrue(line, f"{fid}: الإفصاح مش اترسم")
            self.assertGreater(line[0]["px"], 0)


if __name__ == "__main__":
    unittest.main()
