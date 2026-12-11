# -*- coding: utf-8 -*-
"""numbering.py — تنسيق الأرقام بنظام واحد لكل إعلان.

النظامان المعتمدان:
  • arabic_indic: ٠١٢٣٤٥٦٧٨٩ + فاصل آلاف ٬ (U+066C) + فاصل عشري ٫ (U+066B) + نسبة ٪ (U+066A)
  • latin:        0-9 + فاصل آلاف , + فاصل عشري . + نسبة %

القاعدة: الاختيار من `content.numbering` في ملف المشروع، وممنوع خلط النظامين في نفس الإعلان.
"""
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
