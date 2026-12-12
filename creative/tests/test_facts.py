# -*- coding: utf-8 -*-
import json
import unittest
from pathlib import Path

from creative.facts import Facts, is_missing, localize_numbers, numbers_in, strip_label

ROOT = Path(__file__).resolve().parents[2]


class FactsTest(unittest.TestCase):
    def setUp(self):
        self.data = json.loads((ROOT / "projects" / "example" / "project.json").read_text("utf-8"))

    def test_missing_detection(self):
        self.assertTrue(is_missing("<السعر>"))
        self.assertTrue(is_missing(""))
        self.assertTrue(is_missing(None))
        self.assertFalse(is_missing("2.4 مليون"))

    def test_localize_numbers(self):
        self.assertEqual(localize_numbers("8,000", "arabic_indic"), "٨٬٠٠٠")
        self.assertEqual(localize_numbers("2.4", "arabic_indic"), "٢٫٤")
        self.assertEqual(localize_numbers("2027", "latin"), "2027")
        self.assertEqual(localize_numbers("١٠٪", "latin"), "10%")

    def test_strip_label(self):
        self.assertEqual(strip_label("تسليم 2027"), "2027")
        self.assertEqual(strip_label("قسط 8,000"), "8,000")
        self.assertEqual(strip_label("مطور تجريبي", "المطور"), "مطور تجريبي")
        self.assertEqual(strip_label("مساحة 150 م²"), "150 م²")

    def test_no_mixed_numbering(self):
        f = Facts.from_project(self.data)
        for key, fact in f.items.items():
            if fact.display and "0" in fact.display:
                self.assertNotRegex(fact.display, r"[0-9]",
                                    f"{key} فيه أرقام لاتينية مع نظام عربي")

    def test_allowed_numbers_cover_facts(self):
        f = Facts.from_project(self.data)
        allowed = f.allowed_numbers()
        self.assertIn("2027", allowed)
        self.assertIn("8000", {a.replace(",", "") for a in allowed})

    def test_numbers_in(self):
        self.assertEqual(numbers_in("مقدم ١٠٪ و٢٠٢٧"), ["10", "2027"])

    def test_unconfirmed_numbers_block(self):
        f = Facts.from_project(self.data)
        self.assertFalse(f.numbers_confirmed)
        self.assertTrue(f.warnings)

    def test_missing_area(self):
        data = json.loads(json.dumps(self.data))
        data["project"]["areas"] = "<المساحة>"
        f = Facts.from_project(data)
        self.assertIn("area", f.missing)
        self.assertFalse(f.has("area"))


if __name__ == "__main__":
    unittest.main()
