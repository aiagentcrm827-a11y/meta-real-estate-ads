# -*- coding: utf-8 -*-
"""layout.py — هندسة كل مقاس: إعادة تركيب مش قص.

كل مقاس له أبعاده ومساحته الآمنة وأحجام خطوطه. مفيش نسبة واحدة تتفرض على الكل.
"""
from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

# أحجام الخطوط من specs المشروع (params/okardia.json + design-template.json)
FORMATS = {
    # المساحات الآمنة هنا للفيديو: أضيق من التصميمات الثابتة (672 سفلي = فراغ ميت
    # في الستوري) وبتسيب مكان لـUI المنصة بس. التصميمات الثابتة ما اتغيرتش.
    "9x16": dict(w=1080, h=1920, label="ريلز/ستوري", aspect="9:16",
                 safe=dict(top=180, bottom=320, side=64),
                 type=dict(kicker=40, heroWord=118, price=176, unit=50, cta=50, phone=74,
                           disc=32, detail=30, small=26)),
    "4x5": dict(w=1080, h=1350, label="فيد", aspect="4:5",
                safe=dict(top=100, bottom=260, side=100),
                type=dict(kicker=36, heroWord=104, price=150, unit=46, cta=46, phone=66,
                          disc=30, detail=30, small=26)),
    "1x1": dict(w=1080, h=1080, label="مربع", aspect="1:1",
                safe=dict(top=100, bottom=210, side=100),
                type=dict(kicker=34, heroWord=96, price=138, unit=42, cta=44, phone=60,
                          disc=28, detail=28, small=24)),
    "16x9": dict(w=1920, h=1080, label="أفقي", aspect="16:9",
                 safe=dict(top=108, bottom=108, side=108),
                 type=dict(kicker=32, heroWord=92, price=120, unit=40, cta=42, phone=58,
                           disc=26, detail=28, small=24)),
}

# أقصى تكبير مسموح لصورة المشروع قبل ما نعتبره تكبير صامت.
# فوق كده التكوين بيتحول لشريط صورة بعرض الكادر بدل قص كامل.
MAX_UPSCALE = 1.6

DEFAULT_PALETTE = {
    "green": "#17352A", "cream": "#F6F1E7", "mid": "#3F6B4E",
    "orange": "#F28C28", "kicker": "#E9E2D3",
}

# الستاتيك بيرسم من قالب التصميم ده (engine/preflight). الفيديو لازم ياخد نفس
# التوكنات منه، وإلا المشروع الواحد بيطلع بلونين علامة.
DESIGN_TEMPLATE = ROOT / "engine" / "templates" / "design-template.json"

# توكنات الفيديو ← مفاتيح القالب
TEMPLATE_MAP = {"green": "base", "cream": "secondary", "orange": "accent",
                "mid": "muted", "kicker": "muted"}

# تركيب بديل لكل مقاس عشان التكوين يتعاد توزيعه (مش قص)
COMP_FOR_FORMAT = {
    # في المقاسات الرأسية الشريط العلوي بيسيب 73% من الكادر للصورة والنص محشور
    # فوق. الصورة بتتحول لشريط أفقي والنص بياخد بلوك واسع تحته — نفس منطق
    # الستاتيك (صورة فوق، بانل نص تحت).
    "9x16": {"band-up": "photo-band"},
    "4x5": {"band-up": "photo-band"},
    "16x9": {"band-up": "side-block", "hero-card": "side-block", "inset-frame": "side-block"},
    "1x1": {"band-up": "photo-band", "hero-card": "hero-card", "side-block": "side-block"},
}


def format_spec(fmt_id: str) -> dict:
    if fmt_id not in FORMATS:
        raise SystemExit(f"مقاس غير معروف: {fmt_id} — المسموح: {', '.join(FORMATS)}")
    return dict(FORMATS[fmt_id], id=fmt_id)


def template_colors() -> dict:
    try:
        return dict(json.loads(DESIGN_TEMPLATE.read_text(encoding="utf-8"))["colors"])
    except Exception:  # noqa: BLE001
        return {}


def palette(project: dict) -> dict:
    """توكنات لون المشروع: إعداد المشروع أولًا، وبعده نفس قالب الستاتيك.

    الترتيب ده هو اللي بيمنع إن الفيديو والستاتيك يطلعوا بلونين علامة مختلفين.
    """
    colors = ((project.get("brand") or {}).get("colors") or {})
    tpl = template_colors()
    pal = dict(DEFAULT_PALETTE)
    for token, key in TEMPLATE_MAP.items():
        if colors.get(token):
            pal[token] = colors[token]
        elif tpl.get(key):
            pal[token] = tpl[key]
    return pal


def font_file(project: dict) -> str:
    """اسم ملف الخط المختار من مكتبة الخطوط. الافتراضي Cairo-VF (نفس الموجود)."""
    from . import typography as TY
    wanted = ((project.get("brand") or {}).get("fonts") or {}).get("display")
    if not wanted:
        return "Cairo-VF.ttf"
    face = TY.resolve(wanted)
    TY.verify(face)
    try:
        return str(face.file.relative_to(ROOT / "engine" / "assets" / "fonts"))
    except ValueError:
        return str(face.file)


def format_params(project: dict, facts, fmt_id: str, shots: dict, photo_dir: Path,
                  fonts_dir: Path = ROOT / "engine" / "assets" / "fonts") -> dict:
    """يبني الـparams اللي محرك stills بيفهمه، لمقاس واحد."""
    spec = format_spec(fmt_id)
    brand = project.get("brand") or {}
    cta = project.get("content") or {}
    contact = project.get("contact") or {}
    disclaimer = cta.get("disclaimer") or ("تصور فني" if facts.get("photo_source") in
                                          ("rendering", "conceptual", "ai") else "")
    phone = facts.get("whatsapp_display")
    p = {
        "name": str((project.get("project") or {}).get("slug") or "project"),
        "font": {"family": "Cairo", "file": font_file(project)},
        "type": dict(spec["type"]),
        "palette": palette(project),
        "safe": dict(spec["safe"]),
        "brand": {"name": facts.get("brand_name") or facts.get("project_name"),
                  "place": facts.get("location"), "disclaimer": disclaimer,
                  # إعداد خطوط المشروع (display/body/numbers + أوزان) لازم يوصل
                  # لمحرك التايبوغرافي، وإلا الخط المختار ما بيتطبقش على الرسم.
                  "fonts": dict(brand.get("fonts") or {})},
        "cta": {"label": facts.get("cta_label") or "كلمنا واتساب", "phone": phone,
                "sub": "واتساب"},
        "shots": shots,
        "scenes": [],
        "content": {},
        "_fonts_dir": str(fonts_dir),
        "_photo_dir": str(photo_dir),
        "_scale": min(spec["w"], spec["h"]) / 1080.0,
        "_safe": dict(spec["safe"]),
        "_type": dict(spec["type"]),
        "_format": spec,
        "_phone_operational": contact.get("whatsapp"),
    }
    return p


def comp_for(fmt_id: str, comp: str) -> str:
    return COMP_FOR_FORMAT.get(fmt_id, {}).get(comp, comp)
