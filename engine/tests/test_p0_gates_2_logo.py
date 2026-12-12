# -*- coding: utf-8 -*-
"""P0-2 — اللوجو من brand.logo للبكسل: 13 تصميم × 4 مقاسات = 52 تركيبة.

كل اختبار هنا بيقيس حاجة واحدة:
  • التوصيل: brand.logo بيوصل لـtemplate.assets["logo"]، وassets.logo الصريح له الأولوية.
  • الظهور: بكسلات اللوجو بتتغيّر فعلًا، ومنطقة التغيّر جوّه مستطيل اللصق بالظبط.
  • مفيش قص: y ≥ 0 والحد السفلي مش بيتعدّى المساحة فوق النص (ty0 - 1% من الكادر).
  • مفيش تشويه: نسبة الأصل = نسبة المرسوم (± 0.02 لأقرب بكسل).
  • المكان ما اتغيّرش: x = tx0، والحد السفلي ملزوق في ty0 - gap، و9x16 زي ما كان بالحرف.
"""
import copy
import json
import sys
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "engine"))

import config  # noqa: E402
import render as R  # noqa: E402
from PIL import Image, ImageChops  # noqa: E402

EXAMPLE = ROOT / "projects" / "example" / "project.json"
DESIGNS = ([ROOT / "engine" / "templates" / "design-template.json"]
           + sorted((ROOT / "templates").glob("*/*/design.json")))
GAP = 0.01  # render.py: الفجوة بين اللوجو وأعلى النص = 1% من ارتفاع الكادر


def design_of(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))


def logo_paste_box(tpl, fmt, assets):
    """يرندر ويرجّع (x, y, w, h) لمستطيل لصق اللوجو + الصورة الناتجة."""
    seen = []
    orig = Image.Image.paste

    def rec(self, im, box=None, mask=None):
        seen.append((im.size, box))
        return orig(self, im, box, mask)

    book = R.FontBook(tpl["fonts"], ROOT / tpl["fonts_dir"])
    with mock.patch.object(Image.Image, "paste", rec):
        rr = R.Renderer(tpl, fmt, book, assets)
        img = rr.render()
    tb, _ = rr.composition()
    max_w = int(fmt["w"] * float(tpl["assets"].get("logo_width", 0.16)))
    cands = [(size, box) for size, box in seen
             if isinstance(box, tuple) and len(box) == 2 and size[0] <= max_w]
    assert cands, f"اللوجو مااتلصقش خالص: {fmt['id']}"
    (w, h), (x, y) = cands[-1]
    return (x, y, w, h), img, tb[1], max_w


def differing(a, b):
    """(عدد البكسلات المختلفة، حدودها) — بحساب C في Pillow مش بايثون."""
    diff = ImageChops.difference(a.convert("RGB"), b.convert("RGB")).convert("L")
    nz = sum(diff.histogram()[1:])
    return nz, diff.getbbox()


class TestLogoWiring(unittest.TestCase):
    def test_brand_logo_reaches_assets_in_all_52_combinations(self):
        project = config.load(EXAMPLE)
        for d in DESIGNS:
            design = design_of(d)
            tpl = config.compose(project, design, ROOT)
            got = tpl["assets"].get("logo")
            self.assertTrue(got, f"{d.name}: مفيش logo في template.assets")
            self.assertTrue(Path(got).is_absolute(), f"{d.name}: المسار مش مطلق: {got}")
            self.assertTrue(Path(got).exists(), f"{d.name}: المسار مش موجود: {got}")
            self.assertEqual(len(tpl["formats"]), 4, d.name)

    def test_explicit_assets_logo_wins_over_brand_logo(self):
        project = config.load(EXAMPLE)
        project["assets"]["logo"] = "engine/assets/placeholders/photo-placeholder.jpg"
        tpl = config.compose(project, config.load_design(), ROOT)
        self.assertEqual(tpl["assets"]["logo"],
                         str(ROOT / "engine/assets/placeholders/photo-placeholder.jpg"))

    def test_no_logo_anywhere_keeps_assets_clean(self):
        project = config.load(EXAMPLE)
        project["brand"].pop("logo", None)
        tpl = config.compose(project, config.load_design(), ROOT)
        self.assertNotIn("logo", tpl["assets"])


class TestLogoGeometry(unittest.TestCase):
    def test_52_combinations_no_crop_no_overflow_and_pixels_drawn(self):
        project = config.load(EXAMPLE)
        with_logo = str(ROOT / project["brand"]["logo"])
        for d in DESIGNS:
            design = design_of(d)
            tpl = config.compose(project, design, ROOT)
            assets = dict(tpl["assets"])
            no_logo = dict(assets)
            no_logo.pop("logo", None)
            for fmt in tpl["formats"]:
                with self.subTest(design=d.parent.name, fmt=fmt["id"]):
                    (x, y, w, h), img, ty0, max_w = logo_paste_box(tpl, fmt, assets)
                    gap = int(fmt["h"] * GAP)
                    self.assertGreaterEqual(y, 0, f"مقصوص فوق: y={y}")
                    self.assertLessEqual(y + h, ty0 - gap + 1,
                                         f"داخل منطقة النص: {y}+{h} > {ty0}-{gap}")
                    self.assertLessEqual(w, max_w, f"أعرض من logo_width: {w} > {max_w}")
                    self.assertGreater(w, 0)
                    self.assertGreater(h, 0)
                    self.assertEqual(x, R.Renderer(tpl, fmt,
                                                   R.FontBook(tpl["fonts"], ROOT / tpl["fonts_dir"]),
                                                   assets).composition()[0][0],
                                     "x اتحرك عن tx0")
                    nz, bbox = differing(img, R.Renderer(tpl, fmt,
                                                         R.FontBook(tpl["fonts"], ROOT / tpl["fonts_dir"]),
                                                         no_logo).render())
                    self.assertGreater(nz, 0, "اللوجو مش مرسوم — صفر بكسل")
                    self.assertIsNotNone(bbox)
                    self.assertGreaterEqual(bbox[0], x - 1)
                    self.assertGreaterEqual(bbox[1], y - 1)
                    self.assertLessEqual(bbox[2], x + w + 1)
                    self.assertLessEqual(bbox[3], y + h + 1)

    def test_bottom_edge_anchored_at_ty0_minus_gap(self):
        """المكان ما اتحركش: الحد السفلي ملزوق فوق النص بنفس الفجوة، مش متوسّط ولا متزحزح."""
        project = config.load(EXAMPLE)
        for d in DESIGNS:
            tpl = config.compose(project, design_of(d), ROOT)
            for fmt in tpl["formats"]:
                with self.subTest(design=d.parent.name, fmt=fmt["id"]):
                    (x, y, w, h), _, ty0, _ = logo_paste_box(tpl, fmt, tpl["assets"])
                    self.assertLessEqual(abs((y + h) - (ty0 - int(fmt["h"] * GAP))), 1)

    def test_nine_by_sixteen_box_identical_to_before_the_fix(self):
        """9x16 كان سليم قبل التغيير: لازم يفضل بنفس الحجم والمكان بالحرف."""
        project = config.load(EXAMPLE)
        tpl = config.compose(project, config.load_design(), ROOT)
        fmt = [f for f in tpl["formats"] if f["id"] == "9x16"][0]
        (x, y, w, h), _, _, _ = logo_paste_box(tpl, fmt, tpl["assets"])
        self.assertEqual((x, y, w, h), (64, 77, 172, 172))


class TestLogoAspect(unittest.TestCase):
    def _box_for(self, size):
        p = Path(f"/tmp/p0-2-logo-{size[0]}x{size[1]}.png")
        Image.new("RGBA", size, (180, 40, 40, 255)).save(p)
        project = config.load(EXAMPLE)
        project["assets"]["logo"] = str(p)
        tpl = config.compose(project, config.load_design(), ROOT)
        fmt = [f for f in tpl["formats"] if f["id"] == "9x16"][0]
        (x, y, w, h), _, _, max_w = logo_paste_box(tpl, fmt, tpl["assets"])
        return (w, h), max_w

    def test_wide_tall_and_square_keep_their_ratio(self):
        for size in ((512, 512), (600, 200), (200, 600), (900, 300)):
            with self.subTest(size=size):
                (w, h), _ = self._box_for(size)
                self.assertLessEqual(abs(w / h - size[0] / size[1]), 0.02,
                                     f"{size} اترسم {w}x{h} — نسبة متشوهة")

    def test_very_wide_logo_is_capped_at_logo_width(self):
        (w, h), max_w = self._box_for((2000, 500))
        self.assertEqual(w, max_w)
        self.assertLessEqual(abs(w / h - 4.0), 0.05)


if __name__ == "__main__":
    unittest.main()
