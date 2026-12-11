# -*- coding: utf-8 -*-
"""اختبارات الفاليديتور — كل فحص بيتأكد من نتيجته الفعلية."""
import copy
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "engine"))

import config  # noqa: E402
import validator  # noqa: E402

CONFIRMED = ROOT / "engine" / "tests" / "fixtures" / "project-confirmed.json"
NO_NUMBERS = ROOT / "engine" / "tests" / "fixtures" / "project-no-numbers.json"


def ids(rep, status):
    return [c["id"] for c in rep.checks if c["status"] == status]


class TestValidator(unittest.TestCase):
    def test_confirmed_project_passes(self):
        rep = validator.validate(config.load(CONFIRMED), root=ROOT)
        self.assertTrue(rep.production_ready, rep.as_dict())
        self.assertEqual(ids(rep, "fail"), [])

    def test_unconfirmed_numbers_block_production(self):
        p = config.load(CONFIRMED)
        p["provenance"]["numbers_confirmed_by_developer"] = False
        rep = validator.validate(p, root=ROOT)
        self.assertFalse(rep.production_ready)
        self.assertIn("numbers", ids(rep, "fail"))

    def test_no_numeric_fields_still_passes(self):
        rep = validator.validate(config.load(NO_NUMBERS), root=ROOT)
        self.assertTrue(rep.production_ready, rep.as_dict())

    def test_missing_required_field_fails(self):
        p = config.load(CONFIRMED)
        del p["content"]["cta"]
        rep = validator.validate(p, root=ROOT)
        self.assertIn("required", ids(rep, "fail"))

    def test_bad_hex_fails(self):
        p = config.load(CONFIRMED)
        p["brand"]["colors"] = {"accent": "orange"}
        rep = validator.validate(p, root=ROOT)
        self.assertIn("hex", ids(rep, "fail"))

    def test_low_contrast_fails(self):
        p = config.load(CONFIRMED)
        p["brand"]["colors"] = {"base": "#777777", "secondary": "#888888"}
        rep = validator.validate(p, root=ROOT)
        self.assertIn("contrast", ids(rep, "fail"))

    def test_missing_photo_fails(self):
        p = config.load(CONFIRMED)
        p["assets"]["photo"] = "engine/assets/placeholders/nope.jpg"
        rep = validator.validate(p, root=ROOT)
        self.assertIn("photo", ids(rep, "fail"))

    def test_placeholder_data_fails(self):
        p = config.load(CONFIRMED)
        p["content"]["headline_word"] = "<الكلمة البطلة>"
        rep = validator.validate(p, root=ROOT)
        self.assertIn("placeholders", ids(rep, "fail"))

    def test_rendering_without_disclosure_fails(self):
        p = config.load(CONFIRMED)
        p["assets"]["photo_source"] = "rendering"
        p["content"]["disclaimer"] = ""
        rep = validator.validate(p, root=ROOT)
        self.assertIn("disclosure", ids(rep, "fail"))

    def test_bad_enum_fails(self):
        p = config.load(CONFIRMED)
        p["project"]["type"] = "spaceship"
        rep = validator.validate(p, root=ROOT)
        self.assertIn("schema", ids(rep, "fail"))

    def test_contrast_math(self):
        self.assertAlmostEqual(validator.contrast("#FFFFFF", "#000000"), 21.0, places=1)
        self.assertAlmostEqual(validator.contrast("#F6F1E7", "#17352A"), 11.81, places=1)
        self.assertAlmostEqual(validator.contrast("#3F6B4E", "#17352A"), 2.17, places=1)

    def test_report_has_all_checks(self):
        """14 فحص من البرومبت §10 + فحص placeholders إضافي."""
        rep = validator.validate(config.load(CONFIRMED), root=ROOT)
        got = [c["id"] for c in rep.checks]
        for cid in ("required", "schema", "photo", "logo", "fonts", "hex", "contrast",
                    "font_sizes", "margins", "text_fit", "formats", "numbers", "claims",
                    "disclosure", "placeholders"):
            self.assertIn(cid, got)
        # 15 فحص أصلي + فحص نظام الأرقام + فحص الرقم التشغيلي (17)
        self.assertEqual(len(got), 17)


if __name__ == "__main__":
    unittest.main()
