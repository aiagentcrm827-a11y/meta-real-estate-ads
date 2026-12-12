# -*- coding: utf-8 -*-
"""اختبارات نظام الأرقام — النظامان معًا، ومنع الخلط على كل النصوص المرسومة."""
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "engine"))

import numbering as N  # noqa: E402


class TestArabicIndic(unittest.TestCase):
    def test_integer(self):
        self.assertEqual(N.format_number(2400000, "arabic_indic"), "٢٬٤٠٠٬٠٠٠")

    def test_decimal_separator(self):
        # العيب المكتشف: الفاصل العشري كان يفضل "."
        self.assertEqual(N.format_number(2400000.5, "arabic_indic"), "٢٬٤٠٠٬٠٠٠٫٥")

    def test_decimal_only(self):
        self.assertEqual(N.format_number(0.75, "arabic_indic"), "٠٫٧٥")

    def test_negative(self):
        self.assertEqual(N.format_number(-8000, "arabic_indic"), "-٨٬٠٠٠")

    def test_negative_decimal(self):
        self.assertEqual(N.format_number(-1234.5, "arabic_indic"), "-١٬٢٣٤٫٥")

    def test_percent(self):
        self.assertEqual(N.format_percent(10, "arabic_indic"), "١٠٪")

    def test_area(self):
        self.assertEqual(N.format_measure(141, "م²", "arabic_indic"), "١٤١ م²")

    def test_currency(self):
        self.assertEqual(N.format_currency(2400000, "جنيه", "arabic_indic"), "٢٬٤٠٠٬٠٠٠ جنيه")

    def test_rounding(self):
        self.assertEqual(N.format_number(1234.567, "arabic_indic", decimals=1), "١٬٢٣٤٫٦")


class TestLatin(unittest.TestCase):
    def test_integer(self):
        self.assertEqual(N.format_number(2400000, "latin"), "2,400,000")

    def test_decimal(self):
        self.assertEqual(N.format_number(2400000.5, "latin"), "2,400,000.5")

    def test_negative(self):
        self.assertEqual(N.format_number(-8000, "latin"), "-8,000")

    def test_percent(self):
        self.assertEqual(N.format_percent(10, "latin"), "10%")

    def test_area(self):
        self.assertEqual(N.format_measure(141, "م²", "latin"), "141 م²")

    def test_currency(self):
        self.assertEqual(N.format_currency(2400000, "جنيه", "latin"), "2,400,000 جنيه")

    def test_no_arabic_indic_leak(self):
        out = N.format_number(2400000.5, "latin")
        self.assertNotIn("\u066b", out)
        self.assertNotIn("\u066c", out)


class TestNoConversion(unittest.TestCase):
    """نصوص مش المفروض تتحوّل لازم تفضل زي ما هي."""

    def test_non_numeric_rejected(self):
        for bad in ("شقة", "CS2", "2026-12-12", ""):
            with self.assertRaises(TypeError):
                N.format_number(bad, "arabic_indic")

    def test_bool_rejected(self):
        with self.assertRaises(TypeError):
            N.format_number(True, "arabic_indic")

    def test_unknown_system(self):
        with self.assertRaises(ValueError):
            N.format_number(1, "english")

    def test_unit_text_untouched(self):
        self.assertEqual(N.format_measure(141, "م²", "arabic_indic"), "١٤١ م²")
        self.assertEqual(N.format_measure(141, "م²", "latin"), "141 م²")

    def test_latin_word_inside_arabic_untouched(self):
        line = "مشروع CS Real Estate"
        self.assertEqual(N.detect_systems(line), set())


class TestMixing(unittest.TestCase):
    def test_detects_both(self):
        self.assertEqual(N.detect_systems("السعر ٢٬٤٠٠٬٠٠٠ و 141 متر"), {"arabic_indic", "latin"})

    def test_clean_arabic(self):
        self.assertEqual(N.detect_systems("السعر ٢٬٤٠٠٬٠٠٠ جنيه"), {"arabic_indic"})

    def test_assert_fails_on_mixed(self):
        with self.assertRaises(ValueError):
            N.assert_single_system(["السعر ٢٬٤٠٠٬٠٠٠", "المساحة 141 م²"], "arabic_indic")

    def test_assert_all_drawn_texts(self):
        """كل النصوص اللي هتُرسم في إعلان واحد — مش عينة."""
        texts = [
            N.format_currency(2400000, "جنيه", "arabic_indic"),
            N.format_measure(141, "م²", "arabic_indic"),
            N.format_percent(10, "arabic_indic"),
            "أوكارديا جاردنز · العبور",
            "اعرف السعر على واتساب",
            N.format_number(int("111" + "000" + "0000"), "arabic_indic"),
        ]
        self.assertTrue(N.assert_single_system(texts, "arabic_indic"))

    def test_assert_all_drawn_texts_latin(self):
        texts = [
            N.format_currency(2400000, "جنيه", "latin"),
            N.format_measure(141, "m²", "latin"),
            N.format_percent(10, "latin"),
            "Okardia Gardens",
        ]
        self.assertTrue(N.assert_single_system(texts, "latin"))


if __name__ == "__main__":
    unittest.main()
