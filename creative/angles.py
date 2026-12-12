# -*- coding: utf-8 -*-
"""angles.py — توليد 5–10 زوايا تسويقية من حقائق المشروع.

كل زاوية: جمهور + اعتراض + Hook + عنوان + Primary Text + Description + CTA.
قاعدة صارمة: الزاوية مبتتبنيش غير على حقائق متاحة (`facts_used`)، وأي رقم في
نصها لازم يكون من بيانات المشروع — `verify_angle()` بتمنع غير كده.
"""
from __future__ import annotations

from .facts import Facts, numbers_in

BANNED = (
    "أفضل مشروع", "فرصة العمر", "أسعار خيالية", "تم البيع", "sold out",
    "آخر وحدات", "تسليم فوري", "عائد", "مضمون", "١٠٠٪ إنشاء",
)

STAGE_AR = {"off-plan": "تحت الإنشاء", "ready": "جاهز للاستلام"}


def _tpl(text: str, facts: Facts) -> str:
    """تعبئة قالب من الحقائق فقط؛ أي مفتاح ناقص = القالب كله غير صالح."""
    out = text
    for key in ("area", "area_hero", "location", "down_payment", "price", "installment",
                "delivery", "units", "project_name", "developer",
                "down_payment_spoken", "installment_spoken", "delivery_spoken",
                "area_max_spoken", "price_spoken", "brand_name"):
        token = "{" + key + "}"
        if token in out:
            val = facts.get(key)
            if not val:
                return ""
            out = out.replace(token, val)
    return out.strip()


# (id, الاسم, يحتاج, الأولوية, القالب)
ARCHETYPES = [
    dict(
        id="brand", name="الهوية", needs=("project_name", "brand_name"), priority=99,
        audience="أي حد بيشوف المشروع لأول مرة",
        objection="مش عارف المشروع ده إيه",
        hook="{project_name}",
        headline="{project_name}",
        hero="location",
        primary="{project_name} من {brand_name}. كلمنا واتساب.",
        description="{brand_name} · {project_name}",
        beats=("hook_brand", "cta"),
    ),
    dict(
        id="price_entry", name="مدخل السعر", needs=("down_payment",), priority=1,
        audience="أسرة بتدور على أول سكن وميزانيتها محدودة",
        objection="السعر أعلى من اللي في إيدي",
        hook="مقدم {down_payment} بس",
        headline="مقدم {down_payment}",
        hero="down_payment",
        primary="شقة في {location} بمقدم {down_payment}. الباقي تقسيط، والتفاصيل على واتساب.",
        description="مقدم {down_payment} · تقسيط ميسر",
        beats=("hook_price", "value_down", "proof_installment", "place", "cta"),
    ),
    dict(
        id="space", name="المساحة", needs=("area",), priority=2,
        audience="أسرة بتكبر ومحتاجة مساحة أكبر",
        objection="الوحدات اللي في السوق أصغر من احتياجي",
        hook="{area} تاخد راحتك",
        headline="{area}",
        hero="area_hero",
        primary="{area} في {location}. مساحة تتوزع صح، والتفاصيل على واتساب.",
        description="{area} · {location}",
        beats=("hook_space", "value_area", "proof_place", "place", "cta"),
    ),
    dict(
        id="location", name="الموقع", needs=("location",), priority=3,
        audience="بيدور على مكان قريب من شغله وخدماته",
        objection="أي مشروع بعيد عن الخدمات مش هينفع",
        hook="في {location}",
        headline="{location}",
        hero="location",
        primary="{project_name} في {location}. موقع تروح منه وتيجي بسهولة. كلمنا واتساب.",
        description="{location} · {project_name}",
        beats=("hook_place", "value_place", "proof_area", "place", "cta"),
    ),
    dict(
        id="installment", name="القسط", needs=("installment",), priority=4,
        audience="ميزانية شهرية محدودة ومحتاج قسط ثابت",
        objection="القسط الشهري بيكسر الميزانية",
        hook="قسطك ثابت",
        headline="{installment}",
        hero="installment",
        primary="قسطك الشهري واضح من الأول: {installment}. مش مفاجآت بعد كده.",
        description="{installment} شهريًا",
        beats=("hook_installment", "value_installment", "proof_area", "place", "cta"),
    ),
    dict(
        id="delivery", name="التسليم", needs=("delivery",), priority=5,
        audience="بيخطط لسكنه في تاريخ معروف",
        objection="مش عايز أستنى من غير موعد واضح",
        hook="التسليم {delivery}",
        headline="{delivery}",
        hero="delivery",
        primary="{project_name} تسليم {delivery}. تعرف موعدك من الأول.",
        description="تسليم {delivery}",
        beats=("hook_delivery", "value_delivery", "proof_area", "place", "cta"),
    ),
    dict(
        id="family", name="الأسرة", needs=("area", "units"), priority=6,
        audience="أسرة بتدور على بيت يستوعب الأولاد",
        objection="المساحات الصغيرة مش مريحة لأسرة",
        hook="بيت يوسع",
        headline="{area_hero}",
        hero="area_hero",
        primary="{units} بمساحة {area} في {location}. مساحة لكل واحد في البيت.",
        description="{units} · {area}",
        beats=("hook_family", "value_area", "proof_place", "place", "cta"),
    ),
    dict(
        id="value_compare", name="مقارنة القيمة", needs=("area", "price"), priority=7,
        audience="بيوازن بين السعر والمساحة",
        objection="بيدفع كتير مقابل مساحة قليلة",
        hook="{area} بالسعر ده",
        headline="{area_hero}",
        hero="price",
        primary="{area} بسعر {price} في {location}. قارن بنفسك.",
        description="{price} · {area}",
        beats=("hook_compare", "value_price", "proof_area", "place", "cta"),
    ),
    dict(
        id="developer", name="ثقة المطور", needs=("developer",), priority=8,
        audience="خايف من مشروع متوقف أو مطور مش معروف",
        objection="مين المطور وله سابقة أعمال؟",
        hook="من {developer}",
        headline="{developer}",
        hero="location",
        primary="{project_name} من {developer} في {location}. اسأل على المشروع على واتساب.",
        description="{developer} · {project_name}",
        beats=("hook_developer", "value_place", "proof_area", "place", "cta"),
    ),
    dict(
        id="offplan", name="مرحلة الإنشاء", needs=("delivery", "location"), priority=9,
        audience="بيحب يدخل بدري في المشروع",
        objection="الجاهز أغلى وأنا مستعجل",
        hook="لسه بتتبني",
        headline="{delivery}",
        hero="delivery",
        primary="المشروع لسه في مرحلة الإنشاء وتسليمه {delivery} في {location}.",
        description="تسليم {delivery}",
        beats=("hook_offplan", "value_delivery", "proof_area", "place", "cta"),
    ),
    dict(
        id="ready_now", name="جاهز للاستلام", needs=("location",), priority=10,
        only_stage="ready",
        audience="محتاج يسكن فورًا مش يستنى",
        objection="مش عايز أدفع وأستنى سنين",
        hook="جاهز تستلم",
        headline="جاهز للاستلام",
        hero="location",
        primary="{project_name} جاهز للاستلام في {location}. كلمنا واتساب.",
        description="جاهز للاستلام · {location}",
        beats=("hook_ready", "value_place", "proof_area", "place", "cta"),
    ),
]

VO = {
    "hook_price": "بتدور على شقة؟ خد بالك من الرقم ده.",
    "hook_space": "المساحة اللي محتاجها فعلًا.",
    "hook_place": "المكان بيغيّر كل حاجة.",
    "hook_installment": "قسطك الشهري من الأول، من غير مفاجآت.",
    "hook_delivery": "موعد التسليم معروف من أول يوم.",
    "hook_family": "بيت يوسع العيلة كلها.",
    "hook_compare": "قارن بنفسك قبل ما تقرر.",
    "hook_developer": "المطور اللي ورا المشروع.",
    "hook_offplan": "المشروع لسه في مرحلة الإنشاء.",
    "hook_ready": "المشروع جاهز للاستلام.",
    "hook_brand": "{project_name}.",
    "value_brand": "من {brand_name}.",
    "value_down": "المقدم {down_payment_spoken}، والباقي تقسيط.",
    "value_area": "مساحة {area_max_spoken} متر، تتوزع صح.",
    "value_price": "سعر يبدأ من {price_spoken}.",
    "value_installment": "القسط {installment_spoken} في الشهر.",
    "value_delivery": "التسليم {delivery_spoken}.",
    "value_place": "في {location}.",
    "proof_installment": "القسط {installment_spoken} في الشهر.",
    "proof_area": "بمساحة {area_max_spoken} متر.",
    "proof_place": "في {location}.",
    "place": "والمكان في {location}.",
    "cta": "كلمنا واتساب، وابعتلك كل التفاصيل.",
}


def _clean(text: str) -> str:
    return " ".join(text.split())


def verify_angle(angle: dict, facts: Facts) -> list:
    """مشاكل الزاوية: أرقام مخترعة أو ادعاءات ممنوعة."""
    problems = []
    allowed = facts.allowed_numbers()
    texts = [angle.get(k, "") for k in ("hook", "headline", "primary_text", "description")]
    for text in texts:
        for n in numbers_in(text):
            if n not in allowed and n.replace(",", "") not in allowed:
                problems.append(f"رقم غير موجود في بيانات المشروع: {n}")
        for bad in BANNED:
            if bad in text:
                problems.append(f"ادعاء ممنوع: {bad}")
    return problems


def generate(facts: Facts, limit: int = 10) -> dict:
    """يرجّع الزوايا المتاحة + الزوايا المستبعدة وسببها."""
    stage = facts.get("stage")
    made, skipped = [], []
    for arch in sorted(ARCHETYPES, key=lambda a: a["priority"]):
        if arch.get("only_stage") and stage != arch["only_stage"]:
            skipped.append({"id": arch["id"], "reason": f"مرحلة المشروع مش {arch['only_stage']}"})
            continue
        missing = [k for k in arch["needs"] if not facts.has(k)]
        if missing:
            skipped.append({"id": arch["id"], "reason": "حقائق ناقصة: " + ", ".join(missing)})
            continue
        hook = _tpl(arch["hook"], facts)
        headline = _tpl(arch["headline"], facts)
        primary = _tpl(arch["primary"], facts)
        desc = _tpl(arch["description"], facts)
        if not (hook and headline and primary):
            skipped.append({"id": arch["id"], "reason": "قالب مش قابل للتعبئة"})
            continue
        angle = {
            "id": arch["id"], "name": arch["name"],
            "audience": _clean(arch["audience"]), "objection": _clean(arch["objection"]),
            "hook": _clean(hook), "headline": _clean(headline),
            "primary_text": _clean(primary), "description": _clean(desc),
            "cta": facts.get("cta_label") or "كلمنا واتساب",
            "hero_fact": arch["hero"], "hero_word": facts.get(arch["hero"]),
            "beats": list(arch["beats"]),
            "facts_used": list(arch["needs"]),
        }
        problems = verify_angle(angle, facts)
        if problems:
            skipped.append({"id": arch["id"], "reason": "؛ ".join(problems)})
            continue
        made.append(angle)
        if len(made) >= limit:
            break

    warnings = []
    if not made:
        raise SystemExit(
            "مفيش أي زاوية ممكنة — البيانات التجارية ناقصة كلها. الناقص: "
            + ", ".join(facts.missing))
    if len(made) < 5:
        warnings.append(
            f"الزوايا المتاحة {len(made)} بس (المطلوب 5–10). الناقص في البيانات: "
            + ", ".join(facts.missing))
    return {"angles": made, "skipped": skipped, "count": len(made), "warnings": warnings}


def vo_line(key: str, facts: Facts) -> str:
    tpl = VO.get(key, "")
    if not tpl:
        return ""
    out = _tpl(tpl, facts)
    return _clean(out) if out else ""
