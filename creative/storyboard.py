# -*- coding: utf-8 -*-
"""storyboard.py — ستوري بورد لكل فيديو: لقطة، حركة كاميرا، نص، VO، مدة، انتقال، أصول."""
from __future__ import annotations

SHOT_DESC = {
    "hero": "لقطة واسعة على المشروع (الصورة الأساسية)",
    "facade": "لقطة أقرب على الواجهة",
    "garden": "لقطة على المسطحات/المساحات الخارجية",
}
CAM_DESC = {"push": "زوم داخل", "pull": "زوم خارج", "pan-l": "بان يسار",
            "pan-r": "بان يمين", "still": "ثابتة"}
COMP_DESC = {
    "band-up": "شريط علوي داكن + صورة تحت",
    "band-low": "صورة كاملة + شريط سفلي داكن",
    "hero-card": "صورة كاملة + كارت نص",
    "side-block": "بلوك نص جانبي على صورة كاملة",
    "inset-frame": "صورة مؤطرة + شريط نص",
    "stat-row": "صورة كاملة + صف أرقام",
    "split-stack": "صورتين فوق بعض + شريط نص",
}


def enrich(script: dict, assets=None) -> dict:
    scenes = []
    for sc in script["scenes"]:
        s = dict(sc)
        s["shot_desc"] = SHOT_DESC.get(sc.get("shot"), "لقطة المشروع")
        s["camera_desc"] = CAM_DESC.get(sc.get("motion"), "ثابتة")
        s["comp_desc"] = COMP_DESC.get(sc.get("comp"), "")
        s["on_screen"] = [x for x in (sc.get("kicker"), sc.get("headline"),
                                      (sc.get("price") or {}).get("value"),
                                      (sc.get("price") or {}).get("unit"),
                                      sc.get("detail"),
                                      " + ".join(x["value"] for x in sc.get("stats", [])) if sc.get("stats") else None,
                                      sc.get("cta") and "زر CTA") if x]
        s["assets_required"] = [f"photo:{sc.get('shot', 'hero')}"] + (
            ["logo"] if sc.get("cta") else [])
        scenes.append(s)
    out = dict(script)
    out["scenes"] = scenes
    out["total_duration"] = round(sum(s["dur"] for s in scenes), 2)
    return out


def validate(story: dict, assets=None, allowed_comps=None) -> list:
    problems = []
    if not story["scenes"]:
        problems.append("الستوري بورد مفيهوش مشاهد")
    allowed = allowed_comps or {"band-up", "band-low", "hero-card", "side-block",
                                "inset-frame", "stat-row", "split-stack"}
    total = 0.0
    for s in story["scenes"]:
        total += s["dur"]
        if s["dur"] <= 0:
            problems.append(f"{s['id']}: مدة غير صالحة")
        if s.get("comp") not in allowed:
            problems.append(f"{s['id']}: تركيب غير معروف {s.get('comp')}")
        if not s.get("on_screen"):
            problems.append(f"{s['id']}: مفيش نص على الشاشة")
        words = len(str(s.get("vo", "")).split())
        if words and words / s["dur"] > 3.4:
            problems.append(f"{s['id']}: الـVO سريع ({words} كلمة في {s['dur']}ث)")
        for req in s.get("assets_required", []):
            if req.startswith("photo:") and assets is not None:
                role = assets.by_role("photo")
                if role is None or not role["exists"]:
                    problems.append(f"{s['id']}: أصل مفقود {req}")
    if abs(total - story["total_duration"]) > 0.01:
        problems.append("مجموع مدد المشاهد مش مطابق للمدة الكلية")
    if len(story["scenes"]) < 3:
        problems.append("أقل من 3 مشاهد — مش فيديو بمشاهد متعددة")
    return problems


def markdown(story: dict, facts=None, angle=None) -> str:
    head = [f"# ستوري بورد — {angle.get('name') if angle else story.get('angle_id')}",
            "",
            f"- الزاوية: `{story['angle_id']}`",
            f"- المدة الكلية: {story['total_duration']} ثانية",
            f"- عدد المشاهد: {len(story['scenes'])}", ""]
    rows = ["| # | المدة | التركيب | اللقطة | الكاميرا | النص على الشاشة | الـVO | الانتقال |",
            "|---|---|---|---|---|---|---|---|"]
    for s in story["scenes"]:
        rows.append("| {id} | {dur}ث | {comp} | {shot} | {cam} | {on} | {vo} | {tr} |".format(
            id=s["id"], dur=s["dur"], comp=s.get("comp_desc") or s.get("comp"),
            shot=s.get("shot_desc"), cam=s.get("camera_desc"),
            on=" / ".join(s.get("on_screen") or []), vo=s.get("vo", "—"),
            tr=s.get("transition", "cut")))
    tail = ["", "## توقيت الـVO", ""]
    for v in story.get("vo_lines", []):
        tail.append(f"- {v['start']}ث → {v['start'] + v['dur']}ث ({v['scene']}): {v['text']}")
    if story.get("warnings"):
        tail += ["", "## تحذيرات", ""] + [f"- {w}" for w in story["warnings"]]
    return "\n".join(head + rows + tail) + "\n"
