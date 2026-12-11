# -*- coding: utf-8 -*-
"""اختبارات الخطوط: التحميل، الأدوار، الحدود الدنيا."""
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "engine"))

import config  # noqa: E402
import render as R  # noqa: E402

FONTS = ROOT / "engine" / "assets" / "fonts"
ROLES = ("headline", "detail", "detail_regular", "numbers", "numbers_medium", "latin")


class TestTypography(unittest.TestCase):
    def setUp(self):
        self.design = config.load_design()

    def test_every_role_defined(self):
        for role in ROLES:
            self.assertIn(role, self.design["fonts"], f"الدور {role} مش معرّف")

    def test_every_font_file_exists(self):
        for role, spec in self.design["fonts"].items():
            f = FONTS / spec["file"]
            self.assertTrue(f.exists(), f"ملف الخط مش موجود: {f} ({role})")
            self.assertGreater(f.stat().st_size, 10000, f"ملف خط صغير بشكل مش طبيعي: {f}")

    def test_fontbook_loads_all_roles(self):
        book = R.FontBook(self.design["fonts"], FONTS)
        self.assertEqual(book.warnings, [], book.warnings)
        for role in ROLES:
            f = book.font(role, 80)
            self.assertIsNotNone(f, role)
            self.assertGreater(f.size, 0)

    def test_headline_is_black_weight(self):
        self.assertEqual(self.design["fonts"]["headline"]["file"], "Cairo-VF.ttf")
        self.assertEqual(self.design["fonts"]["headline"]["variation"], "Black")

    def test_min_size_rules_positive(self):
        r = self.design["rules"]
        self.assertGreaterEqual(r["min_font_px"], 24)
        self.assertGreater(r["headline_min_px"], r["min_font_px"])
        self.assertGreaterEqual(r["cta_min_px"], 40)

    def test_arabic_glyphs_render(self):
        book = R.FontBook(self.design["fonts"], FONTS)
        w = R.Shaper(book, config.load_design()).width("شقتك", "headline", 100)
        self.assertGreater(w, 80)


if __name__ == "__main__":
    unittest.main()
