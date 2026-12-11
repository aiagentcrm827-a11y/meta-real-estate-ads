# -*- coding: utf-8 -*-
"""stills.py — يقرا نفس ملف بارامترات قالب Remotion (نفس الـschema) ويطلع صور ثابتة بأي مقاس.

مصدر واحد للحقيقة: params/okardia.json (نفس مفاتيح src/params.ts).
التركيبات السبع: band-up · band-low · hero-card · side-block · inset-frame · split-stack · stat-row
"""
import argparse, json, sys
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont, features

PAD = 40
LH = {"kicker": 1.32, "hero": 1.12, "price": 1.04, "unit": 1.3, "detail": 1.42,
      "cta": 1.2, "stat": 1.05, "phone": 1.1, "disc": 1.3}


def hex_rgb(h):
    h = h.lstrip("#")
    return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))


class Book:
    """خط واحد (Cairo متغير) بأوزان 400/700/900."""

    def __init__(self, path):
        self.path = str(path)
        self._c = {}

    def font(self, size, weight=900):
        key = (int(round(size)), int(weight))
        if key not in self._c:
            f = ImageFont.truetype(self.path, key[0])
            try:
                f.set_variation_by_axes([key[1]])
            except Exception:
                pass
            self._c[key] = f
        return self._c[key]

    def w(self, text, size, weight=900):
        return self.font(size, weight).getlength(text, direction="rtl", language="ar")

    def lh(self, text, size, weight=900):
        f = self.font(size, weight)
        b = f.getbbox(text, anchor="ls", direction="rtl", language="ar")
        return -b[1], b[3]


def rect(l, t, r, b):
    return [int(round(l)), int(round(t)), int(round(r)), int(round(b))]


def rw(r):
    return r[2] - r[0]


def rh(r):
    return r[3] - r[1]


class Stills:
    def __init__(self, p):
        self.p = p
        self.B = Book(Path(p["_fonts_dir"]) / p["font"]["file"])
        self.p["_type"] = dict(p["type"])
        self.marks = {}
        self.C = {k: hex_rgb(v) for k, v in p["palette"].items()}

    # ---------- قياس النص ----------
    def stack_h(self, sc, k, W):
        T = self.p["_type"]
        s = self.p["_scale"]
        h = 0
        if sc.get("kicker"):
            h += T["kicker"] * s * k * LH["kicker"] + 12 * k * s
        if sc.get("headline"):
            n = len(sc["headline"].split("\n"))
            h += T["heroWord"] * s * k * LH["hero"] * n + 14 * k * s
        if sc.get("price"):
            h += T["price"] * s * k * LH["price"] + T["unit"] * s * k * LH["unit"] + 10 * k * s
        if sc.get("stats"):
            h += T["price"] * 0.58 * s * k * LH["stat"] + T["detail"] * s * k * LH["stat"] + 18 * k * s
        if sc.get("detail"):
            h += T["detail"] * s * k * LH["detail"] + 10 * k * s
        if sc.get("cta"):
            h += T["cta"] * s * k * LH["cta"] + 16 * k * s + T["phone"] * s * k * 1.1
        return h

    def fits(self, sc, k, maxw, maxh, W):
        T = self.p["_type"]
        s = self.p["_scale"]
        B = self.B
        if self.stack_h(sc, k, W) > maxh:
            return False
        if sc.get("kicker") and B.w(sc["kicker"], T["kicker"] * s * k, 700) > maxw:
            return False
        if sc.get("headline"):
            for ln in sc["headline"].split("\n"):
                if B.w(ln, T["heroWord"] * s * k, 900) > maxw:
                    return False
        if sc.get("detail") and B.w(sc["detail"], T["detail"] * s * k, 400) > maxw:
            return False
        if sc.get("price"):
            if B.w(str(sc["price"]["value"]), T["price"] * s, 900) > maxw:
                return False
            if B.w(sc["price"]["unit"], T["unit"] * s * k, 700) > maxw:
                return False
        if sc.get("stats"):
            tot = 0
            for st in sc["stats"]:
                tot += max(B.w(st["value"], T["price"] * 0.58 * s * k, 900),
                           B.w(st["label"], T["detail"] * s * k, 400)) + 54 * s * k
            if tot > maxw:
                return False
        if sc.get("cta") and B.w(self.p["cta"]["phone"], T["phone"] * s * k, 700) > maxw:
            return False
        return True

    def fit_k(self, sc, maxw, maxh, W):
        k = 1.0
        n = 0
        while not self.fits(sc, k, maxw, maxh, W) and k > 0.4 and n < 240:
            k -= 0.01
            n += 1
        return round(k, 2)

    # ---------- هندسة التركيبات ----------
    def build(self, sc, W, H):
        s = self.p["_scale"]
        safe = self.p["_safe"]
        CORE = rect(safe["side"], safe["top"], W - safe["side"], H - safe["bottom"])
        CW, CH = rw(CORE), rh(CORE)
        pad = PAD * s
        comp = sc["comp"]
        res = 34 * s + self.p["_type"]["disc"] * 1.7 * s
        inner = lambda p: rect(p[0] + pad, p[1] + pad, p[2] - pad, p[3] - pad - res)
        full = lambda key, motion=None, radius=0: {"r": rect(0, 0, W, H), "key": key or "block",
                                                   "motion": motion, "radius": radius}

        def content_w(sc, k):
            T = self.p["_type"]
            w = 0
            if sc.get("kicker"):
                w = max(w, self.B.w(sc["kicker"], T["kicker"] * s * k, 700))
            for ln in (sc.get("headline") or "").split("\n"):
                if ln:
                    w = max(w, self.B.w(ln, T["heroWord"] * s * k, 900))
            if sc.get("price"):
                w = max(w, self.B.w(str(sc["price"]["value"]), T["price"] * s * k, 900),
                        self.B.w(sc["price"]["unit"], T["unit"] * s * k, 700))
            if sc.get("cta"):
                w = max(w, self.B.w(self.p["cta"]["label"], T["cta"] * s * k, 900) + 88 * s * k,
                        self.B.w(self.p["cta"]["phone"], T["phone"] * s * k, 700))
            if sc.get("detail"):
                w = max(w, self.B.w(sc["detail"], T["detail"] * s * k, 400))
            return w

        def kfit(maxw, hfrac):
            k = 1.0
            while k > 0.4 and not self.fits(sc, k, maxw, 10 ** 9, W):
                k = round(k - 0.01, 2)
            maxh = CH * hfrac - 2 * pad - res
            while k > 0.4 and self.stack_h(sc, k, W) > maxh:
                k = round(k - 0.01, 2)
            return k

        if comp == "band-up":
            k = kfit(CW - 2 * pad, 0.80)
            ph = self.stack_h(sc, k, W) + 2 * pad + res
            panel = rect(0, 0, W, CORE[1] + ph)
            area = rect(CORE[0] + pad, CORE[1] + pad, CORE[2] - pad, CORE[1] + ph - pad - res)
            return dict(panel=panel, area=area, theme="dark", align="right", k=k,
                        shots=[{"r": rect(0, CORE[1] + ph, W, H), "key": sc.get("shot") or "block",
                                "motion": sc.get("motion"), "radius": 0}])
        if comp == "band-low":
            k = kfit(CW - 2 * pad, 0.80)
            ph = self.stack_h(sc, k, W) + 2 * pad + res
            panel = rect(0, CORE[3] - ph - 20 * s, W, CORE[3] + 10 * s)
            area = rect(CORE[0] + pad, panel[1] + pad, CORE[2] - pad, CORE[3] - 20 * s - pad - res)
            return dict(panel=panel, area=area, theme="dark", align="right", k=k,
                        shots=[full(sc.get("shot"), sc.get("motion"))])
        if comp == "hero-card":
            k = kfit(CW - 2 * pad, 0.80)
            ch = self.stack_h(sc, k, W) + 2 * pad + res
            bw = min(CW, max(CW * 0.52, content_w(sc, k) + 2 * pad + 60 * s))
            cx = (W - bw) // 2
            panel = rect(cx, CORE[3] - ch - 20 * s, cx + bw, CORE[3] - 20 * s)
            return dict(panel=panel, area=inner(panel), theme="light", align="center", k=k,
                        shots=[full(sc.get("shot"), sc.get("motion"))])
        if comp == "side-block":
            bw = CW * 0.62
            k = kfit(bw - 2 * pad, 0.80)
            bw = min(CW * 0.78, max(CW * 0.34, content_w(sc, k) + 2 * pad + 60 * s))
            k = kfit(bw - 2 * pad, 0.80)
            bh = self.stack_h(sc, k, W) + 2 * pad + res
            panel = rect(CORE[2] - bw, CORE[3] - bh - 20 * s, CORE[2], CORE[3] - 20 * s)
            return dict(panel=panel, area=inner(panel), theme="dark", align="right", k=k,
                        shots=[full(sc.get("shot"), sc.get("motion"))])
        if comp == "inset-frame":
            k = kfit(CW - 2 * pad, 0.80)
            ch = self.stack_h(sc, k, W) + 2 * pad + res
            panelTop = CORE[3] - ch
            panel = rect(0, panelTop, W, CORE[3] + 10 * s)
            area = rect(CORE[0] + pad, panelTop + pad, CORE[2] - pad, CORE[3] - pad - res)
            return dict(panel=panel, area=area, theme="dark", align="right", k=k,
                        shots=[{"r": rect(CORE[0], CORE[1] + CH * 0.02, CORE[2], panelTop - 26 * s),
                                "key": sc.get("shot") or "block",
                                "motion": sc.get("motion"), "radius": 22 * s}])
        if comp == "split-stack":
            k = kfit(CW - 2 * pad, 0.80)
            ch = self.stack_h(sc, k, W) + 2 * pad + res
            panelTop = CORE[3] - ch
            panel = rect(0, panelTop, W, CORE[3] + 10 * s)
            area = rect(CORE[0] + pad, panelTop + pad, CORE[2] - pad, CORE[3] - pad - res)
            top = CORE[1] + CH * 0.02
            bot = panelTop - 26 * s
            gap = 16 * s
            mid = top + (bot - top - gap) // 2
            return dict(panel=panel, area=area, theme="dark", align="right", k=k,
                        shots=[{"r": rect(CORE[0], top, CORE[2], mid), "key": sc.get("shot") or "block",
                                "motion": sc.get("motion"), "radius": 18 * s},
                               {"r": rect(CORE[0], mid + gap, CORE[2], bot),
                                "key": sc.get("shot2") or sc.get("shot") or "block",
                                "motion": "pan-r", "radius": 18 * s}])
        if comp == "stat-row":
            k = kfit(CW - 2 * pad, 0.80)
            ch = self.stack_h(sc, k, W) + 2 * pad + res
            panelTop = CORE[3] - ch
            panel = rect(0, panelTop, W, CORE[3] + 10 * s)
            area = rect(CORE[0] + pad, panelTop + pad, CORE[2] - pad, CORE[3] - pad - res)
            return dict(panel=panel, area=area, theme="dark", align="right", k=k,
                        shots=[full(sc.get("shot"), sc.get("motion"))])
        raise SystemExit(f"تركيبة غير معروفة: {comp}")

    # ---------- الرسم ----------
    def shot(self, canvas, r, key, radius=0):
        x0, y0, x1, y1 = r
        w, h = x1 - x0, y1 - y0
        if w <= 0 or h <= 0:
            return
        sp = self.p["shots"].get(key) or {"src": None}
        src = sp.get("src")
        if not src:
            ImageDraw.Draw(canvas).rectangle([x0, y0, x1, y1], fill=self.C["mid"])
            return
        im = Image.open(Path(self.p["_photo_dir"]) / src).convert("RGB")
        sw, sh = im.size
        sc = max(w / sw, h / sh)
        nw, nh = int(round(sw * sc)), int(round(sh * sc))
        im = im.resize((nw, nh), Image.LANCZOS)
        fx, fy = sp.get("focal", [0.5, 0.5])
        ox = int(round((nw - w) * fx))
        oy = int(round((nh - h) * fy))
        im = im.crop((ox, oy, ox + w, oy + h))
        if radius:
            mask = Image.new("L", (w, h), 0)
            ImageDraw.Draw(mask).rounded_rectangle([0, 0, w - 1, h - 1], radius=int(radius), fill=255)
            canvas.paste(im, (x0, y0), mask)
        else:
            canvas.paste(im, (x0, y0))

    def text(self, d, sc, area, align, theme, k, W):
        T = self.p["_type"]
        s = self.p["_scale"]
        B = self.B
        ink = self.C["cream"] if theme == "dark" else self.C["green"]
        sub = self.C["kicker"] if theme == "dark" else self.C["mid"]
        at = lambda v: v * s * k
        xr = area[2] if align == "right" else (area[0] + area[2]) // 2
        anchor = "rs" if align == "right" else "ms"
        total = self.stack_h(sc, k, W)
        y = area[1] + max(0, (rh(area) - total) // 2)

        def line(txt, size, weight, color, lhmult, after, tag=None):
            nonlocal y
            f = B.font(size, weight)
            top, bot = B.lh(txt, size, weight)
            base = y + top
            d.text((xr, base), txt, font=f, fill=color, anchor=anchor,
                   direction="rtl", language="ar")
            if tag:
                self.marks[tag] = d.textbbox((xr, base), txt, font=f, anchor=anchor,
                                            direction="rtl", language="ar")
            y += size * lhmult + after

        if sc.get("kicker"):
            line(sc["kicker"], at(T["kicker"]), 700, sub, LH["kicker"], 26 * s * k)
        if sc.get("headline"):
            for ln in sc["headline"].split("\n"):
                line(ln, at(T["heroWord"]), 900, ink, LH["hero"], 20 * s * k, tag="headline")
        if sc.get("price"):
            line(str(sc["price"]["value"]), at(T["price"]), 900, ink, LH["price"], 0)
            line(sc["price"]["unit"], at(T["unit"]), 700, sub, LH["unit"], 10 * s * k)
        if sc.get("stats"):
            gap = 54 * s * k
            sizes = [(B.w(st["value"], at(T["price"] * 0.58), 900), B.w(st["label"], at(T["detail"]), 400))
                     for st in sc["stats"]]
            tot = sum(max(a, b) for a, b in sizes) + gap * (len(sizes) - 1)
            x = (area[0] + area[2]) // 2 + tot // 2
            for st, (wv, wl) in zip(sc["stats"], sizes):
                cw = max(wv, wl)
                cx = x - cw // 2
                d.text((cx, y), st["value"], font=B.font(at(T["price"] * 0.58), 900),
                       fill=ink, anchor="ms", direction="rtl", language="ar")
                yl = y + at(T["price"] * 0.58) * LH["stat"] + 8 * s * k
                d.text((cx, yl), st["label"], font=B.font(at(T["detail"]), 400),
                       fill=sub, anchor="ms", direction="rtl", language="ar")
                x -= cw + gap
            y += at(T["price"] * 0.58) * LH["stat"] + at(T["detail"]) * LH["stat"] + 18 * s * k
        if sc.get("detail"):
            line(sc["detail"], at(T["detail"]), 400, sub, LH["detail"], 10 * s * k)
        if sc.get("cta"):
            cta = self.p["cta"]
            f = B.font(at(T["cta"]), 900)
            tw = B.w(cta["label"], at(T["cta"]), 900)
            ph = at(T["cta"]) * LH["cta"]
            px, py = 44 * s * k, 20 * s * k
            bx1 = xr + (tw / 2 + px if align == "center" else 0)
            bx0 = bx1 - tw - 2 * px
            d.rounded_rectangle([bx0, y, bx1, y + ph + 2 * py], radius=12 * s,
                                fill=self.C["orange"])
            top, bot = B.lh(cta["label"], at(T["cta"]), 900)
            d.text(((bx0 + bx1) // 2, y + py + top), cta["label"], font=f, fill=self.C["green"],
                   anchor="ms", direction="rtl", language="ar")
            y += ph + 2 * py + 16 * s * k
            fp = B.font(at(T["phone"]), 700)
            adv = fp.getlength(cta["phone"], direction="ltr")
            bb = fp.getbbox(cta["phone"], anchor="ls", direction="ltr")
            off = adv - bb[2]
            ph_x = xr - off if align == "right" else xr + off
            d.text((ph_x, y + B.lh(cta["phone"], at(T["phone"]), 700)[0]), cta["phone"], font=fp,
                   fill=ink, anchor=anchor, direction="ltr")

    def render(self, size_spec):
        W, H = size_spec["w"], size_spec["h"]
        self.p["_scale"] = min(W, H) / 1080.0
        self.p["_safe"] = size_spec["safe"]
        self.p["_type"] = dict(self.p["type"])
        self.p["_type"].update(size_spec.get("type") or {})
        if "comp" in size_spec:
            sc = dict(self.p["content"])
            sc["comp"] = size_spec["comp"]
            for kk in ("shot", "shot2", "motion"):
                if size_spec.get(kk):
                    sc[kk] = size_spec[kk]
        else:
            sc = self.p["scenes"][size_spec["scene"]]
        b = self.build(sc, W, H)
        if size_spec.get("align"):
            b["align"] = size_spec["align"]
        canvas = Image.new("RGB", (W, H), self.C["green"])
        d = ImageDraw.Draw(canvas)
        for sh in b["shots"]:
            self.shot(canvas, sh["r"], sh["key"], sh.get("radius", 0))
        d = ImageDraw.Draw(canvas)
        p = b["panel"]
        fill = self.C["cream"] if b["theme"] == "light" else self.C["green"]
        rad = 26 * self.p["_scale"] if sc["comp"] == "hero-card" else 0
        if rad:
            d.rounded_rectangle(p, radius=int(rad), fill=fill)
        else:
            d.rectangle(p, fill=fill)
        self.text(d, sc, b["area"], b["align"], b["theme"], b["k"], W)
        # البادج
        disc = self.p["brand"]["disclaimer"]
        ds = self.p["_type"]["disc"] * self.p["_scale"]
        col = self.C["green"] if b["theme"] == "light" else self.C["cream"]
        f = self.B.font(ds, 700)
        side = self.p["_safe"]["side"]
        if b["align"] == "right":
            dx, da = max(side, p[0] + PAD * self.p["_scale"]), "ls"
        else:
            dx, da = (p[0] + p[2]) // 2, "ms"
        d.text((dx, p[3] - 40 * self.p["_scale"]), disc, font=f, fill=col, anchor=da,
               direction="rtl", language="ar")
        self.marks["disc"] = d.textbbox((dx, p[3] - 40 * self.p["_scale"]), disc, font=f,
                                        anchor=da, direction="rtl", language="ar")
        return canvas, b


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("params")
    ap.add_argument("--out", default="out-stills")
    ap.add_argument("--fonts-dir", default="assets/fonts")
    ap.add_argument("--photo-dir", default="assets")
    ap.add_argument("--only", default=None)
    a = ap.parse_args()
    p = json.loads(Path(a.params).read_text(encoding="utf-8"))
    p["_fonts_dir"] = a.fonts_dir
    p["_photo_dir"] = a.photo_dir
    st = Stills(p)
    out = Path(a.out)
    out.mkdir(exist_ok=True)
    rep = []
    for sp in p["stills"]:
        if a.only and sp["id"] != a.only:
            continue
        im, b = st.render(sp)
        f = out / f"{p['name']}-{sp['id']}.png"
        im.save(f)
        rep.append({"id": sp["id"], "file": str(f), "comp": sp.get("comp") or p["scenes"][sp["scene"]]["comp"],
                    "k": b["k"], "panel": b["panel"], "area": b["area"]})
        print("✔", f)
    (out / "summary.json").write_text(json.dumps(rep, ensure_ascii=False, indent=2), encoding="utf-8")


if __name__ == "__main__":
    main()
