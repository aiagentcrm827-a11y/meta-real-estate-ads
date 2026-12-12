# -*- coding: utf-8 -*-
"""script.py — من الزاوية لسيناريو فيديو: مشاهد + VO + نص على الشاشة + توقيت.

كل مشهد بيخرج بالشكل اللي محرك الفيديو بيفهمه مباشرة (comp/shot/motion/text).
مفيش أي رقم جديد هنا: كل حاجة من `Facts`.
"""
from __future__ import annotations

from . import angles as A
from .facts import Facts

MAX_WORDS_PER_SEC = 3.2
DUR = {"hook": 2.8, "value": 2.6, "proof": 2.2, "place": 2.2, "stats": 2.2, "cta": 3.0}

UNIT_LABEL = {
    "down_payment": "مقدم", "area_hero": "م²", "price": "السعر",
    "installment": "شهريًا", "delivery": "التسليم", "location": "الموقع",
}


def _short(text: str, max_words: int = 5) -> str:
    words = str(text).split()
    return " ".join(words[:max_words])


def _fit_vo(line: str, dur: float, warnings: list, scene_id: str) -> str:
    words = line.split()
    limit = int(dur * MAX_WORDS_PER_SEC)
    if len(words) <= limit:
        return line
    warnings.append(f"{scene_id}: الـVO أطول من المشهد — اتقصّر من {len(words)} لكلمة لـ{limit}")
    return " ".join(words[:limit])


def _price_block(facts: Facts, hero: str):
    if hero == "area_hero" and facts.has("area_max"):
        return {"value": facts.get("area_max"), "unit": "م²"}
    if hero == "down_payment" and facts.has("down_payment"):
        return {"value": facts.get("down_payment"), "unit": "مقدم"}
    if hero == "price" and facts.has("price"):
        return {"value": facts.get("price"), "unit": ""}
    if hero == "installment" and facts.has("installment"):
        return {"value": facts.get("installment"), "unit": "شهريًا"}
    if hero == "delivery" and facts.has("delivery"):
        return {"value": facts.get("delivery"), "unit": "التسليم"}
    if hero == "location" and facts.has("location"):
        return {"value": facts.get("location"), "unit": "الموقع"}
    return None


def _stats(facts: Facts):
    out = []
    for key, label in (("area", "المساحة"), ("down_payment", "المقدم"),
                       ("installment", "القسط"), ("delivery", "التسليم")):
        if facts.has(key) and len(out) < 3:
            out.append({"value": facts.get(key), "label": label})
    return out if len(out) >= 2 else None


def _beat_kind(beat: str) -> str:
    if beat.startswith("hook"):
        return "hook"
    if beat.startswith("value"):
        return "value"
    if beat.startswith("proof"):
        return "proof"
    return beat if beat in DUR else "proof"


def build_script(angle: dict, facts: Facts, with_stats: bool = True) -> dict:
    warnings = []
    project = facts.get("project_name")
    location = facts.get("location")
    kicker_default = " · ".join(x for x in (project, location) if x)
    hero = angle.get("hero_fact") or "price"
    scenes = []
    order = list(angle.get("beats") or ["hook_price", "value_down", "proof_area", "place", "cta"])
    if with_stats and _stats(facts) and "stats" not in [b for b in order]:
        order.insert(len(order) - 1, "stats")

    for i, beat in enumerate(order):
        kind = _beat_kind(beat)
        sid = f"s{i + 1}"
        dur = DUR[kind]
        sc = {"id": sid, "role": kind, "beat": beat, "dur": dur,
              "transition": "fade" if kind == "hook" else ("wipe" if kind == "value" else "cut"),
              "text_anim": "words", "sfx": [], "shot": "hero", "motion": "push"}

        if kind == "hook":
            head = _short(angle["hook"], 5)
            kick = kicker_default
            if kick and head and kick.strip() == head.strip():
                kick = facts.get("brand_name") if facts.get("brand_name") != head else ""
            sc.update(comp="band-up", kicker=kick, headline=head, vo=A.vo_line(beat, facts))
            sc["sfx"] = ["whoosh"]
        elif kind == "value":
            block = _price_block(facts, hero)
            # لو فيه بلوك رقم كبير، العنوان بيتشال عشان ما يتكررش نفس الكلام
            head = None if block else _short(angle["headline"], 4)
            sc.update(comp="hero-card", kicker=angle.get("name", ""),
                      headline=head, price=block,
                      shot="facade", motion="pull", text_anim="scale",
                      vo=A.vo_line(beat, facts))
            sc["sfx"] = ["impact"]
        elif kind == "proof":
            fact_key = beat.replace("proof_", "")
            fact_key = {"installment": "installment", "area": "area",
                        "place": "location"}.get(fact_key, "area")
            value = facts.get(fact_key) or facts.get("area")
            if not value:
                warnings.append(f"{sid}: اتشال — مفيش قيمة للعرض")
                continue
            sc.update(comp="side-block", kicker=UNIT_LABEL.get(fact_key, ""),
                      headline=value, detail=("في " + location) if location else "",
                      shot="garden", motion="pan-l", vo=A.vo_line(beat, facts))
        elif kind == "stats":
            sc.update(comp="stat-row", kicker=project, stats=_stats(facts),
                      shot="facade", motion="pan-r", text_anim="stagger",
                      vo="الأرقام كلها قدامك.")
            sc["sfx"] = ["click"]
        elif kind == "place":
            sc.update(comp="inset-frame", kicker="الموقع", headline=location or project,
                      detail=facts.get("features") or project, shot="hero", motion="still",
                      vo=A.vo_line("place", facts))
        else:  # cta
            hw = facts.get("headline_word") or ""
            cta_head = (hw + " في " + location) if (hw and location) else (project or "")
            sc.update(comp="hero-card", kicker=facts.get("brand_name") or project,
                      headline=_short(cta_head or (facts.get("cta_label") or "كلمنا واتساب"), 5),
                      detail=location, cta=True, shot="hero", motion="push",
                      text_anim="scale", vo=A.vo_line("cta", facts))
            sc["sfx"] = ["whoosh"]

        if sc.get("vo"):
            sc["vo"] = _fit_vo(sc["vo"], dur, warnings, sid)
        # مشهد من غير أي نص على الشاشة = مشهد فاضي، بيتشال
        has_text = any(sc.get(k) for k in ("headline", "price", "stats", "detail", "cta"))
        if not has_text:
            warnings.append(f"{sid}: اتشال — مفيش نص متاح من البيانات")
            continue
        scenes.append({k: v for k, v in sc.items() if v not in (None, "", [])})

    total = round(sum(s["dur"] for s in scenes), 2)
    return {
        "angle_id": angle["id"], "angle_name": angle.get("name"),
        "total_duration": total, "scenes": scenes, "warnings": warnings,
        "vo_lines": [{"scene": s["id"], "start": round(sum(x["dur"] for x in scenes[:i]), 2),
                      "dur": s["dur"], "text": s.get("vo", "")}
                     for i, s in enumerate(scenes)],
    }


def build_all(angles_result: dict, facts: Facts, limit: int = 3) -> list:
    out = []
    for angle in angles_result["angles"][:limit]:
        out.append(build_script(angle, facts))
    return out
