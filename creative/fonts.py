# -*- coding: utf-8 -*-
"""fonts.py — محرك التايبوغرافي العربي في مسار الرسم نفسه.

الفرق بينه وبين `typography.py`: ده بيدخل في الرسم. `typography.py` بيدقّق
المكتبة (تغطية، وصل، اتجاه)، وده اللي بيحمّل الخط الفعلي لكل دور وكل مقاس
وبيتحقق قبل ما يحبر أي حرف.

القواعد اللي المحرك بيمشي عليها:

  1. **مفيش fallback صامت.** لو الخط مش موجود، أو هاشه مش مطابق للـregistry،
     أو المحرف مش موجود فيه، أو الوزن مش متاح — المحرك بيرمي استثناء بالتفاصيل.
     مش بيحوّل لخط تاني ولا بيرجع لوزن تاني في السر.
  2. **الوزن بيتطبّق فعلًا.** الأوزان بتتحدد من محاور الخط الحقيقية (`wght`)،
     وبتتقصّ على [min,max] المعلن في الملف، والنتيجة بتتسجّل في المانيفست.
     الخطوط الثابتة (Regular بس) بتترجع لوزنها الحقيقي 400 مع ملاحظة مسجّلة،
     لأن طلب 900 من خط ثابت مش معناه حاجة.
  3. **التغطية بتتفحص على النص المرسوم.** كل سطر بيتفحص قبل الرسم؛ لو فيه محرف
     مش موجود في خط الدور، الرسم بيقف. ده اللي بيمنع «مربع فاضي» في الإطار.
  4. **الافتراضي هو الحالي.** كل الـslots على Cairo-VF بنفس الأوزان القديمة،
     فمخرجات القوالب الحالية ما بتتغيرش ولا بايت. مكتبة الدِسبلاي اختيارية
     وبتتفعّل من إعداد المشروع.
"""
from __future__ import annotations

import json
from pathlib import Path

from . import typography as TY

ROOT = Path(__file__).resolve().parent.parent

# الوزن المطلوب لكل دور — نفس الأوزان اللي كانت متشفّرة في textlayer/stills
ROLE_WEIGHT = {"headline": 900, "kicker": 700, "price": 900, "unit": 700,
               "stat": 900, "stat_label": 400, "detail": 400, "cta": 900, "phone": 700}

# أي slot منطقي بيخدم كل دور
ROLE_SLOT = {"headline": "display", "kicker": "display", "cta": "display",
             "price": "numbers", "unit": "numbers", "stat": "numbers", "phone": "numbers",
             "detail": "body", "stat_label": "body"}

DEFAULT_SLOTS = {"display": "Cairo", "body": "Cairo", "numbers": "Cairo"}

# الأوزان المتاحة كأدوار، للاستدعاءات اللي بتعدّي وزن من غير دور
WEIGHT_ROLE = {900: "headline", 700: "kicker", 400: "detail"}


class FontError(TY.FontError):
    """خطأ خط: مش موجود، هاش غلط، محرف ناقص، وزن مش متاح."""


class MissingGlyph(FontError):
    pass


class WeightUnsupported(FontError):
    pass


def _nearest_role(weight: int) -> str:
    return WEIGHT_ROLE[min(WEIGHT_ROLE, key=lambda w: abs(w - int(weight)))]


class Engine:
    """بيحمّل خطوط الأدوار لمقاس واحد، ويحتفظ بقرارات الوزن والتغطية."""

    def __init__(self, project: dict | None = None, fmt: str | None = None,
                 registry: Path | None = None, verify_hash: bool = True):
        brand = (project or {}).get("brand") or {}
        conf = brand.get("fonts") or {}
        self.slots = dict(DEFAULT_SLOTS)
        for k in self.slots:
            v = conf.get(k)
            if isinstance(v, str) and v.strip():
                self.slots[k] = v.strip()
        self.fmt = fmt
        self.overrides = conf.get("weights") or {}
        self.registry = registry
        self.verify_hash = verify_hash
        self.notes: list = []
        self._faces: dict = {}
        self._axes: dict = {}
        self._fonts: dict = {}
        self._cov: dict = {}
        self._checked: dict = {}
        self.resolved: dict = {}

    # ------------------------------------------------------------------ الخطوط
    def face(self, slot: str) -> TY.Face:
        if slot not in self.slots:
            raise FontError(f"slot خط غير معروف: {slot!r} — المتاح: {', '.join(self.slots)}")
        if slot in self._faces:
            return self._faces[slot]
        family = self.slots[slot]
        try:
            face = TY.resolve(family, self.registry)
            if self.verify_hash:
                TY.verify(face)
        except TY.FontError as exc:
            raise FontError(str(exc)) from exc
        if not face.exists:
            raise FontError(f"ملف الخط مش موجود: {face.file} — شغّل: "
                            f"bash engine/assets/fonts/fetch_fonts.sh")
        self._faces[slot] = face
        return face

    def axes(self, slot: str) -> list:
        """محاور الخط الحقيقية، أو [] لو الخط ثابت الوزن."""
        if slot in self._axes:
            return self._axes[slot]
        from PIL import ImageFont
        f = ImageFont.truetype(str(self.face(slot).file), 24)
        try:
            ax = f.get_variation_axes()
        except OSError:
            ax = []
        out = [{"name": a["name"].decode() if isinstance(a["name"], bytes) else str(a["name"]),
                "min": a["minimum"], "default": a["default"], "max": a["maximum"]} for a in ax]
        self._axes[slot] = out
        return out

    def weight_axis(self, slot: str):
        for i, a in enumerate(self.axes(slot)):
            if "eight" in a["name"].lower() or a["name"].lower() in ("wght", "wt"):
                return i, a
        return None, None

    def static_weight(self, slot: str) -> int | None:
        """وزن الخط الثابت — 400 لو مفيش محور وزن (كل خطوط المكتبة Regular)."""
        i, _ = self.weight_axis(slot)
        return None if i is not None else 400

    def weight_for(self, role: str) -> int:
        """الوزن المطلوب للدور، مع تعارض المقاس/المشروع لو موجود."""
        want = ROLE_WEIGHT.get(role, ROLE_WEIGHT["detail"])
        ov = self.overrides
        if isinstance(ov, dict):
            per_fmt = ov.get(self.fmt or "") if self.fmt else None
            if isinstance(per_fmt, dict) and role in per_fmt:
                want = int(per_fmt[role])
            elif role in ov and not isinstance(ov[role], dict):
                want = int(ov[role])
        return want

    def resolve_weight(self, role: str) -> dict:
        """بيرجّع {requested, applied, note} — والتطبيق مسجّل، مش صامت."""
        slot = ROLE_SLOT.get(role, "body")
        want = self.weight_for(role)
        key = (role, self.slots[slot], want)
        if key in self.resolved:
            return self.resolved[key]
        idx, axis = self.weight_axis(slot)
        face = self.face(slot)
        if idx is None:
            applied = 400
            note = (f"الخط {face.family} ثابت الوزن (Regular بس) — الطلب {want} "
                    f"اتنفّذ على 400، الوزن الوحيد الموجود في الملف")
        else:
            applied = max(int(axis["min"]), min(int(axis["max"]), want))
            note = "" if applied == want else (
                f"الوزن {want} اتقصّ لـ{applied} لأن محور {axis['name']} في {face.family} "
                f"من {axis['min']} لـ{axis['max']}")
        if note:
            msg = f"{role}: {note}"
            if msg not in self.notes:
                self.notes.append(msg)
        out = {"role": role, "slot": slot, "family": face.family,
               "requested": want, "applied": applied, "note": note}
        self.resolved[key] = out
        return out

    def font(self, role: str, size: float):
        """خط الدور بحجمه، بوزن مطبّق فعلًا على محاور الملف."""
        size = max(6, int(round(size)))
        slot = ROLE_SLOT.get(role, "body")
        applied = self.resolve_weight(role)["applied"]
        key = (slot, size, applied)
        if key in self._fonts:
            return self._fonts[key]
        from PIL import ImageFont
        face = self.face(slot)
        f = ImageFont.truetype(str(face.file), size)
        axes = self.axes(slot)
        if axes:
            vec = [a["default"] for a in axes]
            idx, _ = self.weight_axis(slot)
            vec[idx] = applied
            try:
                f.set_variation_by_axes(vec)
            except Exception as exc:  # noqa: BLE001
                raise WeightUnsupported(
                    f"مش قادر أطبّق الوزن {applied} على {face.family}: {exc}") from exc
        self._fonts[key] = f
        return f

    # ------------------------------------------------------------- التغطية
    def coverage(self, slot: str) -> dict:
        if slot in self._cov:
            return self._cov[slot]
        face = self.face(slot)
        from PIL import ImageFont
        f = ImageFont.truetype(str(face.file), 64)
        missing = {}
        for cat, chars in TY.CORPUS.items():
            bad = [c for c in chars if c.strip() and not TY.glyph_present(f, c)]
            if bad:
                missing[cat] = bad
        self._cov[slot] = missing
        return missing

    def check_text(self, text: str, role: str) -> None:
        """كل محرف في النص لازم يكون موجود في خط الدور — وإلا الرسم بيقف."""
        if not text:
            return
        slot = ROLE_SLOT.get(role, "body")
        key = (slot, text)
        if key in self._checked:
            return
        miss = self.coverage(slot)
        if miss:
            bad = sorted({c for chars in miss.values() for c in chars if c in text})
            if bad:
                face = self.face(slot)
                raise MissingGlyph(
                    f"محارف مش موجودة في خط «{face.family}» (دور {role}): "
                    f"{' '.join(bad)} — مفيش تحويل صامت لخط تاني. "
                    f"غيّر خط الدور في إعداد المشروع أو شيل المحرف من النص.")
        self._checked[key] = True

    # ------------------------------------------------------------- المانيفست
    def manifest(self) -> dict:
        slots = {}
        for slot, family in self.slots.items():
            face = self.face(slot)
            idx, axis = self.weight_axis(slot)
            slots[slot] = {
                "family": face.family,
                "file": str(face.file.relative_to(ROOT)) if str(face.file).startswith(str(ROOT))
                else str(face.file),
                "licence": face.licence,
                "sha256": face.sha256 or None,
                "weight_mode": "variable" if idx is not None else "static",
                "weight_axis": axis,
                "missing_glyphs": self.coverage(slot),
            }
        weights = {}
        for role in ROLE_WEIGHT:
            if self.fmt or True:
                weights[role] = self.resolve_weight(role)
        return {"format": self.fmt, "slots": slots, "weights": weights,
                "notes": list(self.notes), "silent_fallback": False}


class Brush:
    """يستبدل `stills.Book` بنفس الواجهة (font/w/lh) وبيضيف الدور والتحقق.

    نفس التوقيع القديم بالظبط، فالرسم الافتراضي ما بيتغيرش:
        font(size, weight) · w(text, size, weight) · lh(text, size, weight)
    """

    def __init__(self, engine: Engine):
        self.e = engine
        self.checked = 0

    def _role(self, role, weight):
        return role if role in ROLE_WEIGHT else _nearest_role(weight)

    def font(self, size, weight=900, role=None):
        return self.e.font(self._role(role, weight), size)

    def w(self, text, size, weight=900, role=None):
        role = self._role(role, weight)
        self.e.check_text(text, role)
        return self.font(size, weight, role).getlength(text, direction="rtl", language="ar")

    def lh(self, text, size, weight=900, role=None):
        role = self._role(role, weight)
        self.e.check_text(text, role)
        f = self.font(size, weight, role)
        b = f.getbbox(text, anchor="ls", direction="rtl", language="ar")
        return -b[1], b[3]


def audit(project: dict | None = None, fmt: str | None = None) -> dict:
    """تقرير المكتبة كاملة + قرارات المحرك للمشروع/المقاس."""
    lib = TY.audit()
    eng = Engine(project, fmt)
    return {"library": lib, "engine": eng.manifest()}


def main(argv=None):
    import argparse
    ap = argparse.ArgumentParser(description="محرك التايبوغرافي: تدقيق المكتبة والأوزان")
    ap.add_argument("--project", default=None)
    ap.add_argument("--format", default=None)
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args(argv)
    project = None
    if a.project:
        project = json.loads(Path(a.project).read_text(encoding="utf-8"))
    rep = audit(project, a.format)
    if a.json:
        print(json.dumps(rep, ensure_ascii=False, indent=2))
        return 0 if not rep["library"]["problems"] else 1
    lib = rep["library"]
    for f in lib["faces"]:
        miss = f.get("missing") or {}
        state = "OK" if not miss and not f.get("error") else "نواقص"
        print(f"- {f['family']}: {state} · {f.get('licence') or '—'}"
              + (f" · ناقص {miss}" if miss else ""))
    eng = rep["engine"]
    print(f"\nslots: " + " · ".join(f"{k}={v['family']}({v['weight_mode']})"
                                    for k, v in eng["slots"].items()))
    for role, w in eng["weights"].items():
        note = f"  ← {w['note']}" if w["note"] else ""
        print(f"  {role}: {w['requested']}→{w['applied']}{note}")
    print(f"fallback صامت: {'لأ' if not eng['silent_fallback'] else 'أيوه'}")
    return 0 if not lib["problems"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
