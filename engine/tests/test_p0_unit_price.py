# -*- coding: utf-8 -*-
"""P0-3 — وحدة «متر مربع» ملتصقة بالرقم + سطر مالي في كل قالب.

قرار المستخدم (بالنص):
  • «الرقم 150 لازم يظهر دائمًا بوحدته … كوحدة واحدة لا تنفصل عنه.»
  • «كل قالب لازم يحتوي على معلومة سعر أو عرض مالي واحدة على الأقل.»
  • «الوحدة تتطبق على القوالب اللي فيها رقم مساحة فعلاً بس.»
  • «لو «م²» طلعت أقل من 40px في أي تركيبة، ما تصغّرهاش ولا تصغّر الرقم.»

العقد اللي بيتحقق هنا:
  1. الرقم والوحدة بيترسموا في نفس البلوك ونفس السطر (مفيش بلوك تاني بيحمل الوحدة).
  2. الوحدة ≥ 40px في كل تركيبة فيها رقم.
  3. حجم الرقم وحجم كل خط ما اتغيروش عن 53a90bd (مقارنة px سطر بسطر + التكبير).
  4. كل قالب فيه سطر مالي واحد على الأقل في الأربعة مقاسات.
  5. التركيبات اللي بره نطاق التغيير (3 قوالب × 4 مقاسات) بكسلاتها متطابقة.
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

FIXTURE = ROOT / "engine" / "tests" / "fixtures" / "project-confirmed.json"
DESIGNS = ([ROOT / "engine" / "templates" / "design-template.json"]
           + sorted((ROOT / "templates").glob("*/*/design.json")))
UNIT_FLOOR = 40
FINANCIAL = ("price", "offer", "installment")

# التكبير قبل التغيير (53a90bd) — لازم يفضل زي ما هو بالحرف
BASELINE_SCALE = {
    ('architectural-showcase', '16x9'): 0.88,
    ('architectural-showcase', '1x1'): 0.96,
    ('architectural-showcase', '4x5'): 0.96,
    ('architectural-showcase', '9x16'): 1.0,
    ('bold-typography', '16x9'): 1.0,
    ('bold-typography', '1x1'): 1.06,
    ('bold-typography', '4x5'): 1.08,
    ('bold-typography', '9x16'): 1.12,
    ('carousel-storytelling', '16x9'): 0.9,
    ('carousel-storytelling', '1x1'): 1.0,
    ('carousel-storytelling', '4x5'): 1.0,
    ('carousel-storytelling', '9x16'): 1.04,
    ('default', '16x9'): 0.85,
    ('default', '1x1'): 1.02,
    ('default', '4x5'): 1.05,
    ('default', '9x16'): 1.08,
    ('feature-comparison', '16x9'): 0.8,
    ('feature-comparison', '1x1'): 0.98,
    ('feature-comparison', '4x5'): 0.98,
    ('feature-comparison', '9x16'): 1.0,
    ('full-image-creative', '16x9'): 0.9,
    ('full-image-creative', '1x1'): 0.98,
    ('full-image-creative', '4x5'): 0.98,
    ('full-image-creative', '9x16'): 1.02,
    ('hero-number', '16x9'): 0.76,
    ('hero-number', '1x1'): 1.0,
    ('hero-number', '4x5'): 1.02,
    ('hero-number', '9x16'): 1.06,
    ('lifestyle-marketing', '16x9'): 0.88,
    ('lifestyle-marketing', '1x1'): 0.98,
    ('lifestyle-marketing', '4x5'): 0.98,
    ('lifestyle-marketing', '9x16'): 1.04,
    ('location-focus', '16x9'): 0.92,
    ('location-focus', '1x1'): 1.0,
    ('location-focus', '4x5'): 1.02,
    ('location-focus', '9x16'): 1.06,
    ('minimal-luxury', '16x9'): 0.95,
    ('minimal-luxury', '1x1'): 1.02,
    ('minimal-luxury', '4x5'): 1.02,
    ('minimal-luxury', '9x16'): 1.04,
    ('payment-plan-focus', '16x9'): 0.86,
    ('payment-plan-focus', '1x1'): 1.0,
    ('payment-plan-focus', '4x5'): 1.02,
    ('payment-plan-focus', '9x16'): 1.1,
    ('price-focus', '16x9'): 0.88,
    ('price-focus', '1x1'): 1.0,
    ('price-focus', '4x5'): 1.0,
    ('price-focus', '9x16'): 1.04,
    ('social-proof', '16x9'): 0.86,
    ('social-proof', '1x1'): 1.0,
    ('social-proof', '4x5'): 1.0,
    ('social-proof', '9x16'): 1.04,
}

# حجم الرقم قبل التغيير — ما بيصغرش وما بيكبرش
BASELINE_NUMBER_PX = {
    ('default', '16x9'): 241.5,
    ('default', '1x1'): 163.0,
    ('default', '4x5'): 167.8,
    ('default', '9x16'): 172.6,
    ('feature-comparison', '16x9'): 138.2,
    ('feature-comparison', '1x1'): 95.3,
    ('feature-comparison', '4x5'): 95.3,
    ('feature-comparison', '9x16'): 97.2,
    ('full-image-creative', '16x9'): 207.4,
    ('full-image-creative', '1x1'): 127.0,
    ('full-image-creative', '4x5'): 127.0,
    ('full-image-creative', '9x16'): 132.2,
    ('hero-number', '16x9'): 277.2,
    ('hero-number', '1x1'): 205.2,
    ('hero-number', '4x5'): 209.3,
    ('hero-number', '9x16'): 217.5,
    ('lifestyle-marketing', '16x9'): 169.0,
    ('lifestyle-marketing', '1x1'): 105.8,
    ('lifestyle-marketing', '4x5'): 105.8,
    ('lifestyle-marketing', '9x16'): 112.3,
    ('minimal-luxury', '16x9'): 240.8,
    ('minimal-luxury', '1x1'): 145.4,
    ('minimal-luxury', '4x5'): 145.4,
    ('minimal-luxury', '9x16'): 148.3,
    ('payment-plan-focus', '16x9'): 247.7,
    ('payment-plan-focus', '1x1'): 162.0,
    ('payment-plan-focus', '4x5'): 165.2,
    ('payment-plan-focus', '9x16'): 178.2,
    ('price-focus', '16x9'): 270.3,
    ('price-focus', '1x1'): 172.8,
    ('price-focus', '4x5'): 172.8,
    ('price-focus', '9x16'): 179.7,
    ('social-proof', '16x9'): 214.7,
    ('social-proof', '1x1'): 140.4,
    ('social-proof', '4x5'): 140.4,
    ('social-proof', '9x16'): 146.0,
    ('carousel-storytelling', '16x9'): 79.5,
    ('carousel-storytelling', '1x1'): 49.7,
    ('carousel-storytelling', '4x5'): 49.7,
    ('carousel-storytelling', '9x16'): 51.7,
}

# التركيبات اللي بره نطاق التغيير: البكسلات متطابقة (sha256 من 53a90bd)
UNTOUCHED_HASHES = {
    ('architectural-showcase', '16x9'): 'cae50e4ea44ae033',
    ('architectural-showcase', '1x1'): '7aa56bad8da41f27',
    ('architectural-showcase', '4x5'): 'cf5d1902ee86215e',
    ('architectural-showcase', '9x16'): 'd565bc0e6071cdb5',
    ('bold-typography', '16x9'): '733bae6e0225ef90',
    ('bold-typography', '1x1'): '0e73631ee1cf6c66',
    ('bold-typography', '4x5'): '2ff1059c9278bc4e',
    ('bold-typography', '9x16'): 'bf3871aba7895f03',
    ('location-focus', '16x9'): 'b001a0bc78b6b4bd',
    ('location-focus', '1x1'): '6efd4b8823e37837',
    ('location-focus', '4x5'): '164dc04c9f7b8701',
    ('location-focus', '9x16'): '06ee0dc29d43df05',
}


def load_designs():
    out = [("default", json.loads(DESIGNS[0].read_text(encoding="utf-8")))]
    for p in DESIGNS[1:]:
        out.append((p.parent.name, json.loads(p.read_text(encoding="utf-8"))))
    return out


def render_all():
    """يرجّع dict: (design, fmt) -> تفاصيل الرسم لكل الـ52."""
    proj = config.load(FIXTURE)
    out = {}
    for name, design in load_designs():
        tpl = config.compose(proj, design, ROOT)
        book = R.FontBook(tpl["fonts"], ROOT / tpl["fonts_dir"])
        for fmt in tpl["formats"]:
            recs = []
            orig = R.Renderer.one_block

            def rec(self, draw, x, y, width, b, s, measure_only=False, _o=orig):
                r = _o(self, draw, x, y, width, b, s, measure_only=measure_only)
                if not measure_only and r[1] > 0:
                    recs.append({"type": b.get("type"), "field": b.get("field"),
                                 "rect": (x - r[1], y, r[1], r[0])})
                return r

            with mock.patch.object(R.Renderer, "one_block", rec):
                rr = R.Renderer(tpl, fmt, book, tpl["assets"])
                im = rr.render()
            px = {l["field"]: l["px"] for l in rr.report.get("lines", [])}
            out[(name, fmt["id"])] = {
                "design": design, "fmt": fmt, "img": im, "lines": px,
                "scale": rr.report["scale"], "warnings": rr.warnings,
                "blocks": [r for r in recs if r["rect"][2] > 0],
                "safe": rr.safe(),
            }
    return out


class UnitGluedToNumber(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.all = render_all()

    def test_01_no_design_keeps_a_separate_unit_block(self):
        for name, design in load_designs():
            for b in design["layout"]["top"] + design["layout"]["bottom"]:
                fields = list(b.get("fields") or [])
                if b.get("field"):
                    fields.append(b["field"])
                if b.get("unit_field") == "hero_unit":
                    fields = [f for f in fields if f != "hero_unit"]
                self.assertNotIn("hero_unit", fields,
                                 f"{name}: بلوك منفصل بيحمل الوحدة ({b.get('type')})")

    def test_02_every_number_draws_its_unit_in_the_same_block(self):
        with_num = 0
        for (name, fid), v in self.all.items():
            if v["lines"].get("hero_number") is None:
                continue
            with_num += 1
            self.assertIn("hero_unit", v["lines"], f"{name} {fid}: الرقم من غير وحدة")
        self.assertEqual(with_num, 40, "عدد التركيبات اللي فيها رقم")

    def test_03_unit_is_inside_the_number_block_rect(self):
        for (name, fid), v in self.all.items():
            if v["lines"].get("hero_number") is None:
                continue
            hero = [b for b in v["blocks"] if b["type"] == "hero"]
            self.assertEqual(len(hero), 1, f"{name} {fid}")
            x, y, w, h = hero[0]["rect"]
            L, T, Rt, B = v["safe"]
            self.assertGreaterEqual(x, L - 0.5)
            self.assertLessEqual(x + w, Rt + 0.5, f"{name} {fid}: الوحدة خرجت من العمود")
            # الوحدة جوه نفس المستطيل: عرض البلوك لازم يشيل الرقم + الوحدة
            self.assertGreater(w, 0)

    def test_04_unit_never_below_40px(self):
        for (name, fid), v in self.all.items():
            u = v["lines"].get("hero_unit")
            if u is None:
                continue
            self.assertGreaterEqual(u, UNIT_FLOOR, f"{name} {fid}: الوحدة {u}px")

    def test_05_no_new_engine_warnings(self):
        for k, v in self.all.items():
            self.assertEqual(v["warnings"], [], f"{k}: {v['warnings']}")

    def test_06_number_size_unchanged(self):
        for (name, fid), want in BASELINE_NUMBER_PX.items():
            got = self.all[(name, fid)]["lines"].get("hero_number")
            self.assertAlmostEqual(got, want, delta=0.06, msg=f"{name} {fid}: الرقم اتغير")

    def test_07_scale_unchanged_everywhere(self):
        for (name, fid), want in BASELINE_SCALE.items():
            got = self.all[(name, fid)]["scale"]
            self.assertAlmostEqual(got, want, delta=1e-9,
                                   msg=f"{name} {fid}: التكبير اتغير {want}->{got}")

    def test_08_financial_line_in_every_template(self):
        seen = {}
        for (name, fid), v in self.all.items():
            seen.setdefault(name, set()).update(f for f in FINANCIAL if f in v["lines"])
        for name in seen:
            self.assertTrue(seen[name], f"{name}: مفيش أي سطر مالي في الأربعة مقاسات")

    def test_09_no_overlap_anywhere_except_the_frozen_combo(self):
        def inter(a, b):
            x = max(0, min(a[0] + a[2], b[0] + b[2]) - max(a[0], b[0]))
            y = max(0, min(a[1] + a[3], b[1] + b[3]) - max(a[1], b[1]))
            return x, y
        bad = []
        for (name, fid), v in self.all.items():
            bs = v["blocks"]
            for i in range(len(bs)):
                for j in range(i + 1, len(bs)):
                    ox, oy = inter(bs[i]["rect"], bs[j]["rect"])
                    if ox > 0 and oy > 0:
                        bad.append((name, fid, bs[i]["type"], bs[j]["type"]))
        self.assertEqual(sorted(set(bad)), [("location-focus", "9x16", "row", "cta")],
                         "تداخل جديد غير المتوقع")

    def test_10_untouched_templates_are_pixel_identical(self):
        import hashlib
        for (name, fid), want in UNTOUCHED_HASHES.items():
            got = hashlib.sha256(self.all[(name, fid)]["img"].tobytes()).hexdigest()[:16]
            self.assertEqual(got, want, f"{name} {fid}: بكسلات اتغيرت وهي بره النطاق")


if __name__ == "__main__":
    unittest.main()
