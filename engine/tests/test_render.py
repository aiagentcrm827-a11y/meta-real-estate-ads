# -*- coding: utf-8 -*-
"""اختبارات الرندر الفعلية: أربع مقاسات + PDF + التقرير."""
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "engine"))

import config  # noqa: E402
import render as R  # noqa: E402

EXAMPLE = ROOT / "projects" / "example" / "project.json"


class TestRender(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.out = Path(cls.tmp.name)
        cls.tpl = config.compose(config.load(EXAMPLE), config.load_design(), ROOT)
        cls.book = R.FontBook(cls.tpl["fonts"], ROOT / cls.tpl["fonts_dir"])

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def test_all_formats_render_at_right_size(self):
        for fmt in self.tpl["formats"]:
            rr = R.Renderer(self.tpl, fmt, self.book, self.tpl["assets"])
            img = rr.render()
            self.assertEqual(img.size, (fmt["w"], fmt["h"]), fmt["id"])
            p = self.out / f"{fmt['id']}.png"
            img.save(p)
            self.assertTrue(p.exists())
            self.assertGreater(p.stat().st_size, 5000)

    def test_no_warnings_on_example(self):
        for fmt in self.tpl["formats"]:
            rr = R.Renderer(self.tpl, fmt, self.book, self.tpl["assets"])
            rr.render()
            self.assertEqual(rr.warnings, [], f"{fmt['id']}: {rr.warnings}")

    def test_report_has_contrast_and_lines(self):
        fmt = self.tpl["formats"][0]
        rr = R.Renderer(self.tpl, fmt, self.book, self.tpl["assets"])
        rr.render()
        self.assertTrue(rr.report["lines"])
        cr = rr.contrast_report()
        self.assertTrue(cr)
        for k, v in cr.items():
            self.assertGreaterEqual(v, 4.5, f"تباين ضعيف في {k}: {v}")

    def test_pdf_produced(self):
        imgs = []
        for fmt in self.tpl["formats"]:
            rr = R.Renderer(self.tpl, fmt, self.book, self.tpl["assets"])
            imgs.append(rr.render())
        pdf = self.out / "all.pdf"
        imgs[0].save(pdf, save_all=True, append_images=imgs[1:], resolution=150.0)
        self.assertTrue(pdf.exists())
        self.assertGreater(pdf.stat().st_size, 10000)

    def test_missing_photo_does_not_crash(self):
        assets = dict(self.tpl["assets"])
        assets["photo"] = str(self.out / "nope.jpg")
        fmt = self.tpl["formats"][0]
        rr = R.Renderer(self.tpl, fmt, self.book, assets)
        img = rr.render()
        self.assertEqual(img.size, (fmt["w"], fmt["h"]))

    def test_template_slug_used_in_filenames(self):
        self.assertEqual(self.tpl["template"]["name"], "example-placeholder")


if __name__ == "__main__":
    unittest.main()
