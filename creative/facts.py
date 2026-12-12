# -*- coding: utf-8 -*-
"""facts.py — قراءة بيانات المشروع واستخراج الحقائق وتصنيفها.

قاعدة واحدة: أي رقم بيظهر في إعلان لازم يكون جاي من هنا. اللي مش موجود =
`missing` وبيتحوّل تحذير في المراجعة، وممنوع يدخل النسخة النهائية.
"""
from __future__ import annotations

import json
import re
import sys
from dataclasses import dataclass, field
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "engine"))

import numbering  # noqa: E402

MISSING_PREFIXES = ("<", "«")
MISSING_WORDS = ("todo", "tbd", "n/a", "")

AR_DIGITS = "٠١٢٣٤٥٦٧٨٩"
DIGIT_RE = re.compile(r"[0-9%s]" % AR_DIGITS)


def is_missing(value) -> bool:
    if value is None:
        return True
    if isinstance(value, (int, float)):
        return False
    s = str(value).strip()
    return s.startswith(MISSING_PREFIXES) or s.lower() in MISSING_WORDS


def to_latin_digits(text: str) -> str:
    """توحيد الأرقام للاتينية عشان التحليل، من غير ما نغيّر النص المعروض."""
    out = []
    for ch in str(text):
        if ch in AR_DIGITS:
            out.append(str(AR_DIGITS.index(ch)))
        elif ch in "\u066c\u066b\u066a":  # فواصل عربية
            out.append({"\u066c": ",", "\u066b": ".", "\u066a": "%"}[ch])
        else:
            out.append(ch)
    return "".join(out)


def localize_numbers(text: str, system: str = "arabic_indic") -> str:
    """توحيد صيغة الأرقام في نص معروض حسب نظام الإعلان (ممنوع خلط النظامين)."""
    if text is None:
        return ""
    out = str(text)
    if system == "arabic_indic":
        out = out.replace(",", "\u066c").replace("%", "\u066a")
        out = re.sub(r"(?<=[0-9\u0660-\u0669])\.(?=[0-9])", "\u066b", out)
        out = out.translate(str.maketrans("0123456789", AR_DIGITS))
    else:
        out = (out.replace("\u066c", ",").replace("\u066b", ".").replace("\u066a", "%")
               .translate(str.maketrans(AR_DIGITS, "0123456789")))
    return out


# ---------- نطق الأرقام بالعامية (الـVO ممنوع فيه أرقام مكتوبة) ----------
_ONES = ["صفر", "واحد", "اتنين", "تلاتة", "أربعة", "خمسة", "ستة", "سبعة", "تمانية",
         "تسعة", "عشرة", "حداشر", "اتناشر", "تلاتاشر", "أربعتاشر", "خمستاشر", "ستاشر",
         "سبعتاشر", "تمانتاشر", "تسعتاشر"]
_TENS = {20: "عشرين", 30: "تلاتين", 40: "أربعين", 50: "خمسين", 60: "ستين",
         70: "سبعين", 80: "تمانين", 90: "تسعين"}
_HUND = {100: "مية", 200: "ميتين", 300: "تلتمية", 400: "ربعمية", 500: "خمسمية",
         600: "ستمية", 700: "سبعمية", 800: "تمنمية", 900: "تسعمية"}


def _below_1000(n: int) -> str:
    parts = []
    h, rest = divmod(n, 100)
    if h:
        parts.append(_HUND[h * 100])
    if rest:
        if rest < 20:
            parts.append(_ONES[rest])
        else:
            t, o = divmod(rest, 10)
            if o:
                parts.append(_ONES[o] + " و" + _TENS[t * 10])
            else:
                parts.append(_TENS[t * 10])
    return " و".join(parts)


def spoken_number(value) -> str:
    """نطق مصري عامي لرقم. بيرجع نص من غير أي أرقام."""
    n = int(round(float(value)))
    if n < 0:
        return "سالب " + spoken_number(-n)
    if n < 1000:
        return _below_1000(n)
    millions, rest = divmod(n, 1_000_000)
    thousands, rest2 = divmod(rest, 1000)
    out = []
    if millions:
        if millions == 1:
            out.append("مليون")
        elif millions == 2:
            out.append("مليونين")
        else:
            out.append(_below_1000(millions) + " ملايين")
    if thousands:
        if thousands == 1:
            out.append("ألف")
        elif thousands == 2:
            out.append("ألفين")
        else:
            out.append(_below_1000(thousands) + " آلاف")
    if rest2:
        out.append(_below_1000(rest2))
    return " و".join(out)


LABEL_WORDS = ("تسليم", "قسط", "مقدم", "سعر", "مساحة")


def strip_label(text: str, label: str = "") -> str:
    """"تسليم 2027" -> "2027" و"قسط 8,000" -> "8,000" (الليبل بيتحط في التصميم).

    بيشيل بس كلمات الليبل المعروفة، مش أي كلمة تبدأ بنفس الحروف — عشان
    "مطور تجريبي" ما تتحولش لـ"تجريبي".
    """
    s = str(text).strip()
    for word in LABEL_WORDS:
        if s.startswith(word):
            rest = s[len(word):].strip(" :-")
            if rest and (rest[0].isdigit() or rest[0] in AR_DIGITS or len(rest) < len(s)):
                return rest
    return s


def numbers_in(text: str) -> list:
    """كل تسلسل رقمي في نص، بعد توحيد الأرقام."""
    return re.findall(r"[0-9]+(?:[.,][0-9]+)?", to_latin_digits(text))


@dataclass
class Fact:
    key: str
    label: str
    raw: object
    display: str = ""
    numeric: bool = False
    confirmed: bool = False
    source: str = ""

    @property
    def available(self) -> bool:
        return not is_missing(self.raw) and (self.display != "" or not self.numeric)

    def as_dict(self):
        return {
            "key": self.key, "label": self.label, "display": self.display,
            "numeric": self.numeric, "confirmed": self.confirmed,
            "available": self.available, "source": self.source,
        }


@dataclass
class Facts:
    project: dict
    source_path: str
    system: str = "arabic_indic"
    items: dict = field(default_factory=dict)
    missing: list = field(default_factory=list)
    warnings: list = field(default_factory=list)

    # ---------- البناء ----------
    @classmethod
    def load(cls, path) -> "Facts":
        p = Path(path)
        data = json.loads(p.read_text(encoding="utf-8"))
        return cls.from_project(data, str(path))

    @classmethod
    def from_project(cls, data: dict, source_path: str = "<memory>") -> "Facts":
        content = data.get("content") or {}
        prov = data.get("provenance") or {}
        system = content.get("numbering") or "arabic_indic"
        if system not in numbering.SYSTEMS:
            system = "arabic_indic"
        f = cls(project=data, source_path=source_path, system=system)
        f._extract(prov)
        return f

    def _disp(self, text, label=""):
        return localize_numbers(text, self.system)

    def _add(self, key, label, raw, display="", numeric=False, confirmed=False, source=""):
        if display:
            display = self._disp(display, label)
        fact = Fact(key=key, label=label, raw=raw, display=display, numeric=numeric,
                    confirmed=confirmed, source=source)
        self.items[key] = fact
        if not fact.available:
            self.missing.append(key)
        return fact

    def fmt(self, value, decimals=None) -> str:
        return numbering.format_number(value, self.system, decimals)

    def _extract(self, prov):
        pr = self.project.get("project") or {}
        ct = self.project.get("content") or {}
        brand = self.project.get("brand") or {}
        contact = self.project.get("contact") or {}
        assets = self.project.get("assets") or {}
        confirmed_numbers = bool(prov.get("numbers_confirmed_by_developer"))
        src = prov.get("source") or ""

        self._add("project_name", "اسم المشروع", pr.get("name"), str(pr.get("name") or ""))
        self._add("developer", "المطور", pr.get("developer"), str(pr.get("developer") or ""))
        self._add("location", "الموقع", pr.get("location"), str(pr.get("location") or ""))
        self._add("project_type", "نوع المشروع", pr.get("type"), str(pr.get("type") or ""))
        self._add("stage", "مرحلة المشروع", pr.get("stage"), str(pr.get("stage") or ""))
        self._add("tier", "الفئة", pr.get("tier"), str(pr.get("tier") or ""))
        self._add("units", "نوع الوحدات", pr.get("units"), str(pr.get("units") or ""))
        self._add("brand_name", "اسم العلامة", brand.get("name"), str(brand.get("name") or ""))
        self._add("disclaimer", "الإفصاح", ct.get("disclaimer"), str(ct.get("disclaimer") or ""))
        self._add("photo_source", "مصدر الصورة", assets.get("photo_source"),
                  str(assets.get("photo_source") or ""))

        # المساحة: "100–180 م²" أو "150 م²"
        areas = pr.get("areas")
        area_min = area_max = None
        if not is_missing(areas):
            nums = numbers_in(str(areas))
            vals = []
            for n in nums:
                try:
                    vals.append(float(n))
                except ValueError:
                    pass
            if vals:
                area_min = min(vals)
                area_max = max(vals)
        if area_min is not None:
            unit = "م²"
            disp = (self.fmt(int(area_min)) + "–" + self.fmt(int(area_max)) + " " + unit
                    if area_max and area_max != area_min else self.fmt(int(area_min)) + " " + unit)
            self._add("area", "المساحة", areas, disp, numeric=True,
                      confirmed=confirmed_numbers, source=src)
            self._add("area_min", "أقل مساحة", area_min, self.fmt(int(area_min)), numeric=True,
                      confirmed=confirmed_numbers, source=src)
            self._add("area_max", "أكبر مساحة", area_max, self.fmt(int(area_max)), numeric=True,
                      confirmed=confirmed_numbers, source=src)
            self._add("area_hero", "المساحة البطلة", area_max,
                      self.fmt(int(area_max)) + " م²", numeric=True,
                      confirmed=confirmed_numbers, source=src)
        else:
            self._add("area", "المساحة", areas, "", numeric=True, confirmed=False, source=src)

        # السعر كنص جاهز ("2.4 مليون جنيه") — بنحافظ على النص من غير حساب
        price = ct.get("price")
        if not is_missing(price):
            self._add("price", "السعر", price, strip_label(str(price).strip(), "السعر"),
                      numeric=True,
                      confirmed=confirmed_numbers, source=src)
        else:
            self._add("price", "السعر", price, "", numeric=True, confirmed=False, source=src)

        # المقدم: "مقدم 10%" → نسبة
        offer = ct.get("offer")
        pct = None
        if not is_missing(offer):
            m = re.search(r"([0-9]+(?:\.[0-9]+)?)\s*%", to_latin_digits(str(offer)))
            if m:
                pct = float(m.group(1))
                disp = numbering.format_percent(pct, self.system,
                                               0 if float(pct).is_integer() else None)
                self._add("down_payment", "المقدم", offer, disp, numeric=True,
                          confirmed=confirmed_numbers, source=src)
        if pct is None:
            self._add("down_payment", "المقدم", offer, "", numeric=True, confirmed=False, source=src)

        for key, label, raw in (("installment", "القسط", ct.get("installment")),
                                ("delivery", "التسليم", ct.get("delivery")),
                                ("hero_number", "الرقم البطل", ct.get("hero_number"))):
            if not is_missing(raw):
                self._add(key, label, raw, strip_label(str(raw).strip(), label),
                          numeric=bool(numbers_in(str(raw))),
                          confirmed=confirmed_numbers, source=src)
            else:
                self._add(key, label, raw, "", numeric=True, confirmed=False, source=src)

        # التواصل: عرض للعميل فقط، والرقم التشغيلي منفصل
        phone = contact.get("whatsapp")
        self._add("whatsapp_display", "رقم العرض", phone,
                  str(phone).strip() if not is_missing(phone) else "", numeric=True,
                  confirmed=True, source="contact.whatsapp")
        self._add("cta_label", "نص الدعوة", ct.get("cta"), str(ct.get("cta") or "").strip())

        # مميزات المشروع (نص حر من بيانات المشروع) — بتستخدم كسطر تفاصيل بديل
        sup = ct.get("supporting")
        if not is_missing(sup):
            self._add("features", "مميزات المشروع", sup, str(sup).strip(),
                      numeric=bool(numbers_in(str(sup))),
                      confirmed=confirmed_numbers, source=src)
        else:
            self._add("features", "مميزات المشروع", sup, "", numeric=True, confirmed=False,
                      source=src)

        aud = self.project.get("audience") or {}
        self._add("audience_primary", "الجمهور", aud.get("primary"),
                  str(aud.get("primary") or "").strip())
        self._add("audience_pain", "الاعتراض", aud.get("pain"), str(aud.get("pain") or "").strip())
        self._add("audience_desire", "الرغبة", aud.get("desire"),
                  str(aud.get("desire") or "").strip())

        # صيغ منطوقة للـVO (مفيش أرقام مكتوبة في الصوت)
        self._add_spoken()

        if not confirmed_numbers:
            self.warnings.append(
                "أرقام المشروع مش مؤكدة من المطور — ممنوع الإنتاج النهائي، المعاينة فقط")

    def _add_spoken(self):
        def num(key):
            it = self.items.get(key)
            if not it or not it.available:
                return ""
            raw = str(it.raw)
            nums = numbers_in(raw)
            if not nums:
                return ""
            try:
                value = float(nums[0].replace(",", ""))
            except ValueError:
                return ""
            if "مليون" in raw:
                value *= 1_000_000
            elif "ألف" in raw:
                value *= 1_000
            return spoken_number(value)

        down = self.items.get("down_payment")
        if down and down.available:
            m = re.search(r"([0-9]+(?:\.[0-9]+)?)", to_latin_digits(str(down.raw)))
            if m:
                self.items["down_payment_spoken"] = Fact(
                    "down_payment_spoken", "المقدم منطوق",
                    f"{spoken_number(float(m.group(1)))} في المية",
                    f"{spoken_number(float(m.group(1)))} في المية",
                    numeric=False, confirmed=down.confirmed, source=down.source)
        for key, label in (("installment", "القسط منطوق"), ("delivery", "التسليم منطوق"),
                           ("area_max", "المساحة منطوقة"), ("price", "السعر منطوق")):
            spoken = num(key)
            if spoken:
                self.items[key + "_spoken"] = Fact(key + "_spoken", label, spoken, spoken,
                                                   numeric=False, confirmed=True,
                                                   source="spoken:" + key)

    # ---------- واجهة ----------
    def has(self, *keys) -> bool:
        return all(k in self.items and self.items[k].available for k in keys)

    def get(self, key, default=""):
        it = self.items.get(key)
        return it.display if it and it.available else default

    def fact(self, key) -> Fact | None:
        return self.items.get(key)

    @property
    def numbers_confirmed(self) -> bool:
        nums = [f for f in self.items.values() if f.numeric and f.available]
        return bool(nums) and all(f.confirmed for f in nums)

    def allowed_numbers(self) -> set:
        """الأرقام المسموح ظهورها في أي نص مولّد (بالصيغتين)."""
        allowed = set()
        for fact in self.items.values():
            if not fact.available:
                continue
            for text in (str(fact.raw), fact.display):
                for n in numbers_in(text):
                    allowed.add(n)
                    allowed.add(n.replace(",", ""))
        return allowed

    def as_dict(self):
        return {
            "source": self.source_path,
            "system": self.system,
            "numbers_confirmed": self.numbers_confirmed,
            "facts": {k: v.as_dict() for k, v in self.items.items()},
            "missing": self.missing,
            "warnings": self.warnings,
        }

    def report_md(self) -> str:
        rows = ["| الحقيقة | القيمة | مؤكد | مصدر |", "|---|---|---|---|"]
        for k, v in self.items.items():
            mark = "✔" if v.confirmed else ("—" if not v.numeric else "✖")
            rows.append(f"| {v.label} (`{k}`) | {v.display or '—'} | {mark} | {v.source or '—'} |")
        warn = "\n".join(f"- {w}" for w in self.warnings) or "- لا يوجد"
        return ("# حقائق المشروع\n\n" + "\n".join(rows) + "\n\n## تحذيرات\n\n" + warn + "\n")
