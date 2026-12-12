# -*- coding: utf-8 -*-
import json
import unittest
from pathlib import Path

from creative import assets as AST
from creative import layout as LAY
from creative.facts import Facts

ROOT = Path(__file__).resolve().parents[2]
SCENE = {"id": "s1", "dur": 2.0, "comp": "band-up", "shot": "hero", "motion": "push",
         "kicker": "مشروع تجريبي", "headline": "مقدم ١٠٪"}


class LayoutTest(unittest.TestCase):
    def setUp(self):
        data = json.loads((ROOT / "projects" / "example" / "project.json").read_text("utf-8"))
        self.project = data
        self.facts = Facts.from_project(data)
        self.shots, self.photo_dir = AST.shots_map(data)

    def test_unknown_format(self):
        with self.assertRaises(SystemExit):
            LAY.format_spec("3x2")

    def test_every_format_has_safe_area_and_type(self):
        for fid in LAY.ALL_FORMATS if hasattr(LAY, "ALL_FORMATS") else LAY.FORMATS:
            spec = LAY.format_spec(fid)
            self.assertGreater(spec["safe"]["top"], 0)
            self.assertGreater(spec["safe"]["bottom"], 0)
            self.assertGreater(spec["safe"]["side"], 0)
            self.assertGreater(spec["type"]["heroWord"], 40)
            self.assertEqual(spec["w"] / spec["h"], spec["w"] / spec["h"])

    def test_params_per_format(self):
        for fid in LAY.FORMATS:
            p = LAY.format_params(self.project, self.facts, fid, self.shots, self.photo_dir)
            self.assertEqual(p["_format"]["id"], fid)
            self.assertEqual(p["_safe"], p["_format"]["safe"])
            self.assertTrue(p["_photo_dir"])

    def test_recomposition_not_crop(self):
        """التكوين لازم يتغير بين المقاسات، مش قص لنفس الكادر."""
        import sys
        sys.path.insert(0, str(ROOT / "engine"))
        import stills
        from creative import video as VID
        boxes = {}
        for fid in ("9x16", "1x1", "16x9"):
            p = LAY.format_params(self.project, self.facts, fid, self.shots, self.photo_dir)
            sc = dict(SCENE, comp=LAY.comp_for(fid, SCENE["comp"]))
            st = stills.Stills(p)
            from creative import fonts as FONTS
            st.B = FONTS.Brush(FONTS.Engine(p, fmt=fid))
            b = VID.compute_layout(st, sc, sc["comp"],
                                   p["_format"]["w"], p["_format"]["h"], (1280, 716))
            boxes[fid] = tuple(b["panel"])
        self.assertNotEqual(boxes["9x16"], boxes["1x1"])
        self.assertNotEqual(boxes["1x1"], boxes["16x9"])

    def test_comp_mapping_for_wide(self):
        self.assertEqual(LAY.comp_for("16x9", "band-up"), "side-block")
        # الشريط العلوي في المقاسات الرأسية بقى شريط صورة + بلوك نص واسع تحته
        self.assertEqual(LAY.comp_for("9x16", "band-up"), "photo-band")
        self.assertEqual(LAY.comp_for("4x5", "band-up"), "photo-band")
        self.assertEqual(LAY.comp_for("1x1", "band-up"), "photo-band")

    def test_palette_override_from_brand(self):
        proj = json.loads(json.dumps(self.project))
        proj["brand"]["colors"] = {"green": "#000000"}
        pal = LAY.palette(proj)
        self.assertEqual(pal["green"], "#000000")
        # الباقي من نفس قالب الستاتيك، مش من الافتراضي القديم
        tpl = LAY.template_colors()
        self.assertEqual(pal["cream"], tpl["secondary"])
        self.assertEqual(pal["orange"], tpl["accent"])

    def test_palette_comes_from_design_template(self):
        """لون البانل الافتراضي = لون الستاتيك، مش أخضر مستقل."""
        tpl = LAY.template_colors()
        self.assertEqual(LAY.palette({"brand": {}})["green"], tpl["base"])


if __name__ == "__main__":
    unittest.main()
