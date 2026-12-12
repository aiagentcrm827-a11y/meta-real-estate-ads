# -*- coding: utf-8 -*-
"""assets.py — تجهيز الأصول البصرية وتصنيفها (حقيقي / توضيحي / مولّد).

قاعدة: صور المشروع الحقيقية ما تتستبدلش بصور مولدة توحي إنها واقعية. أي أصل
مش حقيقي بيتسجل بندlabel واضح + إفصاح إلزامي على التصميم.
"""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
FONTS = ROOT / "engine" / "assets" / "fonts"
PLACEHOLDERS = ROOT / "engine" / "assets" / "placeholders"

REAL_SOURCES = ("real_photography",)
FAKE_SOURCES = ("rendering", "conceptual", "ai")


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


class Assets:
    def __init__(self):
        self.items = []
        self.warnings = []

    def add(self, role, path, kind, label, exists=True):
        entry = {
            "role": role, "path": str(path), "kind": kind, "label": label,
            "exists": bool(exists) and Path(path).exists(),
            "sha256": sha256(Path(path)) if Path(path).exists() else None,
        }
        self.items.append(entry)
        if not entry["exists"]:
            self.warnings.append(f"أصل مفقود: {role} → {path}")
        return entry

    @property
    def needs_disclaimer(self) -> bool:
        return any(i["kind"] != "real" for i in self.items if i["role"].startswith("photo"))

    @property
    def photo_kind(self) -> str:
        it = self.by_role("photo")
        return it["kind"] if it else "missing"

    def by_role(self, role):
        for i in self.items:
            if i["role"] == role:
                return i
        return None

    def as_dict(self):
        return {"items": self.items, "needs_disclaimer": self.needs_disclaimer,
                "warnings": self.warnings}


def resolve(project: dict, base: Path = ROOT) -> Assets:
    a = Assets()
    assets = project.get("assets") or {}
    src_kind = str(assets.get("photo_source") or "").strip()
    photo = assets.get("photo")
    if not photo:
        photo = str(PLACEHOLDERS / "photo-placeholder.jpg")
        src_kind = "conceptual"
        a.warnings.append("المشروع مفيهوش صورة — استخدمنا الصورة التوضيحية")
    photo_path = Path(photo)
    if not photo_path.is_absolute():
        photo_path = base / photo_path
    if not photo_path.exists() and "placeholder" in str(photo_path):
        a.warnings.append(
            "الصورة التوضيحية مش مولّدة — شغّل: python3 engine/assets/placeholders/make_placeholders.py")
    if src_kind in REAL_SOURCES:
        kind, label = "real", "صورة المشروع الحقيقية"
    elif src_kind in ("rendering", "conceptual", "ai"):
        kind, label = "render", "تصور للمشروع (مش صورة فوتوغرافية)"
    else:
        kind, label = "placeholder", "صورة توضيحية مش حقيقية"
    a.add("photo", photo_path, kind, label)

    # معرض اختياري: أي صور إضافية في مجلد المشروع
    gallery = []
    gdir = photo_path.parent / "gallery"
    if gdir.is_dir():
        for f in sorted(gdir.glob("*")):
            if f.suffix.lower() in (".jpg", ".jpeg", ".png", ".webp"):
                gallery.append(f)
    for i, f in enumerate(gallery[:3]):
        a.add(f"photo_extra_{i}", f, "real", "صورة من معرض المشروع")

    logo = (project.get("brand") or {}).get("logo")
    logo_path = Path(logo) if logo else PLACEHOLDERS / "logo-placeholder.png"
    if not logo_path.is_absolute():
        logo_path = base / logo_path
    a.add("logo", logo_path, "placeholder" if "placeholder" in str(logo_path) else "real",
          "لوجو توضيحي" if "placeholder" in str(logo_path) else "لوجو المشروع")

    font_file = (project.get("brand") or {}).get("fonts", {}).get("display") or "Cairo-VF.ttf"
    a.add("font", FONTS / font_file, "font", "خط العرض")
    if not (FONTS / font_file).exists():
        a.warnings.append("الخط مش موجود — شغّل: bash engine/assets/fonts/fetch_fonts.sh")
    return a


def shots_map(project: dict, base: Path = ROOT) -> dict:
    """نقاط تركيز مختلفة على نفس الصورة = لقطات مختلفة من غير اختراع أصول."""
    assets = project.get("assets") or {}
    photo = assets.get("photo") or str(PLACEHOLDERS / "photo-placeholder.jpg")
    p = Path(photo)
    if not p.is_absolute():
        p = base / p
    fx, fy = float(assets.get("focus_x") or 0.5), float(assets.get("focus_y") or 0.5)
    return {
        "hero": {"src": p.name, "focal": [fx, fy], "fit": "cover"},
        "facade": {"src": p.name, "focal": [min(0.95, fx + 0.12), max(0.05, fy - 0.12)], "fit": "cover"},
        "garden": {"src": p.name, "focal": [max(0.05, fx - 0.15), min(0.95, fy + 0.15)], "fit": "cover"},
        "block": {"src": None, "focal": [0.5, 0.5], "fit": "cover"},
    }, p.parent
