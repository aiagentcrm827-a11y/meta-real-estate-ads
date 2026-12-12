# -*- coding: utf-8 -*-
"""مكتبة خطوط الدِسبلاي — حراسة القاعدة، مش حراسة الشكل.

القاعدة اللي بتحرسها الاختبارات دي:
  • كل خط في المكتبة مسجّل برخصته ومصدره الرسمي.
  • مفيش خط محظور دخل المكتبة (بانوراما نسخ وأمثاله).
  • المكتبة **مش موصولة** بأي قالب: كل القوالب والـdefault لسه على خطوط المحرك.
  • السكريبت والمكتبة متطابقين: كل ملف في fonts.json بيتحمّل في fetch_fonts.sh.

الاختبارات مش بتفتح ملفات الخطوط نفسها، فبتشتغل قبل التحميل وبدون إنترنت.
"""
import json
import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
FONTS_DIR = ROOT / "engine" / "assets" / "fonts"
REGISTRY = FONTS_DIR / "display" / "fonts.json"
FETCH = FONTS_DIR / "fetch_fonts.sh"

# خطوط المحرك المسموح إن القوالب تشاور عليها (مفيش خط مكتبة بينهم)
ENGINE_FILES = {"Cairo-VF.ttf", "Amiri-Bold.ttf", "Amiri-Regular.ttf", "Alexandria-var.ttf"}
BANNED = {"NT Panorama Naskh", "Panorama Naskh", "Palestine", "Momken"}


def designs():
    return ([ROOT / "engine" / "templates" / "design-template.json"]
            + sorted((ROOT / "templates").glob("*/*/design.json")))


class TestRegistry(unittest.TestCase):
    def setUp(self):
        self.reg = json.loads(REGISTRY.read_text(encoding="utf-8"))
        self.fonts = self.reg["fonts"]

    def test_every_face_records_licence_and_official_source(self):
        for f in self.fonts:
            with self.subTest(face=f.get("family")):
                self.assertTrue(f.get("family"), f)
                self.assertTrue(f.get("designer"), f)
                self.assertIn("SIL Open Font License", f["licence"], f)
                self.assertTrue(f["licence_url"].startswith(
                    "https://raw.githubusercontent.com/google/fonts/"), f)
                self.assertTrue(f["source_url"].startswith(
                    "https://raw.githubusercontent.com/google/fonts/"), f)
                self.assertRegex(f["sha256"], r"^[0-9a-f]{64}$")
                self.assertGreater(f["bytes"], 0)

    def test_no_duplicate_files_or_families(self):
        files = [f["file"] for f in self.fonts]
        fams = [f["family"] for f in self.fonts]
        self.assertEqual(len(files), len(set(files)))
        self.assertEqual(len(fams), len(set(fams)))

    def test_no_banned_face_enters_the_library(self):
        for f in self.fonts:
            with self.subTest(face=f["family"]):
                self.assertNotIn(f["family"], BANNED)

    def test_fetch_script_downloads_exactly_what_the_registry_lists(self):
        script = FETCH.read_text(encoding="utf-8")
        for f in self.fonts:
            folder = f["repo_url"].rstrip("/").split("/")[-1]
            with self.subTest(face=f["family"]):
                self.assertIn(f["file"], script, "الخط مش في fetch_fonts.sh")
                self.assertIn(f"/{folder}/", script, "مجلد العائلة مش في السكريبت")
                self.assertIn(f"OFL-{folder}.txt", script, "نص الرخصة مش بينزل جنب الخط")


class TestLibraryIsNotWired(unittest.TestCase):
    def test_no_design_references_a_library_font(self):
        for d in designs():
            design = json.loads(d.read_text(encoding="utf-8"))
            for role, spec in (design.get("fonts") or {}).items():
                if isinstance(spec, dict) and spec.get("file"):
                    with self.subTest(design=d.parent.name, role=role):
                        self.assertIn(spec["file"], ENGINE_FILES,
                                      f"{d.parent.name}/{role} بيشاور على خط بره خطوط المحرك")

    def test_fonts_dir_of_every_design_is_the_engine_dir(self):
        for d in designs():
            design = json.loads(d.read_text(encoding="utf-8"))
            with self.subTest(design=d.parent.name):
                self.assertEqual(design.get("fonts_dir", "engine/assets/fonts"),
                                 "engine/assets/fonts")

    def test_headline_stays_cairo(self):
        design = json.loads((ROOT / "engine" / "templates" / "design-template.json")
                            .read_text(encoding="utf-8"))
        self.assertEqual(design["fonts"]["headline"]["file"], "Cairo-VF.ttf")


if __name__ == "__main__":
    unittest.main()
