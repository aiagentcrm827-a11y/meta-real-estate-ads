#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""validator.py — فحص آلي لبيانات المشروع والقالب قبل أي إنتاج.

القاعدة الحرجة (brain/compliance-rules.md):
  numbers_confirmed_by_developer = false  →  ممنوع إخراج كريتيف إنتاجي فيه أرقام.
  مسموح Preview فقط، وعليه علامة واضحة إنه غير معتمد.

كل فحص بيرجّع: pass / warn / fail / skip + تفصيل + إزاي اتفحص.
الخروج بكود 1 لو فيه أي fail.

الاستخدام:
    python3 engine/validator.py projects/example/project.json
    python3 engine/validator.py projects/example/project.json --json
"""
import argparse
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import config  # noqa: E402

HEX = "0123456789abcdefABCDEF"


def _is_hex(v):
    if not isinstance(v, str) or not v.startswith("#"):
        return False
    body = v[1:]
    return len(body) in (3, 6) and all(c in HEX for c in body)


def _lum(h):
    h = h.lstrip("#")
    if len(h) == 3:
        h = "".join(c * 2 for c in h)
    def ch(c):
        c = c / 255
        return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4
    r, g, b = (int(h[i:i + 2], 16) for i in (0, 2, 4))
    return 0.2126 * ch(r) + 0.7152 * ch(g) + 0.0722 * ch(b)


def contrast(a, b):
    la, lb = _lum(a), _lum(b)
    hi, lo = max(la, lb), min(la, lb)
    return round((hi + 0.05) / (lo + 0.05), 2)


class Report:
    def __init__(self):
        self.checks = []

    def add(self, cid, name, status, detail="", how=""):
        self.checks.append({"id": cid, "check": name, "status": status,
                            "detail": detail, "how": how})

    def status(self, s):
        return [c for c in self.checks if c["status"] == s]

    @property
    def errors(self):
        return self.status("fail")

    @property
    def warnings(self):
        return self.status("warn")

    @property
    def production_ready(self):
        return not self.errors

    def as_dict(self):
        return {"production_ready": self.production_ready,
                "counts": {s: len(self.status(s)) for s in ("pass", "warn", "fail", "skip")},
                "checks": self.checks}


NUMERIC_FIELDS = ["hero_number", "price", "offer", "delivery", "installment", "down_payment"]


def validate(project, design=None, root=None):
    design = design or config.load_design()
    rep = Report()
    c = project.get("content") or {}
    prov = project.get("provenance") or {}
    assets = project.get("assets") or {}

    # 1 — الحقول المطلوبة
    miss = config.missing_fields(project)
    rep.add("required", "الحقول المطلوبة", "fail" if miss else "pass",
            "ناقص: " + "، ".join(m[0] for m in miss) if miss else "كل الحقول موجودة",
            "config.REQUIRED مقابل ملف المشروع")

    # 2 — أنواع وقيم الحقول (enums)
    bad = []
    for path, allowed in [("project.type", config.PROJECT_TYPES), ("project.tier", config.TIERS),
                          ("project.stage", config.STAGES), ("assets.photo_source", config.PHOTO_SOURCES)]:
        v = config.get(project, path)
        if v not in (None, "") and v not in allowed:
            bad.append(f"{path}={v} (المسموح: {'/'.join(allowed)})")
    fmts = project.get("formats") or []
    fmts = [f["id"] if isinstance(f, dict) else f for f in fmts]
    unknown = [f for f in fmts if f not in config.FORMAT_IDS]
    if unknown:
        bad.append("مقاسات غير معروفة: " + ", ".join(unknown))
    rep.add("schema", "صحة القيم والأنواع", "fail" if bad else "pass",
            "؛ ".join(bad) if bad else "كل القيم من القوائم المعتمدة",
            "فحص enums: نوع المشروع، الفئة، المرحلة، مصدر الصورة، المقاسات")

    # 3 — الصورة (المسار بيتحل من جذر المستودع، مش من مجلد التشغيل)
    def _asset_exists(rel):
        if not rel:
            return False
        q = Path(rel)
        return (q if q.is_absolute() else Path(root or config.ROOT) / q).exists()

    photo = assets.get("photo")
    p_ok = _asset_exists(photo)
    rep.add("photo", "وجود صورة المشروع", "pass" if p_ok else "fail",
            str(photo) if p_ok else f"مش موجودة: {photo or 'فاضي'}",
            "Path.exists على المسار بعد تحويله لمسار مطلق من جذر المستودع")

    # 4 — اللوجو (مكانه brand.logo، وبنقبل assets.logo كاحتياطي)
    logo = config.get(project, "brand.logo") or assets.get("logo")
    l_ok = _asset_exists(logo)
    # P0-2: اللوجو جزء من الإعلان — غيابه بيمنع الإنتاج، مش تحذير بيتعدّى
    rep.add("logo", "وجود اللوجو", "pass" if l_ok else "fail",
            str(logo) if l_ok else f"مفيش لوجو — الإنتاج ممنوع: {logo or 'brand.logo و assets.logo فاضيين'}",
            "Path.exists على brand.logo أو assets.logo من جذر المستودع")

    # 5 — الخطوط
    fdir = Path(design.get("fonts_dir") or "engine/assets/fonts")
    if not fdir.is_absolute():
        fdir = Path(root or config.ROOT) / fdir
    missing_fonts = []
    for role, spec in (config.get(project, "brand.fonts") or design.get("fonts") or {}).items():
        f = spec.get("file") if isinstance(spec, dict) else spec
        if f and not (fdir / f).exists():
            missing_fonts.append(f"{role}:{f}")
    rep.add("fonts", "وجود الخطوط", "fail" if missing_fonts else "pass",
            "ناقص: " + "، ".join(missing_fonts) if missing_fonts else f"كل الخطوط في {fdir}",
            f"Path.exists لكل ملف خط في {fdir}")

    # 6 — ألوان HEX
    colors = config.get(project, "brand.colors") or design.get("colors") or {}
    META_KEYS = {"note", "comment", "_note"}
    bad_hex = [k for k, v in colors.items() if k not in META_KEYS and not _is_hex(v)]
    rep.add("hex", "صحة ألوان HEX", "fail" if bad_hex else "pass",
            "غير صالح: " + "، ".join(bad_hex) if bad_hex else f"{len(colors)} لون كلهم صالحين",
            "تعبير نمطي على #RGB أو #RRGGBB")

    # 7 — التباين
    pairs, fails = [], []
    base, accent = colors.get("base"), colors.get("accent")
    sec = colors.get("secondary", "#FFFFFF")
    muted = colors.get("muted")
    if _is_hex(base) and _is_hex(sec):
        pairs.append(("النص الأساسي على الخلفية", contrast(sec, base), 4.5))
    if _is_hex(base) and _is_hex(accent):
        pairs.append(("الـCTA (خلفية الأساسي على الأكسنت)", contrast(base, accent), 4.5))
    if _is_hex(base) and _is_hex(muted):
        pairs.append(("النص الثانوي على الخلفية", contrast(muted, base), 4.5))
    if _is_hex(base) and _is_hex(colors.get("accent_headline", accent)):
        pairs.append(("العنوان بالأكسنت على الخلفية", contrast(colors.get("accent_headline", accent), base), 4.5))
    for name, ratio, floor in pairs:
        if ratio < floor:
            fails.append(f"{name} = {ratio}:1 < {floor}:1")
    rep.add("contrast", "نسب التباين", "fail" if fails else ("pass" if pairs else "skip"),
            "؛ ".join(fails) if fails else
            (" · ".join(f"{n} {r}:1" for n, r, _ in pairs) if pairs else "مفيش ألوان كافية للحساب"),
            "WCAG 2.2 relative luminance — نفس الشيفرة في brain/creative-rules.md §5.1")

    # 8 — أحجام الخطوط
    rules = design.get("rules") or {}
    min_px = float(rules.get("min_font_px", 40))
    floors = {"headline": float(rules.get("headline_min_px", 90)),
              "cta": float(rules.get("cta_min_px", 45))}
    small = []
    for f in design.get("formats") or []:
        if f["id"] not in fmts:
            continue
        w = float(f["w"])
        for b in (design.get("layout", {}).get("top", []) + design.get("layout", {}).get("bottom", [])):
            if f["id"] in (b.get("skip_formats") or []):
                continue
            if b.get("type") == "line":
                px = round(float(b.get("size", 0.05)) * w, 1)
                floor = floors["headline"] if b.get("primary") else min_px
                if px < floor - 0.5:
                    small.append(f"{f['id']}/{b.get('field')} {round(px)}px < {int(floor)}px")
            if b.get("type") == "cta":
                px = round(float(b.get("size", 0.045)) * w, 1)
                if px < floors["cta"] - 0.5:
                    small.append(f"{f['id']}/cta {round(px)}px < {int(floors['cta'])}px")
    rep.add("font_sizes", "أحجام الخطوط", "fail" if small else "pass",
            "؛ ".join(small[:6]) if small else "كل الأحجام فوق الحد الأدنى",
            "حجم البلوك النسبي × عرض الكادر مقابل حدود design-template.rules")

    # 9 — الهوامش والمساحات الآمنة
    m = []
    for k in ("safe_margin_top", "safe_margin_bottom", "side_margin"):
        v = rules.get(k)
        if v is None:
            continue
        if not (0.02 <= float(v) <= 0.40):
            m.append(f"{k}={v} خارج المدى 2%–40%")
    tb = float(rules.get("safe_margin_top", 0.1)) + float(rules.get("safe_margin_bottom", 0.1))
    if tb > 0.60:
        m.append(f"فوق+تحت = {round(tb * 100)}% — مساحة العمل أقل من 40% من الكادر")
    rep.add("margins", "سلامة الهوامش", "fail" if m else "pass",
            "؛ ".join(m) if m else "الهوامش داخل المدى المعتمد",
            "قيم rules في design-template مقابل حدود brain/composition-rules.md")

    # 10 — دخول النص في المساحة (قياس فعلي لو الخطوط موجودة)
    fit_status, fit_detail = "skip", "مفيش خطوط — القياس الفعلي بيحصل في preflight بعد الرندر"
    if not missing_fonts:
        try:
            import render as R
            book = R.FontBook(config.get(project, "brand.fonts") or design.get("fonts"), fdir)
            tpl = config.compose(project, design, root)
            over = []
            for fmt in tpl["formats"]:
                rr = R.Renderer(tpl, fmt, book, tpl["assets"])
                rr.render()
                if rr.warnings:
                    over += [f"{fmt['id']}: {w}" for w in rr.warnings]
            fit_status = "warn" if over else "pass"
            fit_detail = "؛ ".join(over[:5]) if over else "كل المقاسات رندرت والنص جوّه المساحة"
        except Exception as e:  # noqa: BLE001
            fit_status, fit_detail = "skip", f"القياس مش ممكن: {type(e).__name__}: {e}"
    rep.add("text_fit", "دخول النص في المساحة", fit_status, fit_detail,
            "رندر تجريبي في الذاكرة لكل مقاس وجمع تحذيرات render.py")

    # 11 — المقاسات
    bad_fmt = []
    for f in design.get("formats") or []:
        if f["id"] in fmts and (int(f["w"]) < 600 or int(f["h"]) < 600):
            bad_fmt.append(f"{f['id']}={f['w']}×{f['h']}")
    rep.add("formats", "صلاحية المقاسات", "fail" if bad_fmt or not fmts else "pass",
            "؛ ".join(bad_fmt) if bad_fmt else f"{len(fmts)} مقاس صالح: {', '.join(fmts)}",
            "أبعاد design-template + قائمة المقاسات في ملف المشروع")

    # 12 — تأكيد الأرقام (حرج)
    used = [k for k in NUMERIC_FIELDS if str(c.get(k) or "").strip()]
    confirmed = bool(prov.get("numbers_confirmed_by_developer"))
    if used and not confirmed:
        st, det = "fail", (f"أرقام مستخدمة ({', '.join(used)}) و numbers_confirmed_by_developer=false — "
                           "ممنوع إنتاج نهائي، مسموح Preview بعلامة غير معتمد فقط")
    elif used and confirmed:
        st, det = "pass", f"أرقام مستخدمة ({', '.join(used)}) ومؤكدة من المطور"
    else:
        st, det = "pass", "مفيش أرقام في الكريتيف — مفيش حاجة تتأكد"
    rep.add("numbers", "تأكيد الأرقام", st, det,
            "provenance.numbers_confirmed_by_developer مقابل الحقول الرقمية المستخدمة")

    # 13 — توثيق الادعاءات
    claims = prov.get("claims") or []
    undocumented = [x for x in claims if not (isinstance(x, dict) and x.get("source"))]
    no_source = not str(prov.get("source") or "").strip()
    if no_source:
        st, det = "fail", "provenance.source فاضي — مفيش مصدر لبيانات المشروع"
    elif undocumented:
        st, det = "fail", f"{len(undocumented)} ادعاء من غير مصدر"
    else:
        st, det = "pass", (f"{len(claims)} ادعاء كلهم بمصدر" if claims else "مفيش ادعاءات مسجلة")
    rep.add("claims", "توثيق الادعاءات", st, det,
            "كل عنصر في provenance.claims لازم يكون فيه source")

    # 14 — الإفصاح عن طبيعة الصورة
    src = assets.get("photo_source")
    disc = str(c.get("disclaimer") or "").strip()
    need = src in ("rendering", "conceptual", "ai")
    if need and not disc:
        st, det = "fail", f"الصورة {src} ومفيش disclaimer في المحتوى"
    elif need:
        st, det = "pass", f"الصورة {src} والإفصاح موجود: «{disc}»"
    else:
        st, det = "pass", "صورة حقيقية — الإفصاح مش إلزامي"
    rep.add("disclosure", "الإفصاح عن طبيعة الصورة", st, det,
            "assets.photo_source مقابل content.disclaimer")

    # P0-1 — الرقم التشغيلي: ASCII وصيغة مقبولة، وإلا مفيش إنتاج
    _wa = config.contact_number(project)
    _cta = str(c.get("cta") or "").strip()
    _cta_needs_number = any(w in _cta.lower() for w in config.CTA_CONTACT_WORDS)
    try:
        config.check_operational_phone(_wa)
        if not _wa and _cta_needs_number:
            rep.add("phone_operational", "الرقم التشغيلي", "fail",
                    f"الـCTA «{_cta}» بيطلب تواصل ومفيش رقم في contact.whatsapp ولا contact.phone",
                    "config.contact_number + config.check_operational_phone")
        else:
            rep.add("phone_operational", "الرقم التشغيلي", "pass",
                    "الرقم التشغيلي ASCII وبصيغة مقبولة" if _wa else "مفيش رقم تشغيلي ومفيش CTA بيطلب تواصل",
                    "config.contact_number + config.check_operational_phone")
    except ValueError as e:
        rep.add("phone_operational", "الرقم التشغيلي", "fail", str(e),
                "config.contact_number + config.check_operational_phone")

    # P0-1 — نظام الأرقام: نظام واحد، وممنوع خلط النظامين في المحتوى الخام
    try:
        import numbering as _num
    except ImportError:  # pragma: no cover
        _num = None
    if _num is not None:
        sys_name = str(c.get("numbering") or "latin").strip()
        # كل نص خام هيترسم فعلًا: محتوى المشروع + نصوص القوالب الحرفية،
        # وقبل أي تحويل — عشان الخلط الحقيقي مايتخبّاش ورا التحويل
        _operational = tuple(getattr(config, "OPERATIONAL_FIELDS", ()) or ())
        raw_items = []
        for _k, _v in c.items():
            if _k in _operational:
                continue
            if isinstance(_v, str):
                _s = _num.detect_systems(_v)
                if _s:
                    raw_items.append((f"content.{_k}", _s))
        for _sec in ("top", "bottom"):
            for _i, _blk in enumerate((design.get("layout") or {}).get(_sec) or []):
                for _key in ("text", "unit_text"):
                    _v = _blk.get(_key)
                    if isinstance(_v, str):
                        _s = _num.detect_systems(_v)
                        if _s:
                            raw_items.append((f"layout.{_sec}[{_i}].{_key}", _s))
        seen = set()
        for _src, _s in raw_items:
            seen |= _s
        if sys_name not in _num.SYSTEMS:
            rep.add("numbering", "نظام الأرقام", "fail",
                    f"نظام غير معروف: {sys_name!r}",
                    "content.numbering مقابل numbering.SYSTEMS")
        elif len(seen) > 1:
            latin_only = [k for k, v in raw_items if v == {"latin"}]
            arabic_only = [k for k, v in raw_items if v == {"arabic_indic"}]
            # الحقل اللي فيه النظامين في نفسه لازم يتسمّى، مش يختفي من القائمتين
            both = [k for k, v in raw_items if len(v) > 1]
            parts = []
            if latin_only:
                parts.append(f"لاتيني في: {latin_only[:4]}")
            if arabic_only:
                parts.append(f"عربي في: {arabic_only[:4]}")
            if both:
                parts.append(f"الحقل نفسه فيه النظامين في: {both[:4]}")
            rep.add("numbering", "نظام الأرقام", "fail",
                    "خلط بين النظامين قبل التحويل — " + "؛ ".join(parts),
                    "numbering.detect_systems على المحتوى الخام + نصوص القوالب قبل compose")
        else:
            try:
                try:
                    composed = config.compose(project, design, root)
                except SystemExit as e:
                    raise ValueError(str(e))
                drawn = [v for k, v in (composed.get("content") or {}).items()
                         if isinstance(v, str) and k not in _operational]
                # نصوص القوالب الحرفية اللي بتترسم على الكادر برضه
                for _sec in ("top", "bottom"):
                    for _blk in (composed.get("layout") or {}).get(_sec) or []:
                        for _key in ("text", "unit_text"):
                            if isinstance(_blk.get(_key), str):
                                drawn.append(_blk[_key])
                _num.assert_single_system(drawn, sys_name)
                rep.add("numbering", "نظام الأرقام", "pass",
                        f"نظام واحد: {sys_name} على {len(drawn)} نص مرسوم",
                        "config.compose + assert_single_system على المحتوى بعد التحويل")
            except (ValueError, SystemExit) as e:
                rep.add("numbering", "نظام الأرقام", "fail", f"{type(e).__name__}: {e}",
                        "config.compose + assert_single_system على المحتوى بعد التحويل")

    # إضافي — Placeholders
    ph = config.placeholders(project)
    content_ph = [k for k in ph if k.startswith(("content.", "contact.", "project.name", "brand.name"))]
    rep.add("placeholders", "قيم Placeholder في المحتوى", "fail" if content_ph else "pass",
            "؛ ".join(content_ph[:8]) if content_ph else "مفيش Placeholder في المحتوى",
            "config.is_placeholder على حقول المحتوى")

    return rep


def main():
    ap = argparse.ArgumentParser(description="فحص ملف مشروع قبل الإنتاج")
    ap.add_argument("project")
    ap.add_argument("--design", default=None)
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--strict", action="store_true", help="التحذيرات تبقى أخطاء")
    a = ap.parse_args()

    project = config.load(a.project)
    rep = validate(project, config.load_design(a.design))
    if a.strict:
        for c in rep.checks:
            if c["status"] == "warn":
                c["status"] = "fail"

    if a.json:
        print(json.dumps(rep.as_dict(), ensure_ascii=False, indent=2))
    else:
        icon = {"pass": "✔", "warn": "⚠", "fail": "✘", "skip": "–"}
        for c in rep.checks:
            print(f"{icon[c['status']]} {c['check']}: {c['detail']}")
        print(f"\nالنتيجة: {'جاهز للإنتاج' if rep.production_ready else 'ممنوع الإنتاج'} "
              f"({len(rep.errors)} خطأ · {len(rep.warnings)} تحذير)")
    sys.exit(0 if rep.production_ready else 1)


if __name__ == "__main__":
    main()
