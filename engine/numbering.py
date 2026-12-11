# -*- coding: utf-8 -*-
"""numbering.py — تنسيق الأرقام بنظام واحد لكل إعلان.

النظامان المعتمدان:
  • arabic_indic: ٠١٢٣٤٥٦٧٨٩ + فاصل آلاف ٬ (U+066C) + فاصل عشري ٫ (U+066B) + نسبة ٪ (U+066A)
  • latin:        0-9 + فاصل آلاف , + فاصل عشري . + نسبة %

القاعدة: الاختيار من `content.numbering` في ملف المشروع، وممنوع خلط النظامين في نفس الإعلان.
"""
import re
from decimal import Decimal, ROUND_HALF_UP

SYSTEMS = ("arabic_indic", "latin")
_DIGITS = str.maketrans("0123456789", "٠١٢٣٤٥٦٧٨٩")
_THOUSANDS = {"arabic_indic": "\u066c", "latin": ","}
_DECIMAL = {"arabic_indic": "\u066b", "latin": "."}
_PERCENT = {"arabic_indic": "\u066a", "latin": "%"}


def _check(system):
    if system not in SYSTEMS:
        raise ValueError(f"نظام أرقام غير معروف: {system!r} — المسموح: {', '.join(SYSTEMS)}")


def format_number(value, system="arabic_indic", decimals=None, grouping=True):
    """يحوّل رقماً إلى نص بالنظام المطلوب. الأرقام فقط؛ أي نص غير رقمي = TypeError."""
    _check(system)
    if isinstance(value, bool) or not isinstance(value, (int, float, Decimal)):
        raise TypeError("format_number بتاخد رقم بس (int/float/Decimal)")
    d = Decimal(str(value))
    if decimals is not None:
        d = d.quantize(Decimal(1).scaleb(-decimals), rounding=ROUND_HALF_UP)
    negative = d < 0
    d = abs(d)
    text = f"{d:,f}" if grouping else f"{d:f}"
    if "." in text:
        whole, frac = text.split(".", 1)
        text = whole + _DECIMAL[system] + frac
    text = text.replace(",", _THOUSANDS[system])
    if system == "arabic_indic":
        text = text.translate(_DIGITS)
    return ("-" if negative else "") + text


def format_percent(value, system="arabic_indic", decimals=None):
    return format_number(value, system, decimals) + _PERCENT[system]


def format_measure(value, unit, system="arabic_indic", decimals=None):
    """رقم + وحدة ملزوقين. المساحة: format_measure(141, "م²") → ١٤١ م²"""
    return f"{format_number(value, system, decimals)} {unit}"


def format_currency(value, currency, system="arabic_indic", decimals=None):
    return f"{format_number(value, system, decimals)} {currency}"


def detect_systems(text):
    """يرجّع الأنظمة الظاهرة في النص (على مستوى المحارف الرقمية)."""
    found = set()
    for ch in text:
        if "\u0660" <= ch <= "\u0669":
            found.add("arabic_indic")
        elif "0" <= ch <= "9":
            found.add("latin")
    return found


def assert_single_system(texts, system):
    """يفشل لو أي نص بيترسم فيه أرقام من نظام تاني. `texts` = كل النصوص اللي هتُرسم."""
    if isinstance(texts, str):
        texts = [texts]
    bad = []
    for t in texts:
        others = detect_systems(t) - {system}
        if others:
            bad.append((t, sorted(others)))
    if bad:
        raise ValueError(f"خلط أنظمة أرقام: {bad[:3]} (المطلوب {system})")
    return True


# --------------------------------------------------------------------- نصوص (مش أرقام)
_AR2LATIN = str.maketrans("\u0660\u0661\u0662\u0663\u0664\u0665\u0666\u0667\u0668\u0669",
                          "0123456789")
_NUM_RUN = re.compile(
    r"[0-9\u0660-\u0669]+(?:[.,\u066b\u066c][0-9\u0660-\u0669]+)*"
    r"(?:[ \u00a0]?[%\u066a])?")
_ANGLE = re.compile(r"<[^>]*>")


def format_text_numbers(text, system="arabic_indic"):
    """يحوّل أي رقم جوّه نص للنظام المختار، ويسيب باقي النص زي ما هو.

    ده المسار الحقيقي: كل قيم المشروع نصوص (\'2.4 مليون جنيه\'، \'قسط 8,000\'، \'150\').
    الـplaceholders بين أقواس <> ما بتتلمسش، واللاتيني لما النظام latin بيرجع زي ما هو بالحرف.
    """
    _check(system)
    if not isinstance(text, str) or not text:
        return text
    guards = []

    def _stash(m):
        guards.append(m.group(0))
        return chr(0xE000 + len(guards) - 1)

    protected = _ANGLE.sub(_stash, text)

    def _conv(m):
        raw = m.group(0)
        # النسبة تتحوّل بس لما تكون مربوطة برقم، مش أي علامة % في الكلام
        pct = ""
        if raw and raw[-1] in ("%", "\u066a"):
            pct = raw[-1]
            raw = raw[:-1]
        tok = raw.translate(_AR2LATIN).replace("\u066c", ",").replace("\u066b", ".")
        if system == "latin":
            return tok + ("%" if pct else "")
        out = []
        for ch in tok:
            if "0" <= ch <= "9":
                out.append(chr(0x0660 + int(ch)))
            elif ch == ",":
                out.append("\u066c")
            elif ch == ".":
                out.append("\u066b")
            else:
                out.append(ch)
        return "".join(out) + ("\u066a" if pct else "")

    protected = _NUM_RUN.sub(_conv, protected)
    for i, g in enumerate(guards):
        protected = protected.replace(chr(0xE000 + i), g)
    return protected
