# -*- coding: utf-8 -*-
"""P0-2 — اللوجو: 13 تصميم × 4 مقاسات = 52 تركيبة.

العقد الحالي (بعد طلب المستخدم إن اللوجو يبقى جوه المساحة الآمنة):
  • جوه المساحة الآمنة (x/y/العرض/الارتفاع كلهم جوّه حدود safe()) لما فيه مساحة.
  • لو المساحة الحرة فوق النص أقل من الحد الأدنى، اللوجو بيرجع مكانه القديم
    فوق النص — من غير قص ومن غير تداخل، ومش بنصغّر النص عشان نحشره.
  • الحد الأدنى للّوجو 40px على الضلع الأصغر.
  • مفيش تشويه: نسبة الأصل = نسبة المرسوم (± 0.02).
"""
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
FIXTURE = ROOT / "engine" / "tests" / "fixtures" / "project-confirmed.json"
DESIGNS = ([ROOT / "engine" / "templates" / "design-template.json"]
           + sorted((ROOT / "templates").glob("*/*/design.json")))
LOGO_MIN = 64          # أقل ضلع مقبول للّوجو بالبكسل
INSIDE_SAFE = 52       # كل التركيبات: اللوجو جوه المساحة الآمنة (مُقاس)
SMALLEST_LOGO = 64     # أصغر ضلع لوجو في الـ52 (مُقاس)

# أحجام النص الأصلية اللي لازم تفضل زي ما هي (قرار المستخدم: النص ما بيصغرش)
ORIGINAL_SCALES = {
    ("default", "9x16"): 1.08,
    ("default", "16x9"): 0.85,
    ("carousel-storytelling", "16x9"): 0.90,
    ("social-proof", "16x9"): 0.86,
    ("feature-comparison", "16x9"): 0.80,
    ("hero-number", "16x9"): 0.76,
    ("location-focus", "16x9"): 0.92,
    ("price-focus", "16x9"): 0.88,
    ("lifestyle-marketing", "16x9"): 0.88,
    ("full-image-creative", "16x9"): 0.90,
    ("payment-plan-focus", "16x9"): 0.86,
}
GAP = 0.01


def design_of(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))


def render_probe(tpl, fmt, assets):
    """يرندر ويرجّع مستطيل اللوجو + أول بلوك نص + الصورة + المساحة الآمنة."""
    pastes, blocks = [], []
    orig_paste, orig_block = Image.Image.paste, R.Renderer.one_block

    def rec_paste(self, im, box=None, mask=None):
        pastes.append((im.size, box))
        return orig_paste(self, im, box, mask)

    def rec_block(self, draw, x, y, width, b, s, measure_only=False):
        out = orig_block(self, draw, x, y, width, b, s, measure_only=measure_only)
        if not measure_only:
            blocks.append((x, y, width, out[0]))
        return out

    book = R.FontBook(tpl["fonts"], ROOT / tpl["fonts_dir"])
    with mock.patch.object(Image.Image, "paste", rec_paste), \
            mock.patch.object(R.Renderer, "one_block", rec_block):
        rr = R.Renderer(tpl, fmt, book, assets)
        img = rr.render()
    max_w = int(fmt["w"] * float(tpl["assets"].get("logo_width", 0.16)))
    cands = [(sz, bx) for sz, bx in pastes
             if isinstance(bx, tuple) and len(bx) == 2 and sz[0] <= max_w]
    assert cands, f"اللوجو مااترسمش: {fmt['id']}"
    (w, h), (x, y) = cands[-1]
    return dict(box=(x, y, w, h), blocks=blocks,
                safe=rr.safe(), img=img, rr=rr, warnings=list(rr.warnings))


def free_space(tpl, fmt, rr):
    tb, _ = rr.composition()
    tx0, ty0, tx1, ty1 = tb
    width = tx1 - tx0
    keep = lambda bs: [b for b in bs if fmt["id"] not in (b.get("skip_formats") or [])]
    top = keep(tpl["layout"]["top"])
    bot = keep(tpl["layout"]["bottom"])
    s = rr.report["scale"]
    total = (rr.block_height(top, width, s) + rr.block_height(bot, width, s)
             + int(48 * (rr.W / 1080.0) * s))
    return max(0, ty1 - ty0 - total), ty0


class TestLogoWiring(unittest.TestCase):
    def test_brand_logo_reaches_assets_in_all_52_combinations(self):
        project = config.load(EXAMPLE)
        for d in DESIGNS:
            tpl = config.compose(project, design_of(d), ROOT)
            got = tpl["assets"].get("logo")
            self.assertTrue(got, f"{d.parent.name}: مفيش logo في template.assets")
            self.assertTrue(Path(got).is_absolute(), got)
            self.assertTrue(Path(got).exists(), got)
            self.assertEqual(len(tpl["formats"]), 4)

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


class TestLogoSafeArea(unittest.TestCase):
    def _all(self):
        project = config.load(FIXTURE)
        for d in DESIGNS:
            tpl = config.compose(project, design_of(d), ROOT)
            for fmt in tpl["formats"]:
                yield d.parent.name, tpl, fmt, render_probe(tpl, fmt, tpl["assets"])

    def test_logo_never_cropped_and_never_overlaps_text(self):
        for name, tpl, fmt, p in self._all():
            with self.subTest(design=name, fmt=fmt["id"]):
                x, y, w, h = p["box"]
                self.assertGreaterEqual(y, 0, f"مقصوص فوق: y={y}")
                self.assertLessEqual(x + w, fmt["w"])
                self.assertLessEqual(y + h, fmt["h"])
                for (bx, by, bw, bh) in p["blocks"]:
                    overlap = x < bx + bw and bx < x + w and y < by + bh and by < y + h
                    self.assertFalse(overlap, f"تداخل مع بلوك عند ({bx},{by})")

    def test_logo_inside_safe_area_whenever_there_is_room(self):
        inside, outside = [], []
        for name, tpl, fmt, p in self._all():
            L, T, Rt, B = p["safe"]
            x, y, w, h = p["box"]
            ok = x >= L and y >= T and x + w <= Rt and y + h <= B
            (inside if ok else outside).append((name, fmt["id"]))
        self.assertEqual(len(inside) + len(outside), 52)
        self.assertEqual(len(inside), INSIDE_SAFE,
                         f"عدد التركيبات اللي اللوجو فيها جوه المساحة الآمنة اتغيّر: {len(inside)}")
        self.assertEqual(len(outside), 52 - INSIDE_SAFE, sorted(outside))

    def test_fallback_only_when_the_free_space_is_too_small(self):
        """التراجع مسموح بس لما المساحة الحرة فعلاً أقل من الحد الأدنى."""
        for name, tpl, fmt, p in self._all():
            L, T, Rt, B = p["safe"]
            x, y, w, h = p["box"]
            inside = x >= L and y >= T and x + w <= Rt and y + h <= B
            if inside:
                continue
            with self.subTest(design=name, fmt=fmt["id"]):
                free, ty0 = free_space(tpl, fmt, p["rr"])
                gap = int(fmt["h"] * GAP)
                self.assertLess(free - gap, LOGO_MIN,
                                f"فيه مساحة {free}px واللوجو برّه المساحة الآمنة")
                self.assertLessEqual(y + h, ty0 - gap + 1, "اللوجو داخل على النص")

    def test_logo_minimum_size_everywhere(self):
        sizes = []
        for name, tpl, fmt, p in self._all():
            x, y, w, h = p["box"]
            sizes.append((min(w, h), name, fmt["id"]))
        smallest = min(sizes)
        self.assertGreaterEqual(smallest[0], LOGO_MIN, f"أصغر لوجو: {smallest}")
        self.assertEqual(smallest[0], SMALLEST_LOGO, f"أصغر لوجو اتغيّر: {smallest}")
        self.assertEqual(len(sizes), 52)

    def test_nine_by_sixteen_logo_moved_below_the_text_inside_the_safe_area(self):
        """9x16: النص واخد العمود كله، فاللوجو نزل تحت النص وفوق الصورة، جوه الحد."""
        project = config.load(FIXTURE)
        tpl = config.compose(project, config.load_design(), ROOT)
        fmt = [f for f in tpl["formats"] if f["id"] == "9x16"][0]
        p = render_probe(tpl, fmt, tpl["assets"])
        self.assertEqual(p["box"], (64, 1101, 108, 108))
        L, T, Rt, B = p["safe"]
        self.assertGreaterEqual(p["box"][1], T)
        self.assertLessEqual(p["box"][1] + p["box"][3], B)

    def test_text_keeps_its_original_size_in_the_11_fixed_combinations(self):
        """قرار المستخدم: النص ما بيصغرش عشان اللوجو — الحل في التوزيع."""
        project = config.load(FIXTURE)
        for d in DESIGNS:
            tpl = config.compose(project, design_of(d), ROOT)
            book = R.FontBook(tpl["fonts"], ROOT / tpl["fonts_dir"])
            for fmt in tpl["formats"]:
                key = (d.parent.name, fmt["id"])
                if key not in ORIGINAL_SCALES:
                    continue
                with self.subTest(design=key[0], fmt=key[1]):
                    rr = R.Renderer(tpl, fmt, book, tpl["assets"])
                    rr.render()
                    self.assertAlmostEqual(rr.report["scale"], ORIGINAL_SCALES[key], places=2)

    def test_text_overflow_is_the_known_cost_of_keeping_original_sizes(self):
        """قرار المستخدم: النص بحجمه الأصلي. النتيجة: 9 تركيبات نصها أطول من
        صندوق المساحة الآمنة بـ13–52px. الاختبار بيثبّت العدد والمقدار."""
        project = config.load(FIXTURE)
        over = []
        for d in DESIGNS:
            tpl = config.compose(project, design_of(d), ROOT)
            book = R.FontBook(tpl["fonts"], ROOT / tpl["fonts_dir"])
            for fmt in tpl["formats"]:
                blocks = []
                orig = R.Renderer.one_block

                def rec(self, draw, x, y, width, b, s, measure_only=False):
                    out = orig(self, draw, x, y, width, b, s, measure_only=measure_only)
                    if not measure_only:
                        blocks.append((y, out[0]))
                    return out

                with mock.patch.object(R.Renderer, "one_block", rec):
                    rr = R.Renderer(tpl, fmt, book, tpl["assets"])
                    rr.render()
                tb, _pb = rr.composition()
                bottom = max((y + h for y, h in blocks), default=0)
                if bottom > tb[3]:
                    over.append((bottom - tb[3], d.parent.name, fmt["id"]))
        self.assertEqual(len(over), 9, f"عدد التركيبات اللي نصها أطول من الصندوق اتغيّر: {over}")
        self.assertLessEqual(max(o[0] for o in over), 52)

    def test_no_new_warnings_in_any_combination(self):
        for name, tpl, fmt, p in self._all():
            with self.subTest(design=name, fmt=fmt["id"]):
                self.assertEqual(p["warnings"], [], f"{name} {fmt['id']}")


class TestLogoAspect(unittest.TestCase):
    def _box_for(self, size):
        p = Path(f"/tmp/p0-3-logo-{size[0]}x{size[1]}.png")
        Image.new("RGBA", size, (180, 40, 40, 255)).save(p)
        project = config.load(EXAMPLE)
        project["assets"]["logo"] = str(p)
        tpl = config.compose(project, config.load_design(), ROOT)
        fmt = [f for f in tpl["formats"] if f["id"] == "1x1"][0]
        return render_probe(tpl, fmt, tpl["assets"])["box"][2:], tpl

    def test_wide_tall_and_square_keep_their_ratio(self):
        for size in ((512, 512), (600, 200), (200, 600), (900, 300)):
            with self.subTest(size=size):
                (w, h), _ = self._box_for(size)
                self.assertLessEqual(abs(w / h - size[0] / size[1]), 0.02,
                                     f"{size} اترسم {w}x{h}")

    def test_very_wide_logo_is_capped_at_logo_width(self):
        (w, h), tpl = self._box_for((2000, 500))
        max_w = int(1080 * float(tpl["assets"].get("logo_width", 0.16)))
        self.assertEqual(w, max_w)


if __name__ == "__main__":
    unittest.main()
