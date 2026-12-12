# -*- coding: utf-8 -*-
"""P0-3 — تلات عيوب كانت بتعدّي: traceback من preflight، لوجو ناقص، رقم مش موحّد."""
import json
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "engine"))

import config  # noqa: E402
import preflight  # noqa: E402
import validator  # noqa: E402

# أرقام وهمية للاختبار فقط: كل الأرقام بعد البادئة أصفار.
PHONE_LOCAL = "010" + "0000" + "0000"
PHONE_ALT = "011" + "0000" + "0000"
PHONE_SPACED = "010" + " " + "0000" + " " + "0000"
PHONE_DASHED = "010" + "-" + "0000" + "-" + "0000"

FIXTURE = ROOT / "engine" / "tests" / "fixtures" / "project-confirmed.json"
BAD_NUMBERS = {
    "أرقام عربية": "\u0660\u0661\u0660\u0660\u0660\u0660\u0660\u0660\u0660\u0660\u0660",
    "مسافات": PHONE_SPACED,
    "شرطات": PHONE_DASHED,
}


def project():
    return config.load(FIXTURE)


def write(tmpdir, p):
    f = Path(tmpdir) / "p.json"
    f.write_text(json.dumps(p, ensure_ascii=False), encoding="utf-8")
    return f


def check(rep, cid):
    return [c for c in rep.checks if c["id"] == cid][0]


class TestPreflightNoTraceback(unittest.TestCase):
    """preflight كان بيقع بـValueError من config.compose على رقم عربي أو مسافات."""

    def test_bad_number_blocks_instead_of_crashing(self):
        for why, value in BAD_NUMBERS.items():
            for preview in (False, True):
                with self.subTest(why=why, preview=preview), tempfile.TemporaryDirectory() as t:
                    p = project()
                    p["contact"]["whatsapp"] = value
                    code, s = preflight.run(write(t, p), out_dir=str(Path(t) / "out"),
                                            preview=preview)
                    self.assertEqual(code, 2, f"{why}: لازم يمنع بكود 2")
                    self.assertTrue(s.get("blocked"), why)
                    if preview:
                        # في المعاينة الفحص مش بيمنع، فالإنتاج بيوصل لـcompose
                        self.assertIn("compose_error", s, why)
                    self.assertFalse(s.get("files"), "ممنوع إنتاج ملفات في حالة الرفض")
                    self.assertTrue((Path(t) / "out" / "summary.json").exists())

    def test_good_number_still_renders(self):
        with tempfile.TemporaryDirectory() as t:
            code, s = preflight.run(FIXTURE, out_dir=str(Path(t) / "out"))
            self.assertEqual(code, 0, s.get("compose_error"))
            self.assertEqual(len(list((Path(t) / "out").glob("*.png"))), 4)


class TestMissingLogoBlocksProduction(unittest.TestCase):
    def test_missing_logo_is_a_failure(self):
        p = project()
        p["brand"]["logo"] = "projects/okardia-gardens/assets/cs-logo.png"
        rep = validator.validate(p, config.load_design(), root=ROOT)
        self.assertEqual(check(rep, "logo")["status"], "fail")
        self.assertFalse(rep.production_ready)

    def test_no_logo_field_at_all_is_a_failure(self):
        p = project()
        p["brand"].pop("logo", None)
        p["assets"].pop("logo", None)
        rep = validator.validate(p, config.load_design(), root=ROOT)
        self.assertEqual(check(rep, "logo")["status"], "fail")
        self.assertFalse(rep.production_ready)

    def test_preflight_blocks_a_project_without_a_logo(self):
        p = project()
        p["brand"]["logo"] = "projects/okardia-gardens/assets/cs-logo.png"
        with tempfile.TemporaryDirectory() as t:
            code, s = preflight.run(write(t, p), out_dir=str(Path(t) / "out"))
            self.assertEqual(code, 2)
            self.assertTrue(s.get("blocked"))

    def test_existing_logo_still_passes(self):
        rep = validator.validate(project(), config.load_design(), root=ROOT)
        self.assertEqual(check(rep, "logo")["status"], "pass")


class TestContactUnified(unittest.TestCase):
    def test_phone_only_project_is_used(self):
        p = project()
        p["contact"]["whatsapp"] = ""
        p["contact"]["phone"] = PHONE_LOCAL
        tpl = config.compose(p, config.load_design(), ROOT)
        self.assertEqual(tpl["content"]["phone"], PHONE_LOCAL)
        self.assertEqual(tpl["content"]["phone_operational"], PHONE_LOCAL)
        rep = validator.validate(p, config.load_design(), root=ROOT)
        self.assertEqual(check(rep, "phone_operational")["status"], "pass")

    def test_whatsapp_wins_when_both_are_set(self):
        p = project()
        p["contact"]["whatsapp"] = PHONE_ALT
        p["contact"]["phone"] = PHONE_LOCAL
        self.assertEqual(config.contact_number(p), PHONE_ALT)

    def test_empty_both_returns_empty(self):
        p = project()
        p["contact"]["whatsapp"] = ""
        p["contact"]["phone"] = ""
        self.assertEqual(config.contact_number(p), "")

    def test_cta_asking_for_contact_without_number_fails(self):
        for cta in ("كلمنا واتساب", "اتصل بنا", "للتواصل اضغط"):
            with self.subTest(cta=cta):
                p = project()
                p["contact"]["whatsapp"] = ""
                p["contact"]["phone"] = ""
                p["content"]["cta"] = cta
                rep = validator.validate(p, config.load_design(), root=ROOT)
                self.assertEqual(check(rep, "phone_operational")["status"], "fail", cta)
                self.assertFalse(rep.production_ready)

    def test_cta_without_contact_and_without_number_passes(self):
        p = project()
        p["contact"]["whatsapp"] = ""
        p["contact"]["phone"] = ""
        p["content"]["cta"] = "اعرف أكتر"
        rep = validator.validate(p, config.load_design(), root=ROOT)
        self.assertEqual(check(rep, "phone_operational")["status"], "pass")

    def test_cta_with_contact_and_valid_number_passes(self):
        p = project()
        p["contact"]["whatsapp"] = ""
        p["contact"]["phone"] = PHONE_LOCAL
        p["content"]["cta"] = "كلمنا واتساب"
        rep = validator.validate(p, config.load_design(), root=ROOT)
        self.assertEqual(check(rep, "phone_operational")["status"], "pass")


if __name__ == "__main__":
    unittest.main()
