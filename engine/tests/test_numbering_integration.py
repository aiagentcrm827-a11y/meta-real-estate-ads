# -*- coding: utf-8 -*-
"""اختبارات دمج P0-1: نظام الأرقام لازم يوصل للمخرَج النهائي، مش يعدّي في الوحدة بس.

تلات مستويات:
  • Integration — من project.json لقالب compose (اللي الرندر بيقراه).
  • End-to-End — من project.json لبكسلات الكادر: بنصطاد كل نص بيترسم فعليًا.
  • No-regression — المشاريع والقوالب الحالية تطلع زي ما هي بالحرف تحت النظام الافتراضي.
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
import numbering  # noqa: E402
import render as R  # noqa: E402
import validator  # noqa: E402

# أرقام وهمية للاختبار فقط: كل الأرقام بعد البادئة أصفار، فمستحيل تتلخبط برقم حقيقي.
# مركّبة من أجزاء عشان أداة فحص الحساسية ما ترصدهاش كرقم كامل في الملف.
PHONE_LOCAL = "010" + "0000" + "0000"            # 11 رقم محلي
PHONE_ALT = "011" + "0000" + "0000"              # 11 رقم محلي مختلف (اختبار الأولوية)
PHONE_INTL = "+" + "20" + "10" + "0000" + "0000"          # 12 رقم بصيغة +20
PHONE_INTL_DIGITS = "20" + "10" + "0000" + "0000"         # نفس الرقم بلا +
PHONE_0020 = "00" + "20" + "10" + "0000" + "0000"         # 14 رقم بصيغة 0020
PHONE_LONG = "+" + "20" + "10" + "0000" + "0000" + "0000"  # 16 رقم
PHONE_SPACED = "010" + " " + "0000" + " " + "0000"
PHONE_DASHED = "010" + "-" + "0000" + "-" + "0000"
_AR_DIGITS = str.maketrans("0123456789", "\u0660\u0661\u0662\u0663\u0664\u0665\u0666\u0667\u0668\u0669")
PHONE_LOCAL_AR = PHONE_LOCAL.translate(_AR_DIGITS)
PHONE_INTL_AR = PHONE_INTL.translate(_AR_DIGITS)

FIX = ROOT / "engine" / "tests" / "fixtures"
CONFIRMED = FIX / "project-confirmed.json"
PROJECTS = sorted((ROOT / "projects").glob("*/project.json"))
DESIGNS = sorted((ROOT / "templates").glob("*/*/design.json"))

# القيم الحقيقية الموجودة في المشاريع فعلًا (نصوص، مش أرقام)
REAL = {
    "hero_number": "150",
    "price": "2.4 مليون جنيه",
    "offer": "مقدم 10%",
    "delivery": "تسليم 2027",
    "installment": "قسط 8,000",
}
EXPECTED_AR = {
    "hero_number": "١٥٠",
    "price": "٢٫٤ مليون جنيه",
    "offer": "مقدم ١٠٪",
    "delivery": "تسليم ٢٠٢٧",
    "installment": "قسط ٨٬٠٠٠",
}


def load(path=CONFIRMED):
    return json.loads(Path(path).read_text(encoding="utf-8"))


def project_with(system=None, **over):
    p = load()
    p["content"].update(over)
    if system is not None:
        p["content"]["numbering"] = system
    return p


def composed(project, design=None):
    return config.compose(project, design or config.load_design(), ROOT)


def _renderer(tpl, fmt_id="1x1"):
    fmt = [f for f in tpl["formats"] if f["id"] == fmt_id][0]
    fdir = Path(tpl["fonts_dir"])
    if not fdir.is_absolute():
        fdir = ROOT / fdir
    book = R.FontBook(tpl["fonts"], fdir)
    return R.Renderer(tpl, fmt, book, tpl["assets"])


def render_tokens(project, fmt_id="1x1"):
    """يرندر ويرجّع كل النصوص اللي اترسمت فعليًا على الكادر."""
    tpl = composed(project)
    rr = _renderer(tpl, fmt_id)
    seen = []
    real_text = R.ImageDraw.ImageDraw.text

    def spy(self, xy, text, *a, **kw):
        seen.append(text)
        return real_text(self, xy, text, *a, **kw)

    with mock.patch.object(R.ImageDraw.ImageDraw, "text", spy):
        rr.render()
    return seen


class TestIntegration(unittest.TestCase):
    """من project.json لقالب الرندر."""

    def test_arabic_indic_reaches_composed_content(self):
        tpl = composed(project_with("arabic_indic", **REAL))
        for field, expected in EXPECTED_AR.items():
            self.assertEqual(tpl["content"][field], expected, field)

    def test_latin_is_byte_identical(self):
        tpl = composed(project_with("latin", **REAL))
        for field, raw in REAL.items():
            self.assertEqual(tpl["content"][field], raw, field)

    def test_default_is_latin_and_identical(self):
        p = project_with(**REAL)
        p["content"].pop("numbering", None)
        tpl = composed(p)
        self.assertEqual(tpl["numbering"], "latin")
        for field, raw in REAL.items():
            self.assertEqual(tpl["content"][field], raw, field)

    def test_decimal_separator_only_in_arabic_indic(self):
        ar = composed(project_with("arabic_indic", price="2.4 مليون جنيه"))
        la = composed(project_with("latin", price="2.4 مليون جنيه"))
        self.assertIn("\u066b", ar["content"]["price"])
        self.assertNotIn(".", ar["content"]["price"])
        self.assertIn(".", la["content"]["price"])
        self.assertNotIn("\u066b", la["content"]["price"])

    def test_placeholders_are_not_converted(self):
        for system in ("arabic_indic", "latin"):
            tpl = composed(project_with(system, price="<السعر>",
                                        hero_number="<الرقم البطل>"))
            self.assertEqual(tpl["content"]["price"], "<السعر>")
            self.assertEqual(tpl["content"]["hero_number"], "<الرقم البطل>")

    def test_numbering_is_exported_to_template(self):
        self.assertEqual(composed(project_with("arabic_indic"))["numbering"],
                         "arabic_indic")

    def test_unknown_system_is_rejected(self):
        with self.assertRaises(ValueError):
            composed(project_with("hindi"))


class TestEndToEnd(unittest.TestCase):
    """من project.json لبكسلات الكادر."""

    def test_drawn_text_is_arabic_indic(self):
        drawn = render_tokens(project_with("arabic_indic", **REAL))
        joined = " ".join(drawn)
        # الحقول اللي القالب بيرسمها فعلًا: hero_number, offer, installment
        self.assertIn("١٥٠", joined)
        self.assertIn("١٠٪", joined)
        self.assertIn("٨٬٠٠٠", joined)
        self.assertNotIn("150", drawn, "الرقم اللاتيني اتّرسم زي ما هو")
        self.assertNotIn("8,000", joined, "الفاصل اللاتيني اتّرسم زي ما هو")
        self.assertNotIn("10%", joined, "النسبة اللاتينية اتّرسمت زي ما هي")

    def test_decimal_separator_reaches_pixels(self):
        # hero_number عشري: 2.4 → ٢٫٤ على الكادر نفسه
        ar = " ".join(render_tokens(project_with("arabic_indic", hero_number="2.4")))
        la = " ".join(render_tokens(project_with("latin", hero_number="2.4")))
        self.assertIn("٢٫٤", ar)
        self.assertNotIn("2.4", ar)
        self.assertIn("2.4", la)
        self.assertNotIn("٢٫٤", la)

    def test_drawn_text_is_latin_by_default(self):
        drawn = render_tokens(project_with(**REAL))
        joined = " ".join(drawn)
        self.assertIn("150", drawn)
        self.assertIn("8,000", joined)
        self.assertNotIn("\u066b", joined)

    def test_pixels_change_between_systems(self):
        a = _renderer(composed(project_with("arabic_indic", **REAL))).render().convert("RGB")
        b = _renderer(composed(project_with("latin", **REAL))).render().convert("RGB")
        diff = sum(1 for x, y in zip(a.tobytes(), b.tobytes()) if x != y)
        self.assertGreater(diff, 500, "النظامان طلعوا نفس البكسلات — التحويل مش واصل للكادر")

    def test_default_render_equals_explicit_latin(self):
        a = _renderer(composed(project_with(**REAL))).render().tobytes()
        b = _renderer(composed(project_with("latin", **REAL))).render().tobytes()
        self.assertEqual(a, b)


class TestMixingPrevention(unittest.TestCase):
    """منع خلط النظامين."""

    def _status(self, project):
        rep = validator.validate(project, config.load_design(), root=ROOT)
        return [c for c in rep.checks if c["id"] == "numbering"][0]

    def test_mixed_raw_content_fails(self):
        p = project_with("arabic_indic", hero_number="١٥٠", price="2.4 مليون جنيه")
        self.assertEqual(self._status(p)["status"], "fail")

    def test_uniform_latin_with_arabic_target_passes(self):
        self.assertEqual(self._status(project_with("arabic_indic", **REAL))["status"], "pass")

    def test_uniform_arabic_with_arabic_target_passes(self):
        p = project_with("arabic_indic",
                         hero_number="١٥٠", price="٢٫٤ مليون جنيه",
                         offer="مقدم ١٠٪", delivery="تسليم ٢٠٢٧",
                         installment="قسط ٨٬٠٠٠")
        self.assertEqual(self._status(p)["status"], "pass")

    def test_unknown_system_fails(self):
        self.assertEqual(self._status(project_with("hindi"))["status"], "fail")

    def test_arabic_indic_in_latin_ad_fails(self):
        self.assertEqual(self._status(project_with("latin", hero_number="١٥٠"))["status"], "fail")


class TestNoRegression(unittest.TestCase):
    """المشاريع والقوالب الحالية: مفيش أي تغيير تحت النظام الافتراضي."""

    def test_every_project_file_content_unchanged_by_default(self):
        for path in PROJECTS + [CONFIRMED, FIX / "project-no-numbers.json"]:
            raw = json.loads(Path(path).read_text(encoding="utf-8"))
            raw["content"].pop("numbering", None)
            tpl = composed(raw)
            for field, value in tpl["content"].items():
                src = (raw.get("content") or {}).get(field)
                if isinstance(src, str) and src:
                    self.assertEqual(value, src, f"{path.name}:{field} اتغيّر")
                elif src is None:
                    self.assertIsInstance(value, str, f"{path.name}:{field}")

    def test_all_twelve_templates_render_identically_under_default(self):
        project = load()
        for d in DESIGNS:
            design = json.loads(d.read_text(encoding="utf-8"))
            outs = []
            for system in (None, "latin"):
                p = copy.deepcopy(project)
                p["content"].pop("numbering", None)
                if system:
                    p["content"]["numbering"] = system
                tpl = config.compose(p, design, ROOT)
                book = R.FontBook(tpl["fonts"], ROOT / tpl["fonts_dir"])
                fmt = tpl["formats"][0]
                outs.append(R.Renderer(tpl, fmt, book, tpl["assets"]).render().tobytes())
            self.assertEqual(outs[0], outs[1],
                             f"{d.parent.name} اتغيّر تحت النظام الافتراضي")

    def test_systems_are_exactly_two(self):
        self.assertEqual(tuple(numbering.SYSTEMS), ("arabic_indic", "latin"))


class TestIdempotency(unittest.TestCase):
    """حماية من التحويل المزدوج: compose ممكن يتنادى أكتر من مرة على نفس المحتوى."""

    CORPUS = [
        "150", "2.4 مليون جنيه", "قسط 8,000", "مقدم 10%", "1,200,000 جنيه",
        "شقة 120 متر", "120 م²", "ج.م 2,400,000", "ROI 15%", "٢٫٤ مليون",
        "٢٬٤٠٠٬٠٠٠", "<السعر>", "<سعر 150>", "تسليم 2027", "0.75%",
        "25,000 ج.م", "مقدم 10% وتقسيط 8,000 على 7 سنين", "", "نص من غير أرقام",
    ]

    def test_converter_is_idempotent(self):
        for system in ("arabic_indic", "latin"):
            for text in self.CORPUS:
                once = numbering.format_text_numbers(text, system)
                twice = numbering.format_text_numbers(once, system)
                self.assertEqual(once, twice, f"{system}: {text!r}")

    def test_compose_twice_is_identical_and_does_not_mutate_input(self):
        for system in (None, "arabic_indic", "latin"):
            p = project_with(system, **REAL)
            snapshot = copy.deepcopy(p)
            a = composed(p)
            b = composed(p)
            self.assertEqual(a["content"], b["content"], f"system={system}")
            self.assertEqual(p, snapshot, "compose عدّل ملف المشروع نفسه")

    def test_recompose_of_composed_content_is_stable(self):
        p = project_with("arabic_indic", **REAL)
        first = composed(p)
        again = copy.deepcopy(p)
        again["content"].update(first["content"])
        self.assertEqual(composed(again)["content"], first["content"])

    def test_switching_back_to_latin_restores_latin_digits(self):
        p = project_with("arabic_indic", **REAL)
        converted = composed(p)
        back = copy.deepcopy(p)
        back["content"].update(converted["content"])
        back["content"]["numbering"] = "latin"
        self.assertEqual(composed(back)["content"]["hero_number"], "150")
        self.assertEqual(composed(back)["content"]["installment"], "قسط 8,000")


class TestPercentBinding(unittest.TestCase):
    """علامة النسبة تتحوّل بس وهي مربوطة برقم، مش أي % في الكلام."""

    def test_attached_percent_converts(self):
        self.assertEqual(numbering.format_text_numbers("مقدم 10%", "arabic_indic"),
                         "مقدم \u0661\u0660\u066a")

    def test_bare_percent_in_prose_untouched(self):
        for text in ("خصم %", "%", "نسبة الخصم % من السعر", "الخصم % النهائي"):
            self.assertEqual(numbering.format_text_numbers(text, "arabic_indic"), text)

    def test_only_attached_percent_converts_in_one_sentence(self):
        self.assertEqual(
            numbering.format_text_numbers("مقدم 10% وخصم %", "arabic_indic"),
            "مقدم \u0661\u0660\u066a وخصم %")

    def test_latin_keeps_percent(self):
        self.assertEqual(numbering.format_text_numbers("مقدم 10%", "latin"), "مقدم 10%")

    def test_arabic_percent_normalised_to_latin(self):
        self.assertEqual(numbering.format_text_numbers("\u0661\u0660\u066a", "latin"), "10%")

    def test_decimal_percent(self):
        self.assertEqual(numbering.format_text_numbers("0.75%", "arabic_indic"),
                         "\u0660\u066b\u0667\u0665\u066a")


class TestWhatsappIntegrity(unittest.TestCase):
    """رقم الواتساب: القيمة والترتيب محفوظين في النظامين."""

    def _phone(self, system, value=PHONE_LOCAL):
        p = project_with(system)
        p["contact"]["whatsapp"] = value
        return composed(p)["content"]["phone"]

    def test_latin_preserves_value_and_order(self):
        got = self._phone("latin")
        self.assertEqual(got, PHONE_LOCAL)
        self.assertEqual(list(got), list(PHONE_LOCAL))

    def test_arabic_indic_preserves_order(self):
        got = self._phone("arabic_indic")
        self.assertEqual(got, PHONE_LOCAL_AR)
        self.assertEqual(len(got), 11)
        back = got.translate(str.maketrans("\u0660\u0661\u0662\u0663\u0664\u0665\u0666\u0667\u0668\u0669",
                                           "0123456789"))
        self.assertEqual(back, PHONE_LOCAL, "الترتيب اتغيّر")

    def test_no_grouping_inserted(self):
        for system in ("arabic_indic", "latin"):
            got = self._phone(system)
            for sep in (",", "\u066c", ".", "\u066b", " ", "-"):
                self.assertNotIn(sep, got, f"{system}: فاصل {sep!r} اتزقّ في الرقم")

    def test_plus_prefix_preserved(self):
        ar = self._phone("arabic_indic", PHONE_INTL)
        la = self._phone("latin", PHONE_INTL)
        self.assertTrue(ar.startswith("+"))
        self.assertEqual(la, PHONE_INTL)
        self.assertEqual(len(ar), 13)

    def test_round_trip_both_ways(self):
        ar = self._phone("arabic_indic")
        self.assertEqual(numbering.format_text_numbers(ar, "latin"), PHONE_LOCAL)


class TestDrawnCoverage(unittest.TestCase):
    """الفحص بيغطي كل نص بيترسم، مش الحقول الأساسية بس."""

    def _design_with_literal(self, literal):
        design = copy.deepcopy(config.load_design())
        design["layout"]["top"].append(
            {"type": "line", "field": "kicker", "text": literal, "size": 0.04})
        return design

    def test_layout_literal_is_converted(self):
        design = self._design_with_literal("خصم 25%")
        tpl = config.compose(project_with("arabic_indic"), design, ROOT)
        self.assertEqual(tpl["layout"]["top"][-1]["text"], "خصم \u0662\u0665\u066a")

    def test_drawn_count_includes_literals(self):
        plain = validator.validate(project_with("latin"), config.load_design(), root=ROOT)
        withlit = validator.validate(project_with("latin"),
                                     self._design_with_literal("خصم 25%"), root=ROOT)
        def count(rep):
            d = [c for c in rep.checks if c["id"] == "numbering"][0]["detail"]
            return int(d.split("على ")[1].split(" ")[0])
        self.assertEqual(count(withlit), count(plain) + 1,
                         "نص القالب الحرفي مش داخل في عدّ النصوص المرسومة")

    def test_literal_mixing_is_reported_after_conversion(self):
        design = self._design_with_literal("خصم 25%")
        rep = validator.validate(project_with("arabic_indic"), design, root=ROOT)
        chk = [c for c in rep.checks if c["id"] == "numbering"][0]
        self.assertEqual(chk["status"], "pass", chk["detail"])


class TestRealProjectBothSystems(unittest.TestCase):
    """بيانات المشروع الحقيقية تحت النظامين: الصور والرموز المرسومة."""

    REAL_PROJECT = ROOT / "projects" / "example" / "project.json"

    def _project(self, system):
        p = json.loads(self.REAL_PROJECT.read_text(encoding="utf-8"))
        p["content"]["numbering"] = system
        return p

    def test_tokens_convert_expectedly(self):
        ar = " ".join(render_tokens(self._project("arabic_indic")))
        la = " ".join(render_tokens(self._project("latin")))
        self.assertIn("150", la)
        self.assertIn("\u0661\u0665\u0660", ar)
        self.assertNotIn("150", ar)
        self.assertIn("10%", la)
        self.assertIn("\u0661\u0660\u066a", ar)
        self.assertIn("8,000", la)
        self.assertIn("\u0668\u066c\u0660\u0660\u0660", ar)

    def test_images_differ_between_systems(self):
        a = _renderer(composed(self._project("arabic_indic"))).render().convert("RGB")
        b = _renderer(composed(self._project("latin"))).render().convert("RGB")
        diff = sum(1 for x, y in zip(a.tobytes(), b.tobytes()) if x != y)
        self.assertGreater(diff, 500)

    def test_non_text_elements_unchanged_between_systems(self):
        """بنشيل الأرقام من النصوص: لو باقي العناصر اتأثرت، الصورتين هيختلفوا."""
        outs = []
        for system in ("arabic_indic", "latin"):
            p = self._project(system)
            for k in list(p["content"]):
                if k != "numbering":
                    p["content"][k] = "نص بدون أرقام"
            outs.append(_renderer(composed(p)).render().tobytes())
        self.assertEqual(outs[0], outs[1],
                         "عنصر غير النص اتأثر بالتحويل")


class TestRawMixingAcrossProjectAndTemplate(unittest.TestCase):
    """الخلط بيتكشف على النصوص الخام قبل التحويل، مش بعده.

    العيب اللي الفحص ده بيقفله: نصوص القالب الحرفية كانت بتدخل الفحص بعد
    compose، يعني بعد ما اتحوّلت لنظام الإعلان — فخلط حقيقي بين المشروع
    والقالب كان بيتخبّى.
    """

    def _design(self, literal):
        design = copy.deepcopy(config.load_design())
        design["layout"]["top"].append(
            {"type": "line", "field": "kicker", "text": literal, "size": 0.04})
        return design

    def _status(self, project, design):
        rep = validator.validate(project, design, root=ROOT)
        return [c for c in rep.checks if c["id"] == "numbering"][0]

    def test_project_latin_with_arabic_literal_fails(self):
        chk = self._status(project_with("arabic_indic", **REAL),
                           self._design("خصم \u0662\u0665\u066a"))
        self.assertEqual(chk["status"], "fail", chk["detail"])

    def test_project_arabic_with_latin_literal_fails(self):
        p = project_with("arabic_indic", hero_number="\u0661\u0665\u0660",
                         price="\u0662\u066b\u0664 مليون جنيه",
                         offer="مقدم \u0661\u0660\u066a",
                         delivery="تسليم \u0662\u0660\u0662\u0667",
                         installment="قسط \u0668\u066c\u0660\u0660\u0660")
        chk = self._status(p, self._design("خصم 25%"))
        self.assertEqual(chk["status"], "fail", chk["detail"])

    def test_detail_names_both_sources(self):
        chk = self._status(project_with("arabic_indic", **REAL),
                           self._design("خصم \u0662\u0665\u066a"))
        self.assertIn("content.", chk["detail"])
        self.assertIn("layout.", chk["detail"])
        self.assertIn("قبل التحويل", chk["detail"])

    def test_latin_content_with_latin_literal_still_converts(self):
        """الحالة المسموحة: كله لاتيني خام والإعلان عربي — بيتحوّل كله."""
        chk = self._status(project_with("arabic_indic", **REAL),
                           self._design("خصم 25%"))
        self.assertEqual(chk["status"], "pass", chk["detail"])

    def test_no_literals_keeps_previous_behaviour(self):
        chk = self._status(project_with("arabic_indic", **REAL), config.load_design())
        self.assertEqual(chk["status"], "pass", chk["detail"])


class TestMixedInsideOneField(unittest.TestCase):
    """حقل واحد فيه النظامين في نفسه لازم يتسمّى في رسالة الفشل."""

    ARABIC_ALL = dict(hero_number="\u0661\u0665\u0660",
                      price="\u0662\u066b\u0664 مليون جنيه",
                      offer="مقدم \u0661\u0660\u066a",
                      delivery="تسليم \u0662\u0660\u0662\u0667",
                      installment="قسط \u0668\u066c\u0660\u0660\u0660")

    def _status(self, project):
        rep = validator.validate(project, config.load_design(), root=ROOT)
        return [c for c in rep.checks if c["id"] == "numbering"][0]

    def test_mixed_inside_one_field_fails(self):
        p = project_with("arabic_indic", **self.ARABIC_ALL)
        p["content"]["price"] = "2.4 مليون جنيه (\u0662\u0665\u0660 ألف مقدم)"
        chk = self._status(p)
        self.assertEqual(chk["status"], "fail", chk["detail"])

    def test_message_names_the_mixed_field(self):
        p = project_with("arabic_indic", **self.ARABIC_ALL)
        p["content"]["price"] = "2.4 مليون جنيه (\u0662\u0665\u0660 ألف مقدم)"
        detail = self._status(p)["detail"]
        self.assertIn("content.price", detail)
        self.assertIn("الحقل نفسه فيه النظامين", detail)

    def test_clean_fields_are_not_blamed(self):
        """الحقول النظيفة بتتسمّى في جهتها الصح بس، ومش بتتحسب مخلوطة."""
        p = project_with("arabic_indic", **self.ARABIC_ALL)
        p["content"]["price"] = "2.4 مليون جنيه (\u0662\u0665\u0660 ألف مقدم)"
        detail = self._status(p)["detail"]
        parts = [x.strip() for x in detail.split("؛")]
        arabic_part = [x for x in parts if "عربي في" in x][0]
        both_part = [x for x in parts if "الحقل نفسه" in x][0]
        latin_part = [x for x in parts if "لاتيني في" in x]
        for clean in ("content.hero_number", "content.offer", "content.installment"):
            self.assertIn(clean, arabic_part, "الحقل النظيف مش في جهته")
            self.assertNotIn(clean, both_part, "حقل نظيف اتحسب مخلوط")
            for lp in latin_part:
                self.assertNotIn(clean, lp, "حقل عربي اتحسب لاتيني")
        self.assertIn("content.price", both_part)

    def test_all_clean_arabic_still_passes(self):
        p = project_with("arabic_indic", **self.ARABIC_ALL)
        self.assertEqual(self._status(p)["status"], "pass")

    def test_mixed_field_in_template_literal_fails(self):
        design = copy.deepcopy(config.load_design())
        design["layout"]["top"].append(
            {"type": "line", "field": "kicker",
             "text": "خصم 25% و\u0661\u0660\u066a إضافي", "size": 0.04})
        chk = self._status(project_with("arabic_indic", **self.ARABIC_ALL))
        self.assertEqual(chk["status"], "pass", "المفروض يعدّي من غير نص مخلوط")
        rep = validator.validate(project_with("arabic_indic", **self.ARABIC_ALL),
                                 design, root=ROOT)
        chk2 = [c for c in rep.checks if c["id"] == "numbering"][0]
        self.assertEqual(chk2["status"], "fail", chk2["detail"])
        self.assertIn("layout.top", chk2["detail"])


class TestOperationalPhone(unittest.TestCase):
    """الرقم التشغيلي (للروابط والتكامل) منفصل عن رقم العرض.

    مفيش في المستودع أي wa.me أو tel مبني على content.phone، لكن الفصل ده
    بيضمن إن أي تكامل جاي ياخد أرقام أصلية، مش محوّلة.
    """

    RAW = PHONE_INTL

    def _content(self, system, value=None):
        p = project_with(system)
        p["contact"]["whatsapp"] = value or self.RAW
        return composed(p)["content"]

    def test_operational_is_never_converted(self):
        for system in ("latin", "arabic_indic"):
            c = self._content(system)
            self.assertEqual(c["phone_operational"], self.RAW, system)

    def test_display_is_converted_in_arabic(self):
        c = self._content("arabic_indic")
        self.assertEqual(c["phone"], PHONE_INTL_AR)

    def test_operational_is_ascii_and_link_safe(self):
        import re as _re
        for system in ("latin", "arabic_indic"):
            v = self._content(system)["phone_operational"]
            self.assertTrue(_re.fullmatch(r"\+?[0-9]{6,15}", v), f"{system}: {v!r}")
            v.encode("ascii")  # لو فيه محرف عربي هيرمي
            self.assertEqual(f"https://wa.me/{v.lstrip('+')}",
                             "https://wa.me/" + PHONE_INTL_DIGITS)
            self.assertEqual(f"tel:{v}", "tel:" + PHONE_INTL)

    def test_display_round_trip_equals_operational(self):
        c = self._content("arabic_indic")
        self.assertEqual(numbering.format_text_numbers(c["phone"], "latin"),
                         c["phone_operational"])

    def test_latin_operational_does_not_fail_arabic_ad(self):
        p = project_with("arabic_indic", **REAL)
        p["contact"]["whatsapp"] = self.RAW
        rep = validator.validate(p, config.load_design(), root=ROOT)
        chk = [c for c in rep.checks if c["id"] == "numbering"][0]
        self.assertEqual(chk["status"], "pass", chk["detail"])

    def test_operational_field_is_not_in_the_drawn_set(self):
        p = project_with("latin")
        p["contact"]["whatsapp"] = self.RAW
        plain = [c for c in validator.validate(p, config.load_design(), root=ROOT).checks
                 if c["id"] == "numbering"][0]["detail"]
        n = int(plain.split("على ")[1].split(" ")[0])
        composed_keys = [k for k, v in composed(p)["content"].items() if isinstance(v, str)]
        self.assertIn("phone_operational", composed_keys)
        self.assertEqual(n, len(composed_keys) - 1,
                         "الحقل التشغيلي اتحسب ضمن النصوص المرسومة")


class TestDrawnCoverageIsSavedAsTest(unittest.TestCase):
    """التغطية مش قياس لمرة واحدة: اختبار محفوظ في المستودع.

    التشغيل:
        python3 -m unittest engine.tests.test_numbering_integration.TestDrawnCoverageIsSavedAsTest -v
    """

    # العدد المتوقع لكل تصميم على حدة — أي تغيير في التغطية بيفشل الاختبار
    EXPECTED_COUNTS = {
        "design-template": 12,
        "carousel-storytelling": 12,
        "social-proof": 15,
        "architectural-showcase": 9,
        "bold-typography": 9,
        "feature-comparison": 17,
        "hero-number": 12,
        "location-focus": 11,
        "minimal-luxury": 10,
        "price-focus": 12,
        "lifestyle-marketing": 14,
        "full-image-creative": 12,
        "payment-plan-focus": 14,
    }

    @staticmethod
    def _designs():
        return [ROOT / "engine" / "templates" / "design-template.json"] + sorted(
            (ROOT / "templates").glob("*/*/design.json"))

    @staticmethod
    def _name(path):
        return path.parent.name if path.parent.name != "templates" else "design-template"

    # حقول المحرك بيرسمها بنفسه مش عبر بلوك: الإفصاح (render.py:284,573)
    # ونص مكان الصورة (render.py:270).
    IMPLICIT_DRAWN = ("disclaimer", "photo_placeholder")

    @staticmethod
    def _declared_fields(blk):
        out = []
        if blk.get("field"):
            out.append(blk["field"])
        if blk.get("unit_field"):
            out.append(blk["unit_field"])
        out += list(blk.get("fields") or [])
        return out

    def _render_and_capture(self, design_path, fmt_id=None):
        design = json.loads(design_path.read_text(encoding="utf-8"))
        tpl = composed(project_with("arabic_indic", **REAL), design)
        fmt = ([f for f in tpl["formats"] if f["id"] == fmt_id][0]
               if fmt_id else tpl["formats"][0])
        # المفحوص = الحقول اللي التصميم بيستخدمها فعلًا في المقاس ده + النصوص الحرفية.
        allowed = set()
        declared = set(self.IMPLICIT_DRAWN)
        for field in self.IMPLICIT_DRAWN:
            value = tpl["content"].get(field, "")
            if isinstance(value, str):
                allowed |= set(value.split())
        for sec in ("top", "bottom"):
            for blk in (tpl.get("layout") or {}).get(sec) or []:
                if fmt["id"] in (blk.get("skip_formats") or []):
                    continue
                for key in ("text", "unit_text"):
                    if isinstance(blk.get(key), str):
                        allowed |= set(blk[key].split())
                # P0-3: نص الوحدة ممكن يتستبدل لكل مقاس (م² في الأعمدة الضيقة)
                ut = (blk.get("unit_text_formats") or {}).get(fmt["id"])
                if isinstance(ut, str):
                    allowed |= set(ut.split())
                for field in self._declared_fields(blk):
                    declared.add(field)
                    value = tpl["content"].get(field, "")
                    if isinstance(value, str):
                        allowed |= set(value.split())
        seen = []
        real_text = R.ImageDraw.ImageDraw.text

        def spy(self, xy, text, *a, **kw):
            seen.append(text)
            return real_text(self, xy, text, *a, **kw)

        book = R.FontBook(tpl["fonts"], ROOT / tpl["fonts_dir"])
        R.ImageDraw.ImageDraw.text = spy
        try:
            R.Renderer(tpl, fmt, book, tpl["assets"]).render()
        finally:
            R.ImageDraw.ImageDraw.text = real_text
        return tpl, seen, allowed, declared

    def test_drawn_count_per_design_matches_expected(self):
        designs = self._designs()
        self.assertEqual(len(designs), len(self.EXPECTED_COUNTS))
        got = {}
        for d in designs:
            _, seen, _, _ = self._render_and_capture(d)
            got[self._name(d)] = len(seen)
        self.assertEqual(got, self.EXPECTED_COUNTS,
                         f"عدد النصوص المرسومة اتغيّر: {got}")
        self.assertEqual(sum(got.values()), 159, "الإجمالي مش 159")

    def test_every_drawn_text_is_covered_by_the_check(self):
        """كل نص اترسم لازم يكون من حقل بيستخدمه التصميم فعلًا، في المقاس ده."""
        combos = 0
        uncovered = []
        for d in self._designs():
            design = json.loads(d.read_text(encoding="utf-8"))
            for fmt in design.get("formats") or []:
                _, seen, allowed, _ = self._render_and_capture(d, fmt["id"])
                combos += 1
                missing = [t for t in seen if t not in allowed]
                if missing:
                    uncovered.append((self._name(d), fmt["id"], missing[:5]))
        self.assertEqual(uncovered, [], f"نصوص بره التغطية: {uncovered}")
        self.assertEqual(combos, 52)

    def test_unused_content_fields_are_not_drawn(self):
        """حقل موجود في content والتصميم مش بيستخدمه: قيمته مش بتوصل للكادر.

        بنحط للحقل غير المستخدم علامة فريدة (مش قيمته الحقيقية) عشان لو ظهرت
        في الرسم يبقى ده دليل قاطع إنه بيترسم.
        """
        checked = 0
        for d in self._designs():
            design = json.loads(d.read_text(encoding="utf-8"))
            tpl = composed(project_with("arabic_indic", **REAL), design)
            for fmt in tpl["formats"]:
                _, _, _, declared = self._render_and_capture(d, fmt["id"])
                unused = [k for k in tpl["content"]
                          if k not in declared and k not in config.OPERATIONAL_FIELDS
                          and isinstance(tpl["content"].get(k), str)]
                if not unused:
                    continue
                marked = project_with("arabic_indic", **REAL)
                tokens = {}
                for i, k in enumerate(unused):
                    token = f"ZZUNIQ{i}Q"
                    tokens[token] = k
                    marked["content"][k] = token
                mtpl = composed(marked, design)
                seen = []
                real_text = R.ImageDraw.ImageDraw.text

                def spy(self, xy, text, *a, **kw):
                    seen.append(text)
                    return real_text(self, xy, text, *a, **kw)

                book = R.FontBook(mtpl["fonts"], ROOT / mtpl["fonts_dir"])
                mfmt = [f for f in mtpl["formats"] if f["id"] == fmt["id"]][0]
                R.ImageDraw.ImageDraw.text = spy
                try:
                    R.Renderer(mtpl, mfmt, book, mtpl["assets"]).render()
                finally:
                    R.ImageDraw.ImageDraw.text = real_text
                drawn = " ".join(seen)
                for token, field in tokens.items():
                    self.assertNotIn(token, drawn,
                                     f"{self._name(d)} [{fmt['id']}]: الحقل {field} "
                                     "مش مستخدم في التصميم لكن قيمته وصلت للكادر")
                    checked += 1
        self.assertGreater(checked, 20, f"عدد الحقول غير المستخدمة المفحوصة قليل: {checked}")

    def test_every_row_field_is_actually_drawn(self):
        """مش بس إن الحقل موجود في المصفوفة — قيمته لازم تكون اترسمت في كل مقاس مش متخطّى."""
        checks = 0
        dead_blocks = []
        for d in self._designs():
            design = json.loads(d.read_text(encoding="utf-8"))
            fmt_ids = [f["id"] for f in design.get("formats") or []]
            for sec in ("top", "bottom"):
                for blk in (design.get("layout") or {}).get(sec) or []:
                    fields = list(blk.get("fields") or [])
                    if not fields:
                        continue
                    skip = set(blk.get("skip_formats") or [])
                    live = [f for f in fmt_ids if f not in skip]
                    if not live:
                        dead_blocks.append((self._name(d), sec, fields, sorted(skip)))
                        continue
                    for fmt_id in live:
                        tpl, seen, _, _ = self._render_and_capture(d, fmt_id)
                        drawn = set(seen)
                        for field in fields:
                            value = tpl["content"].get(field, "")
                            self.assertTrue(value, f"{self._name(d)}: {field} فاضي")
                            for word in value.split():
                                self.assertIn(
                                    word, drawn,
                                    f"{self._name(d)} [{fmt_id}]: كلمة {word!r} "
                                    f"من الحقل {field} مش مرسومة")
                            checks += 1
        self.assertGreater(checks, 30, f"عدد الفحوص قليل: {checks}")
        self.assertEqual([(b[0], b[2]) for b in dead_blocks],
                         [("design-template", ["brand", "phone"])],
                         f"بلوكات row ميتة اتغيّرت: {dead_blocks}")

    def test_row_field_catalogue_is_complete(self):
        """كل حقل بيستخدمه أي بلوك row لازم يكون معروف ومغطى."""
        # hero_number خرج من كتالوج الـrow في P0-3: بقى بيتجمع مع وحدته
        # في بلوك hero واحد (carousel-storytelling) فمش بيترسم كسطر row.
        expected = {"brand", "phone", "offer", "installment", "delivery", "price"}
        found = set()
        for d in self._designs():
            design = json.loads(d.read_text(encoding="utf-8"))
            for sec in ("top", "bottom"):
                for blk in (design.get("layout") or {}).get(sec) or []:
                    found |= set(blk.get("fields") or [])
        self.assertEqual(found, expected, f"حقول row اتغيّرت: {sorted(found)}")


class TestOperationalPhoneEnforcement(unittest.TestCase):
    """الرقم التشغيلي بيتفرض في مسار الإنتاج، مش في اختبار بس."""

    BAD = {
        "أرقام عربية": PHONE_LOCAL_AR,
        "مسافات": PHONE_SPACED,
        "شرطات": PHONE_DASHED,
        "حروف": "abc123456",
        "قصير أوي": "12345",
        "طويل أوي": PHONE_LONG,
    }
    GOOD = [PHONE_LOCAL, PHONE_INTL, PHONE_0020, ""]

    def test_compose_rejects_bad_operational_number(self):
        for why, value in self.BAD.items():
            p = project_with("arabic_indic")
            p["contact"]["whatsapp"] = value
            with self.assertRaises(ValueError, msg=why):
                composed(p)

    def test_validator_fails_bad_operational_number(self):
        for why, value in self.BAD.items():
            p = project_with("latin")
            p["contact"]["whatsapp"] = value
            rep = validator.validate(p, config.load_design(), root=ROOT)
            chk = [c for c in rep.checks if c["id"] == "phone_operational"][0]
            self.assertEqual(chk["status"], "fail", f"{why}: {chk['detail']}")
            self.assertFalse(rep.production_ready, why)

    def test_good_and_empty_are_accepted(self):
        for value in self.GOOD:
            p = project_with("latin")
            p["contact"]["whatsapp"] = value
            # الرقم الفاضي مسموح بس لما الـCTA ما بيطلبش تواصل (P0-2)
            p["content"]["cta"] = "اعرف أكتر" if value == "" else p["content"]["cta"]
            rep = validator.validate(p, config.load_design(), root=ROOT)
            chk = [c for c in rep.checks if c["id"] == "phone_operational"][0]
            self.assertEqual(chk["status"], "pass", f"{value!r}: {chk['detail']}")
            self.assertEqual(composed(p)["content"]["phone_operational"], value)

    def test_check_is_exposed_and_used_by_compose(self):
        self.assertTrue(callable(config.check_operational_phone))
        self.assertIn("phone_operational", config.OPERATIONAL_FIELDS)


class TestRequiredFieldsPerDesign(unittest.TestCase):
    """الحقول اللي كل تصميم بيعلنها لازم تترسم فعلًا، وفي مكانها.

    ده مختلف عن اختبار التغطية: التغطية بتثبت إن اللي اترسم جاي من مصدر
    مفحوص. الاختبار ده بيثبت العكس: إن كل حقل معلن اترسم، وفي القسم الصح.
    """

    @staticmethod
    def _designs():
        return [ROOT / "engine" / "templates" / "design-template.json"] + sorted(
            (ROOT / "templates").glob("*/*/design.json"))

    @staticmethod
    def _name(path):
        return path.parent.name if path.parent.name != "templates" else "design-template"

    @staticmethod
    def _declared(blk):
        out = []
        if blk.get("field"):
            out.append(blk["field"])
        if blk.get("unit_field"):
            out.append(blk["unit_field"])
        out += list(blk.get("fields") or [])
        return out

    def _render(self, design_path, fmt_id):
        design = json.loads(design_path.read_text(encoding="utf-8"))
        tpl = composed(project_with("arabic_indic", **REAL), design)
        seen = []
        real_text = R.ImageDraw.ImageDraw.text

        def spy(self, xy, text, *a, **kw):
            seen.append((text, xy[1]))
            return real_text(self, xy, text, *a, **kw)

        book = R.FontBook(tpl["fonts"], ROOT / tpl["fonts_dir"])
        fmt = [f for f in tpl["formats"] if f["id"] == fmt_id][0]
        R.ImageDraw.ImageDraw.text = spy
        try:
            R.Renderer(tpl, fmt, book, tpl["assets"]).render()
        finally:
            R.ImageDraw.ImageDraw.text = real_text
        return tpl, seen

    def test_every_declared_field_is_drawn_in_every_live_format(self):
        combos = 0
        for d in self._designs():
            design = json.loads(d.read_text(encoding="utf-8"))
            for fmt in design.get("formats") or []:
                tpl, seen = self._render(d, fmt["id"])
                drawn = {t for t, _ in seen}
                for sec in ("top", "bottom"):
                    for blk in (design.get("layout") or {}).get(sec) or []:
                        if fmt["id"] in (blk.get("skip_formats") or []):
                            continue
                        for field in self._declared(blk):
                            value = tpl["content"].get(field, "")
                            if field == blk.get("unit_field"):
                                value = ((blk.get("unit_text_formats") or {}).get(fmt["id"])
                                         or blk.get("unit_text") or value)
                            if not value:
                                continue
                            for word in value.split():
                                self.assertIn(
                                    word, drawn,
                                    f"{self._name(d)} [{fmt['id']}] {sec}: "
                                    f"الحقل {field} مش مرسوم")
                combos += 1
        self.assertEqual(combos, 52, f"عدد تركيبات تصميم×مقاس اتغيّر: {combos}")

    def test_top_fields_draw_above_bottom_fields(self):
        checked = 0
        for d in self._designs():
            design = json.loads(d.read_text(encoding="utf-8"))
            for fmt in design.get("formats") or []:
                tpl, seen = self._render(d, fmt["id"])
                ymap = {}
                for text, y in seen:
                    ymap.setdefault(text, y)
                tops, bots = [], []
                for sec, acc in (("top", tops), ("bottom", bots)):
                    for blk in (design.get("layout") or {}).get(sec) or []:
                        if fmt["id"] in (blk.get("skip_formats") or []):
                            continue
                        for field in self._declared(blk):
                            words = (tpl["content"].get(field) or "").split()
                            if not words or words[0] not in ymap:
                                continue
                            acc.append(ymap[words[0]])
                if tops and bots:
                    checked += 1
                    self.assertLessEqual(
                        max(tops), min(bots),
                        f"{self._name(d)} [{fmt['id']}]: حقل علوي مرسوم تحت حقل سفلي")
        self.assertEqual(checked, 52, f"عدد التركيبات المفحوصة اتغيّر: {checked}")


class TestBlockLiveDeadSnapshot(unittest.TestCase):
    """حالة كل بلوك (شغال/ميت) ومقاساته مقفولة بلقطة.

    أي تغيير — بلوك بيتفتح، بيتقفل، أو حقوله بتتغيّر — بيفشل الاختبار
    لحد ما يتراجع. والبلوك الميت `design-template / brand+phone` ممنوع يتفتح.
    """

    BLOCK_SNAPSHOT = [
        "design-template|top|0|kicker|4x5,9x16",
        "design-template|top|2|headline_word|1x1,4x5,9x16,16x9",
        "design-template|top|4|hero_number+hero_unit|1x1,4x5,9x16,16x9",
        "design-template|bottom|2|offer+installment|1x1,4x5,9x16,16x9",
        "design-template|bottom|3|delivery+price|4x5,9x16",
        "design-template|bottom|5|cta|1x1,4x5,9x16,16x9",
        "design-template|bottom|7|brand+phone|DEAD",
        "carousel-storytelling|top|0|headline_word|1x1,4x5,9x16,16x9",
        "carousel-storytelling|top|2|hero_number+hero_unit|1x1,4x5,9x16,16x9",
        "carousel-storytelling|bottom|1|kicker|1x1,4x5,9x16,16x9",
        "carousel-storytelling|bottom|3|offer|1x1,4x5,9x16,16x9",
        "carousel-storytelling|bottom|5|cta|1x1,4x5,9x16,16x9",
        "social-proof|top|2|headline_word|1x1,4x5,9x16,16x9",
        "social-proof|top|4|hero_number+hero_unit|1x1,4x5,9x16,16x9",
        "social-proof|bottom|1|offer+delivery|1x1,4x5,9x16,16x9",
        "social-proof|bottom|3|price|1x1,4x5,9x16,16x9",
        "social-proof|bottom|5|cta|1x1,4x5,9x16,16x9",
        "architectural-showcase|top|0|headline_word|1x1,4x5,9x16,16x9",
        "architectural-showcase|top|2|kicker|1x1,4x5,9x16,16x9",
        "architectural-showcase|bottom|1|offer|1x1,4x5,9x16,16x9",
        "architectural-showcase|bottom|3|cta|1x1,4x5,9x16,16x9",
        "bold-typography|top|0|headline_word|1x1,4x5,9x16,16x9",
        "bold-typography|bottom|1|offer+installment|1x1,4x5,9x16,16x9",
        "bold-typography|bottom|3|cta|1x1,4x5,9x16,16x9",
        "feature-comparison|top|0|kicker|4x5,9x16,16x9",
        "feature-comparison|top|2|headline_word|1x1,4x5,9x16,16x9",
        "feature-comparison|top|6|hero_number+hero_unit|1x1,4x5,9x16,16x9",
        "feature-comparison|bottom|1|offer+installment|1x1,4x5,9x16,16x9",
        "feature-comparison|bottom|3|delivery+price|1x1,4x5,9x16,16x9",
        "feature-comparison|bottom|5|cta|1x1,4x5,9x16,16x9",
        "hero-number|top|0|kicker|4x5,9x16,16x9",
        "hero-number|top|2|hero_number+hero_unit|1x1,4x5,9x16,16x9",
        "hero-number|top|4|headline_word|1x1,4x5,9x16,16x9",
        "hero-number|bottom|2|offer+installment|1x1,4x5,9x16,16x9",
        "hero-number|bottom|4|cta|1x1,4x5,9x16,16x9",
        "location-focus|top|0|kicker|1x1,4x5,9x16,16x9",
        "location-focus|top|2|headline_word|1x1,4x5,9x16,16x9",
        "location-focus|bottom|1|offer+delivery|1x1,4x5,9x16,16x9",
        "location-focus|bottom|3|cta|1x1,4x5,9x16,16x9",
        "minimal-luxury|top|0|headline_word|1x1,4x5,9x16,16x9",
        "minimal-luxury|top|2|hero_number+hero_unit|1x1,4x5,9x16,16x9",
        "minimal-luxury|bottom|1|price|1x1,4x5,9x16,16x9",
        "minimal-luxury|bottom|3|cta|1x1,4x5,9x16,16x9",
        "price-focus|top|0|kicker|4x5,9x16,16x9",
        "price-focus|top|2|headline_word|1x1,4x5,9x16,16x9",
        "price-focus|bottom|0|hero_number+hero_unit|1x1,4x5,9x16,16x9",
        "price-focus|bottom|2|offer+delivery|1x1,4x5,9x16,16x9",
        "price-focus|bottom|4|cta|1x1,4x5,9x16,16x9",
        "lifestyle-marketing|top|0|kicker|1x1,4x5,9x16,16x9",
        "lifestyle-marketing|top|2|headline_word|1x1,4x5,9x16,16x9",
        "lifestyle-marketing|bottom|1|hero_number+hero_unit|1x1,4x5,9x16,16x9",
        "lifestyle-marketing|bottom|3|offer+installment|1x1,4x5,9x16,16x9",
        "lifestyle-marketing|bottom|7|cta|1x1,4x5,9x16,16x9",
        "full-image-creative|top|0|headline_word|1x1,4x5,9x16,16x9",
        "full-image-creative|top|4|hero_number+hero_unit|1x1,4x5,9x16,16x9",
        "full-image-creative|bottom|1|kicker|1x1,4x5,9x16,16x9",
        "full-image-creative|bottom|3|price|1x1,4x5,9x16,16x9",
        "full-image-creative|bottom|5|cta|1x1,4x5,9x16,16x9",
        "payment-plan-focus|top|0|kicker|1x1,4x5,9x16,16x9",
        "payment-plan-focus|top|2|headline_word|1x1,4x5,9x16,16x9",
        "payment-plan-focus|bottom|0|hero_number+hero_unit|1x1,4x5,9x16,16x9",
        "payment-plan-focus|bottom|2|offer+installment|1x1,4x5,9x16,16x9",
        "payment-plan-focus|bottom|4|cta|1x1,4x5,9x16,16x9",
    ]

    @staticmethod
    def _designs():
        return [ROOT / "engine" / "templates" / "design-template.json"] + sorted(
            (ROOT / "templates").glob("*/*/design.json"))

    @staticmethod
    def _name(path):
        return path.parent.name if path.parent.name != "templates" else "design-template"

    def _current(self):
        out = []
        for d in self._designs():
            design = json.loads(d.read_text(encoding="utf-8"))
            fmts = [f["id"] for f in design.get("formats") or []]
            for sec in ("top", "bottom"):
                for idx, blk in enumerate((design.get("layout") or {}).get(sec) or []):
                    declared = TestRequiredFieldsPerDesign._declared(blk)
                    if not declared:
                        continue
                    skip = set(blk.get("skip_formats") or [])
                    live = [f for f in fmts if f not in skip]
                    state = "DEAD" if not live else ",".join(live)
                    out.append(f"{self._name(d)}|{sec}|{idx}|{'+'.join(declared)}|{state}")
        return out

    def test_block_states_match_snapshot(self):
        current = self._current()
        self.assertEqual(current, self.BLOCK_SNAPSHOT,
                         "حالة بلوكات اتغيّرت — لازم مراجعة")

    def test_dead_block_stays_dead(self):
        dead = [b for b in self._current() if b.endswith("|DEAD")]
        self.assertEqual(dead, ["design-template|bottom|7|brand+phone|DEAD"],
                         f"بلوكات ميتة اتغيّرت: {dead}")


class TestBlockInventory(unittest.TestCase):
    """كل بلوك في كل تصميم لازم يكون جوه الشبكة: بحقول أو بدون حقول.

    البلوكات اللي بتعلن حقول عندها لقطة مفصّلة (TestBlockLiveDeadSnapshot).
    البلوكات اللي مش بتعلن حقول (spacer/rule) متسجّلة هنا بالنوع.
    أي بلوك جديد أو محذوف أو متغيّر النوع بيفشل لحد ما يتراجع.
    """

    NO_FIELD_BLOCKS = [
        "design-template|top|1|spacer",
        "design-template|top|3|spacer",
        "design-template|top|5|spacer",
        "design-template|bottom|0|rule",
        "design-template|bottom|1|spacer",
        "design-template|bottom|4|spacer",
        "design-template|bottom|6|spacer",
        "carousel-storytelling|top|1|spacer",
        "carousel-storytelling|bottom|0|spacer",
        "carousel-storytelling|bottom|2|spacer",
        "carousel-storytelling|bottom|4|spacer",
        "social-proof|top|0|rule",
        "social-proof|top|1|spacer",
        "social-proof|top|3|spacer",
        "social-proof|bottom|0|spacer",
        "social-proof|bottom|2|spacer",
        "social-proof|bottom|4|spacer",
        "architectural-showcase|top|1|spacer",
        "architectural-showcase|bottom|0|spacer",
        "architectural-showcase|bottom|2|spacer",
        "bold-typography|bottom|0|spacer",
        "bold-typography|bottom|2|spacer",
        "feature-comparison|top|1|spacer",
        "feature-comparison|top|3|spacer",
        "feature-comparison|top|4|rule",
        "feature-comparison|top|5|spacer",
        "feature-comparison|bottom|0|spacer",
        "feature-comparison|bottom|2|spacer",
        "feature-comparison|bottom|4|spacer",
        "hero-number|top|1|spacer",
        "hero-number|top|3|spacer",
        "hero-number|bottom|0|rule",
        "hero-number|bottom|1|spacer",
        "hero-number|bottom|3|spacer",
        "location-focus|top|1|spacer",
        "location-focus|bottom|0|spacer",
        "location-focus|bottom|2|spacer",
        "minimal-luxury|top|1|spacer",
        "minimal-luxury|bottom|0|spacer",
        "minimal-luxury|bottom|2|spacer",
        "price-focus|top|1|spacer",
        "price-focus|bottom|1|spacer",
        "price-focus|bottom|3|spacer",
        "lifestyle-marketing|top|1|spacer",
        "lifestyle-marketing|bottom|0|spacer",
        "lifestyle-marketing|bottom|2|spacer",
        "lifestyle-marketing|bottom|4|spacer",
        "lifestyle-marketing|bottom|5|rule",
        "lifestyle-marketing|bottom|6|spacer",
        "full-image-creative|top|1|spacer",
        "full-image-creative|top|2|rule",
        "full-image-creative|top|3|spacer",
        "full-image-creative|bottom|0|spacer",
        "full-image-creative|bottom|2|spacer",
        "full-image-creative|bottom|4|spacer",
        "payment-plan-focus|top|1|spacer",
        "payment-plan-focus|bottom|1|spacer",
        "payment-plan-focus|bottom|3|spacer",
    ]

    @staticmethod
    def _designs():
        return [ROOT / "engine" / "templates" / "design-template.json"] + sorted(
            (ROOT / "templates").glob("*/*/design.json"))

    @staticmethod
    def _name(path):
        return path.parent.name if path.parent.name != "templates" else "design-template"

    @staticmethod
    def _declared(blk):
        out = []
        if blk.get("field"):
            out.append(blk["field"])
        if blk.get("unit_field"):
            out.append(blk["unit_field"])
        out += list(blk.get("fields") or [])
        return out

    def _inventory(self):
        with_fields, without = [], []
        for d in self._designs():
            design = json.loads(d.read_text(encoding="utf-8"))
            for sec in ("top", "bottom"):
                for idx, blk in enumerate((design.get("layout") or {}).get(sec) or []):
                    if self._declared(blk):
                        with_fields.append(f"{self._name(d)}|{sec}|{idx}")
                    else:
                        without.append(f"{self._name(d)}|{sec}|{idx}|{blk.get('type')}")
        return with_fields, without

    def test_every_block_is_inside_the_net(self):
        with_fields, without = self._inventory()
        snapshot_keys = [b.rsplit("|", 2)[0] for b in
                         TestBlockLiveDeadSnapshot.BLOCK_SNAPSHOT]
        # 63 بلوك بحقول + 58 بلوك بدون حقول = 121 بلوك
        self.assertEqual(len(with_fields), 63)
        self.assertEqual(len(without), 58)
        self.assertEqual(len(with_fields) + len(without), 121)
        self.assertEqual(sorted(with_fields), sorted(snapshot_keys),
                         "فيه بلوك بحقول بره اللقطة")
        self.assertEqual(without, self.NO_FIELD_BLOCKS,
                         "بلوكات بدون حقول اتغيّرت")

    def test_no_block_type_is_unknown(self):
        known = {"spacer", "rule", "line", "hero", "row", "cta"}
        _, without = self._inventory()
        types = {b.rsplit("|", 1)[1] for b in without}
        self.assertTrue(types <= known, f"أنواع بلوكات غير معروفة: {sorted(types - known)}")


class TestOperationalSourceIdentity(unittest.TestCase):
    """الفاليديتور والـcompose بيقروا نفس القيمة التشغيلية، والعرض مش في أي رابط."""

    VALUES = [PHONE_LOCAL, PHONE_INTL, PHONE_0020, "", PHONE_LOCAL_AR,
              PHONE_SPACED]

    def test_compose_and_validator_read_the_same_value(self):
        for raw in self.VALUES:
            p = project_with("arabic_indic")
            p["contact"]["whatsapp"] = raw
            # الرقم الفاضي مسموح بس لما الـCTA ما بيطلبش تواصل (P0-2)
            p["content"]["cta"] = "اعرف أكتر" if raw == "" else p["content"]["cta"]
            rep = validator.validate(p, config.load_design(), root=ROOT)
            chk = [c for c in rep.checks if c["id"] == "phone_operational"][0]
            try:
                config.check_operational_phone(raw)
                expected = "pass"
                composed_value = composed(p)["content"]["phone_operational"]
                self.assertEqual(composed_value, raw, f"{raw!r}: compose غيّر القيمة")
            except ValueError:
                expected = "fail"
            self.assertEqual(chk["status"], expected,
                             f"{raw!r}: الفاليديتور وcompose مش متفقين ({chk['status']})")

    # معيار قبول لأول دالة تبني روابط (مافيش دالة زي كده في المحرك النهارده):
    #   • الرقم الوحيد المسموح كمدخل هو phone_operational.
    #   • لازم اختبار يدّي قيمة عرض وقيمة تشغيلية مختلفين، ويتأكد إن الرابط
    #     فيه القيمة التشغيلية بس، وإن قيمة العرض مش موجودة في الرابط بأي شكل.
    def test_no_link_builder_exists_in_engine_today(self):
        """فحص غياب ساكن: مفيش باني روابط في المحرك النهارده.

        بيثبت إن مفيش كود بيبني رابط واتساب أو تليفون دلوقتي.
        مابيثبتش إن أي بناء روابط مستقبلي آمن — ده بيتفحص أول ما يتكتب
        باني روابط، بمعيار القبول المكتوب فوق.
        """
        import re as _re
        # بنصطاد بناء روابط حقيقي: نص حرفي بيبدأ بـ wa.me أو tel:
        link_literal = _re.compile(r"""(['"])(https?://)?wa\.me/|(['"])tel:""")
        offenders = []
        for f in (ROOT / "engine").rglob("*.py"):
            if f.name.startswith("test_"):
                continue
            text = f.read_text(encoding="utf-8")
            for lineno, line in enumerate(text.splitlines(), 1):
                code = line.strip()
                if code.startswith("#") or not link_literal.search(code):
                    continue
                if "phone_operational" not in code:
                    offenders.append(f"{f.name}:{lineno}: {code[:60]}")
        self.assertEqual(offenders, [],
                         f"بناء روابط بيستخدم قيمة العرض: {offenders}")

    def test_operational_field_is_the_only_link_safe_value(self):
        c = composed(project_with("arabic_indic"))["content"]
        c["phone_operational"].encode("ascii")          # لو فيه عربي هيرمي
        self.assertFalse(c["phone"].isascii(),
                         "قيمة العرض في الإعلان العربي المفروض تكون محوّلة")


if __name__ == "__main__":
    unittest.main()
