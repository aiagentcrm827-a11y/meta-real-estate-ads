# -*- coding: utf-8 -*-
"""اختبارات دقة صورة المشروع: ممنوع تكبير صامت، وتصنيف الأصول."""
import json
import tempfile
import unittest
from pathlib import Path

from PIL import Image

from creative import assets as AST
from creative import layout as LAY
from creative import qc
from creative import video as VID
from creative.facts import Facts

ROOT = Path(__file__).resolve().parents[2]
FORMATS = {"9x16": (1080, 1920), "4x5": (1080, 1350), "1x1": (1080, 1080),
           "16x9": (1920, 1080)}


def _params(fmt, photo: Path):
    data = json.loads((ROOT / "projects" / "example" / "project.json").read_text("utf-8"))
    data["assets"]["photo"] = str(photo)
    facts = Facts.from_project(data)
    shots = {k: {"src": photo.name, "focal": [0.5, 0.5], "fit": "cover"}
             for k in ("hero", "facade", "garden")}
    return LAY.format_params(data, facts, fmt, shots, photo.parent)


class ResolutionMathTest(unittest.TestCase):
    def setUp(self):
        self.dir = Path(tempfile.mkdtemp(prefix="res-"))
        self.wide = self.dir / "wide.jpg"
        Image.new("RGB", (1280, 716), (30, 60, 90)).save(self.wide)

    def test_upscale_math_full_bleed(self):
        self.assertAlmostEqual(VID.photo_upscale("hero-card", 1080, 1920,
                                                 {"side": 64}, (1280, 716)), 2.68, places=2)
        self.assertAlmostEqual(VID.photo_upscale("hero-card", 1920, 1080,
                                                 {"side": 64}, (1280, 716)), 1.508, places=2)

    def test_metrics_report_visible_fraction(self):
        up, vis = VID.photo_metrics((0, 0, 1920, 1080), (1280, 716))
        self.assertAlmostEqual(up, 1.508, places=2)
        self.assertGreater(vis, 0.95)

    def test_small_source_switches_to_photo_band(self):
        """رندر 1280×716 في 9:16 لازم يتحول لشريط، مش قص بتكبير 2.68×."""
        params = _params("9x16", self.wide)
        r = VID.FrameRenderer(params, [{"id": "s1", "dur": 1.0, "comp": "hero-card",
                                        "shot": "hero", "headline": "أوكارديا"}], fps=30)
        comp = r.prep[0]["lay"]["comp"]
        self.assertEqual(comp, "photo-band")
        rect = r.prep[0]["lay"]["photo"][0]
        up, vis = VID.photo_metrics(rect, r.src_size)
        self.assertLessEqual(up, 1.01, "الشريط مش المفروض يكبّر الصورة")
        self.assertGreater(vis, 0.99, "الصورة كلها لازم تبان")

    def test_wide_source_keeps_full_bleed(self):
        big = self.dir / "big.jpg"
        Image.new("RGB", (2400, 1600), (30, 60, 90)).save(big)
        params = _params("9x16", big)
        r = VID.FrameRenderer(params, [{"id": "s1", "dur": 1.0, "comp": "hero-card",
                                        "shot": "hero", "headline": "أوكارديا"}], fps=30)
        self.assertEqual(r.prep[0]["lay"]["comp"], "hero-card")

    def test_qc_fails_above_limit(self):
        rep = qc.Report()
        qc.check_resolution(rep, [{"format": "9x16", "upscale": 2.68, "visible": 0.31}])
        self.assertIn("assets.resolution", [c["id"] for c in rep.failures])
        rep2 = qc.Report()
        qc.check_resolution(rep2, [{"format": "9x16", "upscale": 1.0, "visible": 1.0}])
        self.assertTrue(all(c["status"] == "pass" for c in rep2.checks))


class AssetKindTest(unittest.TestCase):
    def setUp(self):
        self.dir = Path(tempfile.mkdtemp(prefix="kind-"))
        self.photo = self.dir / "p.jpg"
        Image.new("RGB", (800, 450), (10, 20, 30)).save(self.photo)

    def _project(self, source):
        return {"assets": {"photo": str(self.photo), "photo_source": source},
                "brand": {"logo": str(ROOT / "engine/assets/placeholders/logo-placeholder.png")}}

    def test_render_is_not_real_photo(self):
        a = AST.resolve(self._project("rendering"))
        self.assertEqual(a.photo_kind, "render")
        self.assertTrue(a.needs_disclaimer, "الرندر لازم إفصاح")

    def test_real_photography_needs_no_disclaimer(self):
        a = AST.resolve(self._project("real_photography"))
        self.assertEqual(a.photo_kind, "real")
        self.assertFalse(a.needs_disclaimer)

    def test_missing_source_is_placeholder(self):
        a = AST.resolve(self._project(""))
        self.assertEqual(a.photo_kind, "placeholder")
        self.assertTrue(a.needs_disclaimer)


if __name__ == "__main__":
    unittest.main()
