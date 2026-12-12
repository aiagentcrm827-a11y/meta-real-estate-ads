# -*- coding: utf-8 -*-
"""textlayer.py — رسم نص المشهد مع تسجيل صندوق كل عنصر.

الفايدة: كل عنصر (kicker · headline · price · stats · detail · cta · phone)
بيترسم لوحده وبيتسجل صندوقه من `textbbox` الحقيقي. ده اللي بيسمح بفحص تصادم
على الصناديق المرسومة فعلًا، مش على تقدير من نموذج التخطيط.
"""
from __future__ import annotations

LH = {"kicker": 1.34, "headline": 1.18, "price": 1.06, "unit": 1.30,
      "detail": 1.44, "cta": 1.24, "phone": 1.14, "stat": 1.08}
GAP = {"kicker": 0.55, "headline": 0.34, "price": 0.10, "unit": 0.42,
       "detail": 0.45, "cta": 0.55, "stats": 0.55}


def _shrink(st, text, size, weight, role, maxw, floor: float = 0.55):
    """يقلّل حجم السطر لحد ما يدخل العرض المتاح. بيرجّع (الحجم، دخل؟).

    القياس على نفس الخط اللي هيترسم بيه. لو السطر مش دخل حتى عند الحد الأدنى
    بيترفع علم overflow للـQC بدل ما يتقص على حدود الكادر في السر.
    """
    size = float(size)
    lo = size * floor
    while size > lo and st.B.w(text, size, weight, role) > maxw:
        size = round(size * 0.96, 2)
    return size, st.B.w(text, size, weight, role) <= maxw


def sizes(st, k: float) -> dict:
    T = st.p["_type"]
    s = st.p["_scale"]
    at = lambda v: v * s * k  # noqa: E731
    return {"kicker": at(T["kicker"]), "headline": at(T["heroWord"]),
            "price": at(T["price"]), "unit": at(T["unit"]), "detail": at(T["detail"]),
            "cta": at(T["cta"]), "phone": at(T["phone"]), "stat": at(T["price"] * 0.52),
            "stat_label": at(T["detail"]), "disc": at(T["disc"])}


def _line_h(st, text, size, weight=900):
    top, bottom = st.B.lh(text, size, weight)
    return max(size * 1.0, top + bottom)


def stack_height(st, sc, k: float) -> float:
    S = sizes(st, k)
    h = 0.0
    if sc.get("kicker"):
        h += S["kicker"] * LH["kicker"] + S["kicker"] * GAP["kicker"]
    for ln in (sc.get("headline") or "").split("\n"):
        if ln:
            h += S["headline"] * LH["headline"] + S["headline"] * GAP["headline"]
    if sc.get("price"):
        h += S["price"] * LH["price"]
        if sc["price"].get("unit"):
            h += S["unit"] * LH["unit"] + S["unit"] * GAP["unit"]
        else:
            h += S["price"] * GAP["price"]
    if sc.get("stats"):
        h += S["stat"] * LH["stat"] + S["stat_label"] * LH["stat"] + S["stat"] * GAP["stats"]
    if sc.get("detail"):
        h += S["detail"] * LH["detail"] + S["detail"] * GAP["detail"]
    if sc.get("cta"):
        h += S["cta"] * LH["cta"] + S["cta"] * 0.70
        h += S["phone"] * LH["phone"] if st.p["cta"].get("phone") else 0
    return h


def _stats_width(st, sc, k, maxw):
    S = sizes(st, k)
    n = len(sc["stats"])
    cell = maxw / n
    tot = 0.0
    for item in sc["stats"]:
        wv = st.B.w(str(item.get("value", "")), S["stat"], 900, "stat")
        wl = st.B.w(str(item.get("label", "")), S["stat_label"], 400, "stat_label")
        tot += max(wv, wl)
    return tot, cell


def fits(st, sc, k: float, maxw: float) -> bool:
    S = sizes(st, k)
    if sc.get("kicker") and st.B.w(sc["kicker"], S["kicker"], 700, "kicker") > maxw:
        return False
    for ln in (sc.get("headline") or "").split("\n"):
        if ln and st.B.w(ln, S["headline"], 900, "headline") > maxw:
            return False
    if sc.get("price"):
        if st.B.w(str(sc["price"].get("value", "")), S["price"], 900, "price") > maxw:
            return False
        if sc["price"].get("unit") and st.B.w(sc["price"]["unit"], S["unit"], 700, "unit") > maxw:
            return False
    if sc.get("stats"):
        tot, _ = _stats_width(st, sc, k, maxw)
        if tot > maxw:
            return False
    if sc.get("detail") and st.B.w(sc["detail"], S["detail"], 400, "detail") > maxw:
        return False
    if sc.get("cta"):
        label = st.p["cta"].get("label") or ""
        if st.B.w(label, S["cta"], 900, "cta") + S["cta"] * 1.6 > maxw:
            return False
        if st.p["cta"].get("phone") and st.B.w(st.p["cta"]["phone"], S["phone"], 700, "phone") > maxw:
            return False
    return True


def fit_k(st, sc, maxw: float, maxh: float | None = None, lo: float = 0.42) -> float:
    k = 1.0
    while k > lo and not fits(st, sc, k, maxw):
        k = round(k - 0.02, 3)
    if maxh:
        while k > lo and stack_height(st, sc, k) > maxh:
            k = round(k - 0.02, 3)
    return k


def draw(d, st, sc, area, align, theme, k, marks: dict) -> list:
    """يرسم عناصر النص ويرجّع [{role, box}] بالصناديق الحقيقية."""
    S = sizes(st, k)
    C = st.C
    ink = C["cream"] if theme == "dark" else C["green"]
    sub = C["kicker"] if theme == "dark" else C["mid"]
    x_right = area[2] if align == "right" else (area[0] + area[2]) // 2
    anchor = "rs" if align == "right" else "ms"
    boxes = []

    def rec(role, box):
        marks[role] = list(box)
        boxes.append({"role": role, "box": [int(round(v)) for v in box]})

    def line(text, size, weight, color, role, maxw=None):
        nonlocal y
        if not text:
            return
        if maxw:
            size, ok = _shrink(st, text, size, weight, role, maxw)
            if not ok:
                marks.setdefault("__overflow__", []).append(
                    {"role": role, "text": text[:40],
                     "width": round(st.B.w(text, size, weight, role), 1),
                     "maxw": round(float(maxw), 1)})
        f = st.B.font(size, weight, role)
        top, _ = st.B.lh(text, size, weight, role)
        base = y + top
        d.text((x_right, base), text, font=f, fill=color, anchor=anchor,
               direction="rtl", language="ar")
        box = d.textbbox((x_right, base), text, font=f, anchor=anchor,
                         direction="rtl", language="ar")
        rec(role, box)

    y = float(area[1])
    maxw = float(area[2] - area[0])
    if sc.get("kicker"):
        line(sc["kicker"], S["kicker"], 700, sub, "kicker", maxw)
        y += S["kicker"] * LH["kicker"] + S["kicker"] * GAP["kicker"]
    for i, ln in enumerate((sc.get("headline") or "").split("\n")):
        if not ln:
            continue
        line(ln, S["headline"], 900, ink, "headline" if i == 0 else f"headline_{i}", maxw)
        y += S["headline"] * LH["headline"] + S["headline"] * GAP["headline"]
    if sc.get("price"):
        line(str(sc["price"].get("value", "")), S["price"], 900, ink, "price_value", maxw)
        y += S["price"] * LH["price"]
        if sc["price"].get("unit"):
            line(sc["price"]["unit"], S["unit"], 700, sub, "price_unit", maxw)
            y += S["unit"] * LH["unit"] + S["unit"] * GAP["unit"]
        else:
            y += S["price"] * GAP["price"]
    if sc.get("stats"):
        n = len(sc["stats"])
        avail = area[2] - area[0]
        cell = avail / n
        for i, item in enumerate(sc["stats"]):
            cx = (area[2] - cell * (i + 0.5)) if align == "right" else (area[0] + cell * (i + 0.5))
            vtxt, ltxt = str(item.get("value", "")), str(item.get("label", ""))
            vs, ls = S["stat"], S["stat_label"]
            while vs > 12 and st.B.w(vtxt, vs, 900, "stat") > cell * 0.94:
                vs -= 1
            while ls > 10 and st.B.w(ltxt, ls, 400, "stat_label") > cell * 0.94:
                ls -= 1
            fv = st.B.font(vs, 900, "stat")
            topv, _ = st.B.lh(vtxt, vs, 900, "stat")
            d.text((cx, y + topv), vtxt, font=fv, fill=ink, anchor="ms",
                   direction="rtl", language="ar")
            rec(f"stat_{i}_value", d.textbbox((cx, y + topv), vtxt, font=fv, anchor="ms",
                                              direction="rtl", language="ar"))
            yl = y + S["stat"] * LH["stat"] + S["stat"] * 0.10
            fl = st.B.font(ls, 400, "stat_label")
            topl, _ = st.B.lh(ltxt, ls, 400, "stat_label")
            d.text((cx, yl + topl), ltxt, font=fl, fill=sub, anchor="ms",
                   direction="rtl", language="ar")
            rec(f"stat_{i}_label", d.textbbox((cx, yl + topl), ltxt, font=fl, anchor="ms",
                                              direction="rtl", language="ar"))
        y += S["stat"] * LH["stat"] + S["stat_label"] * LH["stat"] + S["stat"] * GAP["stats"]
    if sc.get("detail"):
        line(sc["detail"], S["detail"], 400, sub, "detail", maxw)
        y += S["detail"] * LH["detail"] + S["detail"] * GAP["detail"]
    if sc.get("cta"):
        cta = st.p["cta"]
        label = cta.get("label") or ""
        f = st.B.font(S["cta"], 900, "cta")
        tw = st.B.w(label, S["cta"], 900, "cta")
        px, py = S["cta"] * 0.55, S["cta"] * 0.32
        bh = S["cta"] * LH["cta"]
        bx1 = x_right if align == "right" else x_right + tw / 2 + px
        bx0 = bx1 - tw - 2 * px
        d.rounded_rectangle([bx0, y, bx1, y + bh + 2 * py], radius=int(S["cta"] * 0.24),
                            fill=C["orange"])
        rec("cta_button", [bx0, y, bx1, y + bh + 2 * py])
        top, _ = st.B.lh(label, S["cta"], 900, "cta")
        d.text(((bx0 + bx1) / 2, y + py + top), label, font=f, fill=C["green"], anchor="ms",
               direction="rtl", language="ar")
        rec("cta_label", d.textbbox(((bx0 + bx1) / 2, y + py + top), label, font=f, anchor="ms",
                                    direction="rtl", language="ar"))
        y += bh + 2 * py + S["cta"] * GAP["cta"]
        phone = cta.get("phone") or ""
        if phone:
            fp = st.B.font(S["phone"], 700, "phone")
            top, _ = st.B.lh(phone, S["phone"], 700, "phone")
            d.text((x_right, y + top), phone, font=fp, fill=ink, anchor=anchor,
                   direction="ltr", language="ar")
            rec("phone", d.textbbox((x_right, y + top), phone, font=fp, anchor=anchor,
                                    direction="ltr", language="ar"))
            y += S["phone"] * LH["phone"]
    return boxes
