# -*- coding: utf-8 -*-
"""demo.py — عينة إنتاج كاملة من بيانات تجريبية واضحة (مش بيانات مشروع حقيقي).

البيانات بتتكتب في `out/` (مش متتبَّعة في git) عشان حماية المستودع العام:
ممنوع أي سعر/رقم حقيقي في ملفات المشاريع.
"""
from __future__ import annotations

import json
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PLACEHOLDER_PHOTO = ROOT / "engine" / "assets" / "placeholders" / "photo-placeholder.jpg"
PLACEHOLDER_LOGO = ROOT / "engine" / "assets" / "placeholders" / "logo-placeholder.png"

DEMO_PROJECT = {
    "project": {
        "name": "أوكارديا جاردنز — عينة تجريبية",
        "slug": "demo-okardia",
        "developer": "مطور تجريبي",
        "location": "العبور — موقع تجريبي",
        "type": "compound",
        "tier": "mid",
        "stage": "off-plan",
        "units": "شقق",
        "areas": "120–180 م²",
    },
    "brand": {
        "name": "علامة تجريبية",
        "logo": str(PLACEHOLDER_LOGO.relative_to(ROOT)),
        "colors": {},
        "fonts": {},
    },
    "content": {
        "kicker": "أوكارديا جاردنز — عينة تجريبية",
        "headline_word": "شقتك",
        "headline": "",
        "supporting": "",
        "hero_number": "180",
        "hero_unit": "متر مربع",
        "offer": "مقدم 10%",
        "installment": "قسط 8,000",
        "delivery": "تسليم 2027",
        "price": "2.4 مليون جنيه",
        "cta": "كلمنا واتساب",
        "disclaimer": "تصور فني — بيانات تجريبية",
        "numbering": "arabic_indic",
    },
    "contact": {"whatsapp": "01000000000", "phone": "", "website": ""},
    "audience": {
        "primary": "أسرة بتدور على أول سكن في العبور",
        "stage_of_decision": "consideration",
        "pain": "السعر أعلى من الميزانية",
        "desire": "مساحة أكبر وقسط ثابت",
    },
    "assets": {
        "photo": str(PLACEHOLDER_PHOTO.relative_to(ROOT)),
        "photo_source": "conceptual",
        "photo_credit": "",
        "focus_x": 0.5,
        "focus_y": 0.45,
    },
    "formats": ["9x16", "4x5", "1x1"],
    "provenance": {
        "source": "بيانات تجريبية مولدة للاختبار فقط — مش بيانات مشروع حقيقي",
        "updated": "2026-12-12",
        "numbers_confirmed_by_developer": False,
        "demo_data": True,
        "claims": [],
        "disclosure_required": True,
    },
}


def ensure_placeholders():
    if PLACEHOLDER_PHOTO.exists() and PLACEHOLDER_LOGO.exists():
        return False
    subprocess.run(["python3", str(ROOT / "engine" / "assets" / "placeholders"
                                   / "make_placeholders.py")], cwd=str(ROOT), check=False)
    return True


def write_project(out_dir: Path) -> Path:
    out_dir.mkdir(parents=True, exist_ok=True)
    path = out_dir / "project.json"
    path.write_text(json.dumps(DEMO_PROJECT, ensure_ascii=False, indent=2), encoding="utf-8")
    return path


def run(out_dir="out/demo", formats=("9x16", "4x5", "1x1"), vo=None,
        make_static=True, make_video=True, vo_dir=None, fps=30, do_qc=True) -> dict:
    from . import pipeline
    out = Path(out_dir)
    ensure_placeholders()
    project_path = write_project(out / "data")
    return pipeline.run(project_path, out, formats=formats, vo=vo,
                        make_static=make_static, make_video=make_video, vo_dir=vo_dir,
                        fps=fps, do_qc=do_qc)
