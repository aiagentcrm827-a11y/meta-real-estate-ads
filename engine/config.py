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
from pathlib import Path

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
        "phone": contact.get("whatsapp", ""),
        "brand": brand.get("name", ""),
        "photo_placeholder": c.get("photo_placeholder") or "مكان صورة المشروع",
        "disclaimer": c.get("disclaimer", ""),
    }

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
        "assets": {**resolve_assets(project, root),
                   "focus_x": (project.get("assets") or {}).get("focus_x", 0.5),
                   "focus_y": (project.get("assets") or {}).get("focus_y", 0.5),
                   "logo_width": (project.get("assets") or {}).get("logo_width", 0.16)},
        "formats": formats,
        "content": content,
        "layout": copy.deepcopy(design.get("layout") or {}),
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
