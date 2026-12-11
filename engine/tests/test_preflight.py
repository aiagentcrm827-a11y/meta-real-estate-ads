# -*- coding: utf-8 -*-
"""اختبارات preflight: المنع في الإنتاج، السماح في المعاينة، الشريط الأحمر."""
import json
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "engine"))

import preflight  # noqa: E402

EXAMPLE = ROOT / "projects" / "example" / "project.json"
CONFIRMED = ROOT / "engine" / "tests" / "fixtures" / "project-confirmed.json"


def make_unconfirmed(tmpdir):
    p = json.loads(EXAMPLE.read_text(encoding="utf-8"))
    p["provenance"]["numbers_confirmed_by_developer"] = False
    f = Path(tmpdir) / "unconfirmed.json"
    f.write_text(json.dumps(p, ensure_ascii=False), encoding="utf-8")
    return f


class TestPreflight(unittest.TestCase):
    def test_production_blocked_when_numbers_unconfirmed(self):
        with tempfile.TemporaryDirectory() as t:
            proj = make_unconfirmed(t)
            code, s = preflight.run(proj, out_dir=str(Path(t) / "out"), preview=False)
            self.assertEqual(code, 2)
            self.assertTrue(s.get("blocked"))
            self.assertFalse(s["files"], "ممنوع إنتاج أي ملف في حالة المنع")

    def test_preview_allowed_with_red_band(self):
        with tempfile.TemporaryDirectory() as t:
            proj = make_unconfirmed(t)
            out = Path(t) / "out"
            code, s = preflight.run(proj, out_dir=str(out), preview=True)
            self.assertEqual(code, 0)
            pngs = sorted(out.glob("*.png"))
            self.assertEqual(len(pngs), 4)
            from PIL import Image
            im = Image.open(pngs[0]).convert("RGB")
            w, h = im.size
            r, g, b = im.getpixel((w // 2, h - 5))
            self.assertGreater(r, 150, "شريط المعاينة الأحمر مش موجود")
            self.assertLess(g, 90)
            self.assertLess(b, 90)

    def test_example_is_preview_only(self):
        """مشروع المثال بياناته وهمية — لازم يمنع في الإنتاج."""
        with tempfile.TemporaryDirectory() as t:
            code, s = preflight.run(EXAMPLE, out_dir=str(Path(t) / "out"), preview=False)
            self.assertEqual(code, 2)
            self.assertTrue(s.get("blocked"))

    def test_confirmed_project_produces_files(self):
        with tempfile.TemporaryDirectory() as t:
            out = Path(t) / "out"
            code, s = preflight.run(CONFIRMED, out_dir=str(out), preview=False)
            self.assertEqual(code, 0, s.get("validator"))
            self.assertEqual(len(list(out.glob("*.png"))), 4)
            self.assertTrue((out / "summary.json").exists())
            self.assertTrue((out / "report.md").exists())
            sm = json.loads((out / "summary.json").read_text(encoding="utf-8"))
            self.assertEqual(len(sm["formats"]), 4)
            self.assertEqual(sm["warnings"], [])
            self.assertTrue(sm["validator"]["production_ready"])

    def test_report_lists_contrast_and_sizes(self):
        with tempfile.TemporaryDirectory() as t:
            out = Path(t) / "out"
            preflight.run(CONFIRMED, out_dir=str(out), preview=False)
            md = (out / "report.md").read_text(encoding="utf-8")
            self.assertIn("تباين", md)
            self.assertIn("scale", md)
            for fid in ("1x1", "4x5", "9x16", "16x9"):
                self.assertIn(fid, md)


if __name__ == "__main__":
    unittest.main()
