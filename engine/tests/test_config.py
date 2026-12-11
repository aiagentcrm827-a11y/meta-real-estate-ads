# -*- coding: utf-8 -*-
"""اختبارات قراءة ودمج بيانات المشروع."""
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "engine"))

import config  # noqa: E402


class TestConfig(unittest.TestCase):
    def setUp(self):
        self.example = ROOT / "projects" / "example" / "project.json"
        self.confirmed = ROOT / "engine" / "tests" / "fixtures" / "project-confirmed.json"
        self.tpl = ROOT / "engine" / "templates" / "project-template.json"

    def test_load_project_json(self):
        p = config.load(self.example)
        self.assertIn("project", p)
        self.assertTrue(p["content"]["headline_word"])

    def test_load_broken_json_raises(self):
        bad = ROOT / "engine" / "tests" / "fixtures" / "_broken.json"
        bad.write_text("{ not json", encoding="utf-8")
        try:
            with self.assertRaises(SystemExit):
                config.load(bad)
        finally:
            bad.unlink()

    def test_required_fields_detected(self):
        p = config.load(self.example)
        self.assertEqual(config.missing_fields(p), [])
        broken = {"project": {"name": "س"}}
        miss = [m[0] for m in config.missing_fields(broken)]
        self.assertIn("content.cta", miss)

    def test_placeholders_in_template(self):
        t = config.load(self.tpl)
        ph = config.placeholders(t)
        self.assertTrue(ph, "القالب لازم يكون فيه placeholders")
        self.assertEqual(config.placeholders(config.load(self.example)), {})

    def test_compose_produces_render_shape(self):
        tpl = config.compose(config.load(self.example), config.load_design())
        for key in ("content", "formats", "fonts", "rules", "layout"):
            self.assertIn(key, tpl)
        ids = [f["id"] for f in tpl["formats"]]
        self.assertEqual(ids, ["1x1", "4x5", "9x16", "16x9"])

    def test_assets_resolved_absolute(self):
        assets = config.resolve_assets(config.load(self.example), ROOT)
        self.assertTrue(Path(assets["photo"]).is_absolute())
        self.assertTrue(Path(assets["photo"]).exists())

    def test_project_colors_override_defaults(self):
        p = config.load(self.confirmed)
        p["brand"]["colors"] = {"accent": "#112233"}
        tpl = config.compose(p, config.load_design())
        self.assertEqual(tpl["colors"]["accent"], "#112233")


if __name__ == "__main__":
    unittest.main()
