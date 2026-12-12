#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""config.py — تحميل وتركيب بيانات المشروع + الهوية البصرية في قالب واحد للمحرك.

الفصل المعماري:
  • engine/templates/project-template.json = بيانات المشروع (متغيرة لكل مشروع)
  • engine/templates/design-template.json  = الهوية البصرية والقواعد (قابلة للتخصيص)

المحرك (render.py) بياخد قالب واحد مدمج. الملف ده هو اللي بيعمل الدمج، فمفيش
اسم مشروع ولا سعر ولا رقم مكتوب في أي كود.

الاستخدام:
    python3 engine/config.py projects/example/project.json
    python3 engine/config.py projects/example/project.json --json
"""
import argparse
import copy
import json
import re
from pathlib import Path

import numbering

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent

PLACEHOLDER_PREFIXES = ("<", "«")


def is_placeholder(v):
    if not isinstance(v, str):
        return False
    v = v.strip()
    return v.startswith(PLACEHOLDER_PREFIXES) or v.lower() in ("todo", "tbd", "n/a")


def _flatten(d, prefix=""):
    out = {}
    if isinstance(d, dict):
        for k, v in d.items():
            out.update(_flatten(v, f"{prefix}{k}."))
    else:
        out[prefix[:-1]] = d
    return out


def get(d, path, default=None):
    cur = d
    for part in path.split("."):
        if not isinstance(cur, dict) or part not in cur:
            return default
        cur = cur[part]
    return cur


REQUIRED = [
    ("project.name", "اسم المشروع"),
    ("project.developer", "المطور"),
    ("project.location", "الموقع"),
    ("project.type", "نوع المشروع"),
    ("brand.name", "اسم العلامة"),
    ("content.headline_word", "كلمة العنوان الرئيسية"),
    ("content.cta", "نص الدعوة لاتخاذ إجراء"),
    ("contact.whatsapp", "رقم الواتساب"),
    ("assets.photo", "مسار الصورة"),
    ("formats", "المقاسات المطلوبة"),
]

PROJECT_TYPES = ["residential", "compound", "villa", "coastal", "commercial",
                 "administrative", "medical", "mixed", "resale"]
TIERS = ["economy", "mid", "premium", "luxury"]
STAGES = ["off-plan", "ready"]
PHOTO_SOURCES = ["real_photography", "rendering", "conceptual", "ai"]
FORMAT_IDS = ["1x1", "4x5", "9x16", "16x9"]


def load(path):
    p = Path(path)
    if not p.exists():
        raise SystemExit(f"ملف المشروع مش موجود: {p}")
    try:
        return json.loads(p.read_text(encoding="utf-8"))
    except json.JSONDecodeError as e:
        raise SystemExit(f"JSON غير صالح في {p}: السطر {e.lineno} العمود {e.colno} — {e.msg}")


def load_design(path=None):
    p = Path(path) if path else (HERE / "templates" / "design-template.json")
    if not p.exists():
        raise SystemExit(f"ملف الهوية البصرية مش موجود: {p}")
    return json.loads(p.read_text(encoding="utf-8"))


def missing_fields(project):
    miss = []
    for path, label in REQUIRED:
        v = get(project, path)
        if v is None or (isinstance(v, str) and not v.strip()) or (isinstance(v, (list, dict)) and not v):
            miss.append((path, label))
    return miss


def placeholders(project):
    flat = _flatten(project)
    return {k: v for k, v in flat.items() if is_placeholder(v)}


def resolve_assets(project, root=None):
    root = Path(root or ROOT)
    assets = dict(project.get("assets") or {})
    for k, v in list(assets.items()):
        if isinstance(v, str) and v and not Path(v).is_absolute() and ("/" in v or "." in v):
            assets[k] = str(root / v)
    return assets


# حقول تشغيلية: القيمة الأصلية بالحرف، ما بتتحوّلش ولا بتترسم.
#
# قاعدة إلزامية لأي كود جاي:
#   • phone_operational  = المصدر الوحيد لأي رابط أو تكامل (wa.me / tel / API).
#   • phone              = قيمة عرض بس، بتتحوّل مع باقي نصوص الإعلان.
# أي تحويل لأرقام عربية في phone_operational بيكسر الروابط والتكامل،
# وأي استخدام لـ phone في رابط بيكسرها لو الإعلان عربي.
OPERATIONAL_FIELDS = ("phone_operational",)

# الصيغة المقبولة للرقم التشغيلي: + اختيارية ثم 6-15 رقم ASCII فقط.
_OPERATIONAL_PHONE_RE = re.compile(r"^\+?[0-9]{6,15}$")


def check_operational_phone(value):
    """يرفض أي رقم تشغيلي مش ASCII أو مش بالصيغة المقبولة.

    الفاضي مسموح (مشروع لسه مليء الرقم). أي قيمة تانية لازم تكون أرقام ASCII
    بصيغة +/6-15 رقم، عشان أي رابط wa.me أو tel يتبني منها يشتغل.
    """
    if value is None or value == "":
        return ""
    v = str(value)
    if not v.isascii():
        raise ValueError(
            f"الرقم التشغيلي فيه محارف مش ASCII: {v!r} — "
            "لازم أرقام لاتينية عشان الروابط تشتغل")
    if not _OPERATIONAL_PHONE_RE.match(v):
        raise ValueError(
            f"الرقم التشغيلي مش بالصيغة المقبولة: {v!r} — "
            "المسموح: + اختيارية ثم 6 إلى 15 رقم ASCII بدون مسافات أو شرطات")
    return v


# كلمات في الـCTA معناها إن الإعلان بيطلب تواصل — لو مفيش رقم ده خطأ.
CTA_CONTACT_WORDS = ("واتساب", "واتس", "اتصل", "كلمنا", "تواصل", "رقم",
                     "whatsapp", "call", "contact")


def contact_number(project):
    """الرقم التشغيلي الموحّد: whatsapp الأول ثم phone.

    قبل كده كان whatsapp بس اللي بيتقرأ، فمشروع كاتب الرقم في phone كان
    بيطلع بـCTA من غير رقم. الاتنين بقوا نفس المصدر، بنفس الأولوية.
    """
    contact = project.get("contact") or {}
    for key in ("whatsapp", "phone"):
        v = contact.get(key)
        if isinstance(v, str) and v.strip():
            return v.strip()
    return ""


def compose(project, design, root=None):
    """دمج بيانات المشروع + الهوية البصرية في القالب اللي render.py بيفهمه."""
    root = Path(root or ROOT)
    c = project.get("content") or {}
    proj = project.get("project") or {}
    brand = project.get("brand") or {}
    contact = project.get("contact") or {}

    content = {
        "kicker": c.get("kicker") or f"{proj.get('name', '')}، {proj.get('location', '')}".strip("، "),
        "project": proj.get("name", ""),
        "location": proj.get("location", ""),
        "developer": proj.get("developer", ""),
        "headline_word": c.get("headline_word", ""),
        "headline": c.get("headline", ""),
        "supporting": c.get("supporting", ""),
        "hero_number": c.get("hero_number", ""),
        "hero_unit": c.get("hero_unit", ""),
        "offer": c.get("offer", ""),
        "installment": c.get("installment", ""),
        "delivery": c.get("delivery", ""),
        "price": c.get("price", ""),
        "cta": c.get("cta", ""),
        "phone": contact_number(project),
        "brand": brand.get("name", ""),
        "photo_placeholder": c.get("photo_placeholder") or "مكان صورة المشروع",
        "disclaimer": c.get("disclaimer", ""),
    }

    # P0-1: نظام أرقام واحد لكل إعلان، والتحويل بيحصل هنا قبل الرندر
    numbering_system = str(c.get("numbering") or "latin").strip()
    if numbering_system not in numbering.SYSTEMS:
        raise ValueError(
            f"content.numbering غير معروف: {numbering_system!r} — "
            f"المسموح: {', '.join(numbering.SYSTEMS)}")
    _raw_phone = content.get("phone", "")
    content = {k: (numbering.format_text_numbers(v, numbering_system)
                   if isinstance(v, str) and k not in OPERATIONAL_FIELDS else v)
               for k, v in content.items()}
    # نسخة تشغيلية من الرقم بأرقامه الأصلية: للروابط والتكامل، مش للعرض
    content["phone_operational"] = check_operational_phone(_raw_phone)

    # نصوص القوالب الحرفية (text/unit_text) بتترسم برضه، فلازم تتبع نفس النظام
    layout = copy.deepcopy(design.get("layout") or {})
    for _section in ("top", "bottom"):
        for _blk in layout.get(_section) or []:
            for _key in ("text", "unit_text"):
                if isinstance(_blk.get(_key), str):
                    _blk[_key] = numbering.format_text_numbers(_blk[_key], numbering_system)

    # P0-2: اللوجو مكانه brand.logo — قبل كده كان بيتفحص في الفاليديتور
    # وبعدين يضيع قبل الرندر، فالإعلان كان بيطلع من غير علامة.
    # الأولوية دايمًا لـassets.logo الصريح لو المشروع حدده بنفسه.
    assets_out = resolve_assets(project, root)
    if not assets_out.get("logo") and brand.get("logo"):
        logo_path = Path(str(brand.get("logo")))
        if not logo_path.is_absolute():
            logo_path = root / str(brand.get("logo"))
        assets_out["logo"] = str(logo_path)

    wanted = project.get("formats") or list(FORMAT_IDS)
    if wanted and isinstance(wanted[0], dict):
        wanted = [f["id"] for f in wanted]
    formats = [copy.deepcopy(f) for f in (design.get("formats") or []) if f["id"] in wanted]

    return {
        "template": {
            "name": proj.get("slug") or "creative",
            "version": 1,
            "note": "مولّد من config.compose — بيانات المشروع في project.json والهوية في design-template.json",
        },
        "provenance": project.get("provenance") or {},
        "fonts_dir": design.get("fonts_dir", "engine/assets/fonts"),
        "fonts": copy.deepcopy(brand.get("fonts") or design.get("fonts") or {}),
        "colors": copy.deepcopy(brand.get("colors") or design.get("colors") or {}),
        "rules": copy.deepcopy(design.get("rules") or {}),
        "assets": {**assets_out,
                   "focus_x": (project.get("assets") or {}).get("focus_x", 0.5),
                   "focus_y": (project.get("assets") or {}).get("focus_y", 0.5),
                   "logo_width": (project.get("assets") or {}).get("logo_width", 0.16)},
        "formats": formats,
        "content": content,
        "numbering": numbering_system,
        "layout": layout,
    }


def main():
    ap = argparse.ArgumentParser(description="تحميل وفحص ملف مشروع وطباعة القالب المدمج")
    ap.add_argument("project")
    ap.add_argument("--design", default=None)
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--out", default=None, help="اكتب القالب المدمج في مسار")
    a = ap.parse_args()

    project = load(a.project)
    design = load_design(a.design)
    tpl = compose(project, design)
    miss = missing_fields(project)
    ph = placeholders(project)

    if a.out:
        Path(a.out).write_text(json.dumps(tpl, ensure_ascii=False, indent=2), encoding="utf-8")
        print(f"✔ {a.out}")
        return

    if a.json:
        print(json.dumps({"template": tpl, "missing": [m[0] for m in miss],
                          "placeholders": sorted(ph)}, ensure_ascii=False, indent=2))
        return

    print(f"المشروع: {get(project, 'project.name')} · {get(project, 'project.location')}")
    print(f"المقاسات: {', '.join(f['id'] for f in tpl['formats'])}")
    print(f"الحقول الناقصة: {len(miss)}" + ("" if not miss else " → " + "، ".join(m[0] for m in miss)))
    print(f"قيم Placeholder: {len(ph)}" + ("" if not ph else " → " + "، ".join(sorted(ph)[:8])))
    print(f"أرقام مؤكدة من المطور: {get(project, 'provenance.numbers_confirmed_by_developer', False)}")


if __name__ == "__main__":
    main()
