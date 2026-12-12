# -*- coding: utf-8 -*-
"""typography.py — محرك التايبوغرافي العربي.

بيقرأ مكتبة الخطوط من `engine/assets/fonts/display/fonts.json` (الـregistry اللي
بيوصف كل خط: العائلة، الرخصة، المصدر، الهاش) وبيتحقق من:

  • إن الملف موجود وهاشه مطابق للـregistry (مفيش خط بننسخة تانية).
  • تغطية المحارف: حروف عربية بأشكالها، تشكيل، أرقام عربية-هندية ولاتينية،
    رموز (٪ ٬ ٫ ² % ج.م)، ووحدة المتر المربع.
  • الوصل: الكلمة المتصلة أضيق من مجموع حروفها منفصلة (يعني raqm وصّل فعلًا).
  • سلامة الاتجاه المختلط (عربي + لاتيني في نفس السطر).
  • مفيش fallback صامت: أي محرف ناقص بيترفع كخطأ، مش بيتحل بخط تاني.

مبدأ التصميم: المكتبة بتتضاف كمتاح، والافتراضي بيفضل Cairo-VF — فمخرجات
القوالب الحالية ما بتتغيرش ولا بايت.
"""
from __future__ import annotations

import hashlib
import json
import sys
from dataclasses import dataclass, field
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
FONTS_DIR = ROOT / "engine" / "assets" / "fonts"
DISPLAY_DIR = FONTS_DIR / "display"
REGISTRY = DISPLAY_DIR / "fonts.json"
BUILTIN = "Cairo-VF.ttf"

# محارف الاختبار لكل فئة
CORPUS = {
    "letters": "ابتثجحخدذرزسشصضطظعغفقكلمنهوي",
    "hamza": "ءأإآؤئىة",
    "tashkeel": "\u064e\u064f\u0650\u0652\u0651\u064b\u064c\u064d",
    "arabic_digits": "٠١٢٣٤٥٦٧٨٩",
    "arabic_separators": "\u066c\u066b\u066a",
    "latin_digits": "0123456789",
    "symbols": "²%+·-()«»/",
    "units": "م² ج.م",
}
NOTDEF_PROBE = "\ue000"  # منطقة خاصة — مفيش خط بيغطيها، فبترسم .notdef


class FontError(RuntimeError):
    pass


@dataclass
class Face:
    family: str
    file: Path
    licence: str = ""
    source: str = ""
    sha256: str = ""
    weights: dict = field(default_factory=dict)
    builtin: bool = False

    @property
    def exists(self) -> bool:
        return self.file.exists()

    def as_dict(self):
        return {"family": self.family, "file": str(self.file), "licence": self.licence,
                "source": self.source, "sha256": self.sha256, "builtin": self.builtin,
                "exists": self.exists}


def _norm(items):
    """يقبل registry بأشكال مختلفة (list أو dict فيه faces/fonts/families)."""
    if isinstance(items, dict):
        for key in ("faces", "fonts", "families", "library"):
            if key in items and isinstance(items[key], (list, dict)):
                return _norm(items[key])
        out = []
        for name, val in items.items():
            if isinstance(val, dict):
                item = dict(val)
                item.setdefault("family", name)
                out.append(item)
        return out
    return [i for i in items if isinstance(i, dict)]


def load_registry(path: Path | None = None) -> list:
    p = Path(path) if path else REGISTRY
    if not p.exists():
        return []
    try:
        data = json.loads(p.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        raise FontError(f"registry الخطوط مش JSON صالح: {p} — {exc}") from exc
    return _norm(data)


def faces(path: Path | None = None) -> list:
    out = [Face(family="Cairo", file=FONTS_DIR / BUILTIN, licence="OFL 1.1",
                source="https://fonts.google.com/specimen/Cairo", builtin=True)]
    base_dir = Path(path).parent if path else DISPLAY_DIR
    for item in load_registry(path):
        fam = item.get("family") or item.get("name") or ""
        fname = item.get("file") or item.get("filename") or item.get("path") or ""
        if not fam or not fname:
            continue
        fpath = Path(fname)
        if not fpath.is_absolute():
            fpath = base_dir / fpath
        out.append(Face(family=fam, file=fpath,
                        licence=item.get("licence") or item.get("license") or "",
                        source=item.get("source_url") or item.get("source") or "",
                        sha256=item.get("sha256") or "",
                        weights=item.get("weights") or {}))
    return out


def resolve(family: str, registry: Path | None = None) -> Face:
    """بيرجّع الخط بالاسم، وبيفشل بصوت عالي لو مش موجود — مفيش بديل صامت."""
    for face in faces(registry):
        if face.family.strip().lower() == str(family).strip().lower():
            return face
    known = ", ".join(f.family for f in faces(registry))
    raise FontError(f"خط غير موجود في المكتبة: {family!r}. المتاح: {known}")


def verify(face: Face) -> None:
    if not face.exists:
        raise FontError(f"ملف الخط مش موجود: {face.file} — شغّل: bash engine/assets/fonts/fetch_fonts.sh")
    if face.sha256:
        digest = hashlib.sha256(face.file.read_bytes()).hexdigest()
        if digest != face.sha256:
            raise FontError(f"هاش الخط مش مطابق للـregistry: {face.family} "
                            f"({digest[:12]} ≠ {face.sha256[:12]})")


def _font(face: Face, size: int = 64, weight: int | None = None):
    from PIL import ImageFont
    f = ImageFont.truetype(str(face.file), size)
    if weight is not None:
        try:
            f.set_variation_by_axes([weight])
        except Exception:  # noqa: BLE001 — خط ثابت الوزن
            pass
    return f


def glyph_present(font, ch: str) -> bool:
    """محرف موجود فعلًا؟ بنقارن مسحه بمسح محرف مستحيل وجوده (.notdef)."""
    try:
        mask = font.getmask(ch)
    except Exception:  # noqa: BLE001
        return False
    notdef = font.getmask(NOTDEF_PROBE)
    if bytes(mask) == bytes(notdef) and mask.size == notdef.size:
        return False
    return mask.size[0] > 0 and mask.size[1] > 0


def coverage(face: Face, weight: int | None = None) -> dict:
    """تغطية كل فئة محارف. بيرجّع {category: {total, missing:[...]}}."""
    verify(face)
    font = _font(face, 64, weight)
    out = {}
    for cat, chars in CORPUS.items():
        chars = [c for c in chars if c.strip()]
        missing = [c for c in chars if not glyph_present(font, c)]
        out[cat] = {"total": len(chars), "missing": missing}
    return out


def joining(face: Face) -> dict:
    """هل الخط بيوصل الحروف فعلًا؟ الكلمة المتصلة لازم تبقى أضيق من مجموع منفصلاتها."""
    font = _font(face, 64)
    word = "بيت"
    shaped = font.getlength(word, direction="rtl", language="ar")
    isolated = sum(font.getlength(c, direction="rtl", language="ar") for c in word)
    return {"word": word, "shaped": round(shaped, 2), "isolated_sum": round(isolated, 2),
            "joined": shaped < isolated * 0.92}


def mixed_direction(face: Face) -> dict:
    """سطر عربي فيه لاتيني: لازم الطول الكلي يساوي مجموع المقاطع (مفيش فقد/تكرار)."""
    font = _font(face, 64)
    ar, lat = "شقة في", "Okardia"
    full = font.getlength(f"{ar} {lat}", direction="rtl", language="ar")
    parts = (font.getlength(ar, direction="rtl", language="ar")
             + font.getlength(" ", direction="rtl", language="ar")
             + font.getlength(lat, direction="ltr"))
    delta = abs(full - parts)
    return {"measured": round(full, 2), "expected": round(parts, 2),
            "delta": round(delta, 2), "ok": delta <= max(2.0, parts * 0.02)}


def weights_report(face: Face, axes=(400, 700, 900)) -> dict:
    out = {}
    for w in axes:
        f = _font(face, 64, w)
        out[str(w)] = round(f.getlength("شقة", direction="rtl", language="ar"), 2)
    return out


def audit(family: str | None = None, registry: Path | None = None) -> dict:
    """تقرير كامل لمكتبة الخطوط: موجود؟ متطابق؟ بيغطي؟ بيوصل؟"""
    report = {"registry": str(REGISTRY), "registry_present": REGISTRY.exists(),
              "faces": [], "problems": []}
    for face in faces(registry):
        if family and face.family.lower() != family.lower():
            continue
        entry = face.as_dict()
        try:
            verify(face)
        except FontError as exc:
            entry["error"] = str(exc)
            report["problems"].append(f"{face.family}: {exc}")
            report["faces"].append(entry)
            continue
        cov = coverage(face)
        join = joining(face)
        mixed = mixed_direction(face)
        missing = {k: v["missing"] for k, v in cov.items() if v["missing"]}
        entry.update({"coverage": cov, "missing": missing, "joining": join,
                      "mixed": mixed, "weights": weights_report(face)})
        if missing:
            report["problems"].append(f"{face.family}: محارف ناقصة {missing}")
        if not join["joined"]:
            report["problems"].append(f"{face.family}: الحروف مش متوصلة")
        if not mixed["ok"]:
            report["problems"].append(f"{face.family}: اتجاه مختلط غير سليم")
        report["faces"].append(entry)
    return report


def main(argv=None):
    import argparse
    ap = argparse.ArgumentParser(description="تدقيق مكتبة الخطوط العربية")
    ap.add_argument("--family", default=None)
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args(argv)
    rep = audit(a.family)
    if a.json:
        print(json.dumps(rep, ensure_ascii=False, indent=2))
    else:
        print(f"registry: {rep['registry']} ({'موجود' if rep['registry_present'] else 'مش موجود'})")
        for f in rep["faces"]:
            state = "OK" if not f.get("missing") and not f.get("error") else "مشكلة"
            print(f"- {f['family']}: {state} · {f.get('licence') or '—'}")
        print(f"مشاكل: {len(rep['problems'])}")
        for p in rep["problems"]:
            print("  ✖", p)
    return 1 if rep["problems"] else 0


if __name__ == "__main__":
    sys.exit(main())
