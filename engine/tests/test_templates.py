# -*- coding: utf-8 -*-
"""اختبارات القوالب الإبداعية: كل قالب لازم يرندر 4 مقاسات بدون تحذيرات."""
import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "engine"))

import config  # noqa: E402
import render as R  # noqa: E402

PROJECT = ROOT / "engine" / "tests" / "fixtures" / "project-confirmed.json"
DESIGNS = sorted((ROOT / "templates").glob("*/*/design.json"))


class TestTemplates(unittest.TestCase):
    def test_twelve_templates_exist(self):
        self.assertEqual(len(DESIGNS), 12, [str(d) for d in DESIGNS])

    def test_each_template_has_docs_and_design(self):
        for d in DESIGNS:
            self.assertTrue((d.parent / "template.md").exists(), d.parent)
            spec = json.loads(d.read_text(encoding="utf-8"))
            self.assertIn("layout", spec)
            self.assertTrue(spec["layout"]["top"], d)
            self.assertTrue(spec["layout"]["bottom"], d)

    def test_templates_are_structurally_different(self):
        sigs = set()
        for d in DESIGNS:
            spec = json.loads(d.read_text(encoding="utf-8"))
            sigs.add(tuple(b.get("type") for b in spec["layout"]["top"] + spec["layout"]["bottom"]))
        self.assertGreaterEqual(len(sigs), 8, f"تنويع قليل: {len(sigs)} تركيب مختلف")

    def test_every_template_renders_without_warnings(self):
        project = config.load(PROJECT)
        for d in DESIGNS:
            design = json.loads(d.read_text(encoding="utf-8"))
            tpl = config.compose(project, design, ROOT)
            book = R.FontBook(tpl["fonts"], ROOT / tpl["fonts_dir"])
            for fmt in tpl["formats"]:
                rr = R.Renderer(tpl, fmt, book, tpl["assets"])
                img = rr.render()
                self.assertEqual(img.size, (fmt["w"], fmt["h"]))
                self.assertEqual(rr.warnings, [], f"{d.parent.name} {fmt['id']}: {rr.warnings}")


if __name__ == "__main__":
    unittest.main()
