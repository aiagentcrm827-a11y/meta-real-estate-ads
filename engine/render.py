#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
محرك توليد إعلانات ميتا العقارية — قالب JSON واحد يطلّع كل المقاسات.

الاستخدام:
    python3 engine/render.py engine/templates/okardia.json
    python3 engine/render.py engine/templates/okardia.json --formats 1x1 9x16 --out out/
    python3 engine/render.py engine/templates/okardia.json --photo /path/photo.jpg

المخرجات: PNG لكل مقاس + PDF مجمّع + summary.json فيه أحجام الخطوط والتحذيرات.

القواعد اللي المحرك بيفرضها من القالب نفسه (مش من الكود):
  - نظام الخطوط بالدور من design.json: headline = Cairo Black، والباقي أوزان Cairo.
  - الهوامش الآمنة، وأقل حجم نص مسموح، والتباين — كلها في خصائص "rules" جوه الـJSON.
"""

import argparse
import json
import os
import re
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont, features

if not features.check("raqm"):
    sys.exit("PIL مش مبني بـ libraqm — تشكيل العربي مش هيشتغل. المحرك مش هيطلّع نص سليم.")

AR_RE = re.compile(r"[\u0600-\u06FF\u0750-\u077F\u08A0-\u08FF\uFB50-\uFDFF\uFE70-\uFEFF]")
LAT_RE = re.compile(r"[A-Za-z]")
NUM_RE = re.compile(r"[0-9\u0660-\u0669\u06F0-\u06F9%\u00B2\u00B3\u2013\u2014/+×÷=.,:•·\-]")

MEASURE = ImageDraw.Draw(Image.new("RGB", (4, 4)))


# ----------------------------------------------------------------------------- الألوان
def hex_rgb(v, default=(0, 0, 0)):
    if not v:
        return default
    v = v.strip().lstrip("#")
    if len(v) == 3:
        v = "".join(c * 2 for c in v)
    if len(v) != 6:
        return default
    return tuple(int(v[i:i + 2], 16) for i in (0, 2, 4))


def luminance(rgb):
    def ch(c):
        c = c / 255.0
        return c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4
    r, g, b = rgb
    return 0.2126 * ch(r) + 0.7152 * ch(g) + 0.0722 * ch(b)


def contrast(a, b):
    la, lb = luminance(a), luminance(b)
    hi, lo = max(la, lb), min(la, lb)
    return round((hi + 0.05) / (lo + 0.05), 2)


# ----------------------------------------------------------------------------- الخطوط
class FontBook:
    """يحوّل أدوار الخطوط (headline/detail/numbers) لملفات حقيقية + كاش للمقاسات."""

    def __init__(self, spec, fonts_dir):
        self.dir = Path(fonts_dir)
        self.spec = spec or {}
        self._cache = {}
        self.warnings = []
        self._seen = set()

    def path_for(self, role):
        entry = self.spec.get(role) or {}
        cand = entry.get("file")
        if cand:
            p = Path(cand)
            if not p.is_absolute():
                p = self.dir / p
            if p.exists():
                return p
        fb = entry.get("fallback")
        if fb:
            p = Path(fb)
            if not p.is_absolute():
                p = self.dir / p
            if p.exists():
                msg = (f"خط الدور «{role}» مش موجود ({cand}) — استُخدم البديل {fb}. "
                       f"ده مش النظام المعتمد، لازم ملف الخط الأصلي.")
                if msg not in self._seen:
                    self._seen.add(msg)
                    self.warnings.append(msg)
                return p
        raise SystemExit(f"مفيش ملف خط للدور «{role}» ولا بديل موجود في {self.dir}")

    def font(self, role, size):
        size = max(6, int(round(size)))
        key = (role, size)
        if key in self._cache:
            return self._cache[key]
        entry = self.spec.get(role) or {}
        f = ImageFont.truetype(str(self.path_for(role)), size)
        var = entry.get("variation")
        if var:
            try:
                f.set_variation_by_name(var)
            except Exception:
                self.warnings.append(f"الخط {role} مفيهوش المحور «{var}».")
        self._cache[key] = f
        return f


# ----------------------------------------------------------------------------- النص المختلط
def classify(token, role, num_role="numbers"):
    """دور الخط لكل كلمة: رقم/رمز = numbers، لاتيني = detail، عربي = دور السطر."""
    if not token.strip():
        return role
    if LAT_RE.search(token) and not AR_RE.search(token):
        return "latin"
    if NUM_RE.search(token):
        return num_role
    return role


def tokens(text):
    return [t for t in text.split(" ") if t]


class Shaper:
    def __init__(self, book, template):
        self.book = book
        self.t = template
        self.num_role = "numbers"
        self.scales = {k: float((v or {}).get("scale", 1.0))
                       for k, v in (template.get("fonts") or {}).items()}

    def runs(self, text, role, size):
        """يقطّع السطر لوحدات، كل وحدة بخطها وحجمها. الكلمات اللاتينية المتتالية
        بتتجمّع في وحدة واحدة عشان ترتيبها مايتقلبش (CS Real Estate مش Estate Real CS)."""
        out = []
        for tok in tokens(text):
            r = classify(tok, role, self.num_role)
            sz = size * self.scales.get(r, 1.0)
            if r == "latin" and out and out[-1][1] == "latin" and out[-1][2] == sz:
                out[-1] = (out[-1][0] + " " + tok, "latin", sz, False)
                continue
            out.append((tok, r, sz, bool(AR_RE.search(tok))))
        return out

    def width(self, text, role, size, gap=None):
        rs = self.runs(text, role, size)
        if not rs:
            return 0
        g = gap if gap is not None else self._gap(size)
        w = sum(self._run_width(t, r, s, is_ar) for t, r, s, is_ar in rs)
        return w + g * (len(rs) - 1)

    def _gap(self, size):
        return max(4, int(size * 0.16))

    def _run_width(self, t, role, size, is_ar):
        f = self.book.font(role, size)
        if is_ar:
            return MEASURE.textlength(t, font=f, direction="rtl", language="ar")
        return MEASURE.textlength(t, font=f)

    def _run_bbox(self, t, role, size, is_ar):
        f = self.book.font(role, size)
        if is_ar:
            return MEASURE.textbbox((0, 0), t, font=f, anchor="rs", direction="rtl", language="ar")
        return MEASURE.textbbox((0, 0), t, font=f, anchor="rs")

    def measure_line(self, text, role, size):
        """(العرض، أعلى نقطة فوق السطر، أعمق نقطة تحت السطر) بالنسبة لخط الأساس."""
        rs = self.runs(text, role, size)
        if not rs:
            f = self.book.font(role, size)
            asc, desc = f.getmetrics()
            return 0, -asc, desc
        top, bot = 0, 0
        for t, r, s, is_ar in rs:
            b = self._run_bbox(t, r, s, is_ar)
            top = min(top, b[1])
            bot = max(bot, b[3])
        return self.width(text, role, size), top, bot

    def draw_line(self, d, x_right, baseline, text, role, size, color):
        rs = self.runs(text, role, size)
        g = self._gap(size)
        x = x_right
        for i, (t, r, s, is_ar) in enumerate(rs):
            f = self.book.font(r, s)
            if is_ar:
                d.text((x, baseline), t, font=f, fill=color, anchor="rs",
                       direction="rtl", language="ar")
                w = MEASURE.textlength(t, font=f, direction="rtl", language="ar")
            else:
                d.text((x, baseline), t, font=f, fill=color, anchor="rs")
                w = MEASURE.textlength(t, font=f)
            x -= w + (g if i < len(rs) - 1 else 0)
        return x


# ----------------------------------------------------------------------------- الرسم
class Renderer:
    def __init__(self, template, fmt, book, assets):
        self.t = template
        self.fmt = fmt
        self.book = book
        self.assets = assets
        self.shape = Shaper(book, template)
        c = template["colors"]
        self.C = {
            "base": hex_rgb(c.get("base"), (11, 31, 58)),
            "base2": hex_rgb(c.get("base2"), (18, 40, 70)),
            "secondary": hex_rgb(c.get("secondary"), (255, 255, 255)),
            "accent": hex_rgb(c.get("accent"), (242, 140, 40)),
            "muted": hex_rgb(c.get("muted"), (150, 162, 176)),
            "rule": hex_rgb(c.get("rule"), (58, 76, 96)),
        }
        self.W = int(fmt["w"])
        self.H = int(fmt["h"])
        self.warnings = []
        self.report = {"format": fmt["id"], "size": [self.W, self.H], "lines": []}

    # ---- الهوامش الآمنة
    def safe(self):
        r = dict(self.t["rules"])
        r.update(self.fmt.get("rules") or {})
        side = int(self.W * float(r.get("side_margin", 0.083)))
        top = int(self.H * float(r.get("safe_margin_top", 0.20)))
        bot = int(self.H * float(r.get("safe_margin_bottom", 0.20)))
        return side, top, self.W - side, self.H - bot

    def has_photo(self):
        p = self.assets.get("photo")
        return bool(p) and Path(p).exists()

    # ---- الصورة
    def photo_panel(self, canvas, box, radius=0):
        photo = self.assets.get("photo")
        x0, y0, x1, y1 = box
        w, h = x1 - x0, y1 - y0
        if not photo or not Path(photo).exists():
            return None
        im = Image.open(photo).convert("RGB")
        sw, sh = im.size
        sc = max(w / sw, h / sh)
        nw, nh = int(sw * sc + 0.5), int(sh * sc + 0.5)
        im = im.resize((nw, nh), Image.LANCZOS)
        fx = float(self.t.get("assets", {}).get("focus_x", 0.5))
        fy = float(self.t.get("assets", {}).get("focus_y", 0.42))
        im = im.crop((int((nw - w) * fx), int((nh - h) * fy),
                      int((nw - w) * fx) + w, int((nh - h) * fy) + h))
        if radius:
            mask = Image.new("L", (w, h), 0)
            ImageDraw.Draw(mask).rounded_rectangle([0, 0, w, h], radius=radius, fill=255)
            canvas.paste(im, (x0, y0), mask)
        else:
            canvas.paste(im, (x0, y0))
        return box

    def photo_slot(self, canvas, box, d):
        """مكان الصورة لما مفيش ملف: بانل صلب بإطار أكسنت + لافتة، مش صورة مزيفة."""
        x0, y0, x1, y1 = box
        d.rectangle([x0, y0, x1 - 1, y1 - 1], fill=self.C["base2"])
        spine = max(4, int(self.W * 0.005))
        d.rectangle([x0 - spine, 0, x0, self.H], fill=self.C["rule"])
        label = self.t["content"].get("photo_placeholder", "مكان صورة المشروع")
        size = int(self.W * 0.034)
        tw, tp, bt = self.shape.measure_line(label, "detail", size)
        if tw > (x1 - x0) * 0.8:
            size = int(size * (x1 - x0) * 0.8 / tw)
            tw, tp, bt = self.shape.measure_line(label, "detail", size)
        cx = (x0 + x1) // 2
        cy = (y0 + y1) // 2
        self.shape.draw_line(d, cx + tw // 2, cy - tp, label, "detail", size, self.C["muted"])
        self.warnings.append("مفيش صورة مشروع (assets/photo) — اتحط مكانها بانل فاضي.")

    # ---- حساب المساحة النصية حسب نوع التكوين
    def disc_height(self):
        """ارتفاع شريط الإفصاح بالبكسل — بيتحجز من مساحة النص قبل الرسم."""
        txt = (self.t.get("content") or {}).get("disclaimer")
        if not txt:
            return 0
        size = max(40 * (self.W / 1080.0), self.W * 0.037)
        _, tp, bt = self.shape.measure_line(txt, "detail", size)
        return int(bt - tp) + int(size * 0.4) * 2

    def composition(self):
        layout = self.fmt.get("layout", "stacked")
        side, top, right, bottom = self.safe()
        if layout == "split":
            # RTL: النص يمين والصورة شمال. ترتيب LTR بيقلب تسلسل القراءة العربي.
            pw = int(self.W * float(self.fmt.get("photo_share", 0.46)))
            avail = self.W - pw - int(self.W * 0.035) - side
            tw = self.grid_width(avail)
            text_box = (self.W - side - tw, top, self.W - side, bottom)
            photo_box = (0, 0, pw, self.H)
        elif layout == "stacked_bottom":
            share = float(self.fmt.get("photo_share", 0.48))
            ph_top = int(self.H * (1 - share))
            photo_box = (0, ph_top, self.W, self.H)
            disc = self.disc_height()
            tb_bottom = min(bottom, ph_top - int(self.H * 0.02))
            if disc:
                tb_bottom -= disc + int(self.H * 0.012)
            text_box = (side, top, self.W - side, tb_bottom)
        else:
            share = float(self.fmt.get("photo_share", 0.44))
            ph = int(self.H * share)
            photo_box = (0, 0, self.W, ph)
            text_box = (side, max(top, ph + int(self.H * 0.03)), right, bottom)
        return text_box, photo_box

    # ---- يرسم مجموعة بلوكات ويحسب ارتفاعها
    def grid_width(self, avail):
        r = self.t.get("rules", {})
        cols = int(r.get("grid_cols", 12))
        gut = float(r.get("grid_gutter", 24)) * (self.W / 1080.0)
        side = int(self.W * float(r.get("side_margin", 0.10)))
        work = self.W - 2 * side
        col = (work - (cols - 1) * gut) / cols
        best = 0.0
        for n in range(cols, 0, -1):
            w = n * col + (n - 1) * gut
            if w <= avail:
                best = w
                break
        return int(best) if best else int(avail)

    def block_height(self, blocks, width, s):
        total = 0
        for b in blocks:
            total += self.one_block(None, 0, 0, width, b, s, measure_only=True)[0]
        return total

    def one_block(self, d, x_right, y, width, b, s, measure_only=False):
        """يرجّع (الارتفاع، عرض أوسع سطر، تفاصيل)."""
        kind = b["type"]
        role = b.get("role", "detail")
        color = self.C.get(b.get("color", "secondary"), self.C["secondary"])
        size = float(b.get("size", 0.05)) * self.W * s
        self.shape.num_role = b.get("num_role") or "numbers"

        if kind == "spacer":
            # المقاس يقدر يقلّل المسافة (9:16 مساحته الآمنة أضيق)
            px = (b.get("px_formats") or {}).get(self.fmt["id"], b.get("px"))
            if px is not None:
                h = int(float(px) * (self.W / 1080.0) * s)
            else:
                h = int(float(b.get("size", 0.02)) * self.W * s)
            return h, 0, {"type": "spacer", "h": h}

        if kind == "rule":
            h = max(2, int(size))
            if not measure_only:
                d.rectangle([x_right - width, y, x_right, y + h],
                            fill=self.C.get(b.get("color", "rule"), self.C["rule"]))
            return h + int(h * 1.2), width, {"type": "rule"}

        if kind == "line":
            text = b.get("text") or self.t["content"].get(b["field"], "")
            w, tp, bt = self.shape.measure_line(text, role, size)
            while w > width and size > 10:
                size *= 0.98
                w, tp, bt = self.shape.measure_line(text, role, size)
            lead = int(size * float(b.get("leading", 0.42)))
            h = int(bt - tp) + lead
            if not measure_only:
                self.shape.draw_line(d, x_right, y - tp, text, role, size, color)
            if not measure_only:
                self.report["lines"].append(
                    {"field": b.get("field", ""), "px": round(size, 1), "role": role,
                     "chars": len(text)})
            return h, w, {"type": "line", "field": b.get("field", "")}

        if kind == "hero":
            num = b.get("text") or self.t["content"].get(b["field"], "")
            unit = ((b.get("unit_text_formats") or {}).get(self.fmt["id"])
                    or b.get("unit_text")
                    or self.t["content"].get(b.get("unit_field", ""), ""))
            nrole = b.get("num_role") or "numbers"
            nsize = size
            nw, ntp, nbt = self.shape.measure_line(num, nrole, nsize)
            # يصغّر الرقم لو أعرض من العمود
            while nw > width and nsize > 10:
                nsize *= 0.97
                nw, ntp, nbt = self.shape.measure_line(num, nrole, nsize)
            urole = b.get("unit_role", "detail")
            us = nsize * float(b.get("unit_scale", 0.30))
            inline = bool(b.get("unit_inline"))
            uw, utp, ubt = self.shape.measure_line(unit, urole, us) if unit else (0, 0, 0)
            ugap = int(nsize * float(b.get("unit_gap", 0.18)))
            if inline and unit:
                tot = nw + ugap + uw
                while tot > width and nsize > 10:
                    nsize *= 0.97
                    nw, ntp, nbt = self.shape.measure_line(num, nrole, nsize)
                    us = nsize * float(b.get("unit_scale", 0.30))
                    uw, utp, ubt = self.shape.measure_line(unit, urole, us)
                    tot = nw + ugap + uw
                h = int(max(nbt - ntp, ubt - utp))
                if not measure_only:
                    # الرقم على حرف بداية القراءة (يمين) والوحدة على شماله:
                    # «150 متر مربع» — مش العكس.
                    nx = self.shape.draw_line(d, x_right, y - ntp, num, nrole, nsize, color)
                    self.shape.draw_line(d, nx - ugap, y - utp, unit, urole, us,
                                         self.C.get(b.get("unit_color", "accent"), self.C["accent"]))
            else:
                h = int((nbt - ntp) + (ubt - utp) + us * 0.35)
                if not measure_only:
                    self.shape.draw_line(d, x_right, y - ntp, num, nrole, nsize, color)
                    if unit:
                        uy = y + int(nbt - ntp) + int(us * 0.35)
                        self.shape.draw_line(d, x_right, uy - utp, unit, urole, us,
                                             self.C.get(b.get("unit_color", "accent"), self.C["accent"]))
            if not measure_only:
                self.report["lines"].append(
                    {"field": b.get("field", ""), "px": round(nsize, 1), "role": nrole,
                     "chars": len(num)})
                if unit:
                    self.report["lines"].append(
                        {"field": b.get("unit_field", ""), "px": round(us, 1), "role": urole,
                         "chars": len(unit)})
            return h, max(nw, uw), {"type": "hero", "num_px": round(nsize, 1)}

        if kind == "row":
            fields = b.get("fields") or []
            texts = [self.t["content"].get(f, "") for f in fields]
            texts = [t for t in texts if t]
            if not texts:
                return 0, 0, {"type": "row", "fields": fields, "empty": True}
            # مقاس ضيق (9:16): الحقول تترتب سطر ورا سطر بدل صف واحد طويل
            stacked = self.fmt["id"] in (b.get("stack_formats") or [])
            gap = int(size * float(b.get("dot_gap", 0.30)))
            dot_r = max(3, int(size * 0.055))

            def _wid(sz):
                if stacked:
                    return max((self.shape.width(t, role, sz) for t in texts), default=0)
                return sum(self.shape.width(t, role, sz) for t in texts) + \
                    (len(texts) - 1) * (2 * dot_r + 2 * gap)

            wid = _wid(size)
            while wid > width and size > 10:
                size *= 0.97
                wid = _wid(size)
            lead = int(size * float(b.get("leading", 0.42)))
            tops, bots = [], []
            for t in texts:
                _, tp, bt = self.shape.measure_line(t, role, size)
                tops.append(tp)
                bots.append(bt)
            tp, bt = min(tops), max(bots)
            line_h = int(bt - tp)
            if stacked:
                h = len(texts) * (line_h + lead)
                if not measure_only:
                    yline = y
                    for t in texts:
                        self.shape.draw_line(d, x_right, yline - tp, t, role, size, color)
                        yline += line_h + lead
            else:
                h = line_h + lead
                if not measure_only:
                    x = x_right
                    baseline = y - tp
                    for i, t in enumerate(texts):
                        x = self.shape.draw_line(d, x, baseline, t, role, size, color)
                        if i < len(texts) - 1:
                            cx = x - gap - dot_r
                            cy = baseline - int(size * 0.30)
                            d.ellipse([cx - dot_r, cy - dot_r, cx + dot_r, cy + dot_r], fill=color)
                            x = cx - dot_r - gap
            if not measure_only:
                for f, t in zip(fields, texts):
                    self.report["lines"].append(
                        {"field": f, "px": round(size, 1), "role": role, "chars": len(t)})
            return h, wid, {"type": "row", "fields": fields, "stacked": stacked}

        if kind == "cta":
            text = b.get("text") or self.t["content"].get(b["field"], "")
            pad_x = int(size * float(b.get("pad_x", 1.5)))
            # يصغّر نص الزر لحد ما يدخل في عرض العمود مع الحشو
            while True:
                _tw = self.shape.width(text, role, size)
                if _tw + pad_x * 2 <= width or size <= 10:
                    break
                size *= 0.98
                pad_x = int(size * float(b.get("pad_x", 1.5)))
            pad_y = int(size * float(b.get("pad_y", 0.62)))
            tw, tp, bt = self.shape.measure_line(text, role, size)
            bw = min(width, tw + pad_x * 2)
            bh = int(bt - tp) + pad_y * 2
            if not measure_only:
                x0 = x_right - bw
                rad = b.get("radius_px")
                rad = int(float(rad) * (self.W / 1080.0) * s) if rad is not None else int(bh * 0.28)
                d.rounded_rectangle([x0, y, x_right, y + bh], radius=rad,
                                    fill=self.C.get(b.get("bg", "accent"), self.C["accent"]))
                tc = self.C.get(b.get("fg", "base"), self.C["base"])
                self.shape.draw_line(d, x_right - (bw - tw) // 2, y + pad_y - tp, text, role, size, tc)
            if not measure_only:
                self.report["lines"].append(
                    {"field": b.get("field", "cta"), "px": round(size, 1), "role": role,
                     "chars": len(text)})
            return bh, bw, {"type": "cta", "w": bw, "h": bh}

        raise SystemExit(f"نوع بلوك مش معروف: {kind}")

    # ---- اللوجو: نسبة واحدة، بسقف عرض + سقف ارتفاع + حد أدنى
    def min_scale(self):
        """أصغر تصبير مسموح: أي بلوك ما ينزلش تحت الحد الأدنى لحجم الخط."""
        r = self.t.get("rules", {})
        min_px = float(r.get("min_font_px", 40))
        headline_px = float(r.get("headline_min_px", 90))
        cta_px = float(r.get("cta_min_px", 45))
        fid = self.fmt["id"]
        need = 0.0
        for b in (self.t.get("layout", {}).get("top", [])
                  + self.t.get("layout", {}).get("bottom", [])):
            if fid in (b.get("skip_formats") or []):
                continue
            kind = b.get("type")
            if kind == "line":
                floor = headline_px if b.get("primary") else min_px
                size = float(b.get("size", 0.05))
            elif kind == "cta":
                floor = cta_px
                size = float(b.get("size", 0.045))
            else:
                continue
            if size > 0:
                need = max(need, floor / (size * self.W))
        return need * 1.02

    def logo_limits(self):
        a = self.t.get("assets", {})
        return (max(1, int(self.W * float(a.get("logo_width", 0.16)))),
                max(1, int(self.H * float(a.get("logo_max_height", 0.12)))),
                max(1, int(min(self.W, self.H) * float(a.get("logo_min", 0.06)))))

    def _logo_scaled(self, lg, max_w, max_h):
        scale = min(max_w / lg.width, max_h / lg.height)
        lw = max(1, int(lg.width * scale))
        lh = max(1, int(lg.height * scale))
        return lg.resize((lw, lh), Image.LANCZOS), lh

    @staticmethod
    def _rects_intersect(a, b):
        """تقاطع مستطيلين بصيغة (x, y, العرض, الارتفاع)."""
        return (a[0] < b[0] + b[2] and a[0] + a[2] > b[0]
                and a[1] < b[1] + b[3] and a[1] + a[3] > b[1])

    def logo_box(self):
        """مكان واحد ثابت للوجو في كل القوالب والفورمات: أعلى عمود النص، على
        حرف بداية القراءة (يمين في RTL). الحجم من الأصول بس — مش من المساحة
        الفاضية — فمش بيتغيّر من قالب لقالب، ومش بيتحرك بعد التوزيع.

        بيرجع (img, (x, y, w, h)) أو (None, None) لو مفيش لوجو.
        """
        path = self.assets.get("logo")
        if not path or not Path(path).exists():
            return None, None
        lg = Image.open(path).convert("RGBA")
        max_w, max_h, min_px = self.logo_limits()
        img, _ = self._logo_scaled(lg, max_w, max_h)
        if min(img.width, img.height) < min_px:
            self.warnings.append(
                f"اللوجو {img.width}x{img.height} أصغر من الحد الأدنى {min_px}px")
        L, T, Rt, B = self.safe()
        return img, (L, T, img.width, img.height)

    def disclaimer_rect(self):
        """مستطيل شريط «تصور فني» من غير رسم (نفس حساب draw_disclaimer)."""
        if not self.t.get("content", {}).get("disclaimer"):
            return None
        txt = self.t["content"]["disclaimer"]
        size = max(40 * (self.W / 1080.0), self.W * 0.037)
        tw, tp, bt = self.shape.measure_line(txt, "detail", size)
        pad = int(size * 0.4)
        strip_h = int(bt - tp) + pad * 2
        box = self.composition()[1]
        if not box:
            return None
        x0, y0, x1, y1 = box
        if self.fmt.get("layout") == "stacked_bottom":
            side = int(self.W * float(self.t["rules"].get("side_margin", 0.10)))
            sx1 = self.W - side
            sy1 = y0 - int(self.H * 0.012)
            sy0 = sy1 - strip_h
        else:
            _, _, _, sbottom = self.safe()
            sx1 = x1 - int(self.W * 0.02)
            sy1 = min(y1 - int(self.H * 0.02), sbottom)
            sy0 = max(0, sy1 - strip_h)
        sx0 = sx1 - tw - pad * 2
        return (sx0, sy0, sx1, sy1)

    def _place_cta(self, block, s, width, rects, ty0, ty1, photo_box):
        """مكان الـCTA بعد ما خرج من عمود النص.

        • split: على الصورة، فوق شريط «تصور فني».
        • stacked: لو التصميم حدد مسافة للزر (px / px_formats) بيقف تحتها
          مباشرة، والنص بيتزحزح لفوق في المساحة الفاضية لو محتاج — من غير
          تصغير خط ولا زر. لو التصميم ماحدّدش، السلوك القديم زي ما هو.
        """
        L, T, Rt, B = self.safe()
        h_c, _w, _ = self.one_block(None, 0, 0, width, block, s, measure_only=True)
        gap = int(self.H * 0.015)
        dis = self.disclaimer_rect()
        if self.fmt.get("layout") == "split" and photo_box:
            margin = int(self.W * 0.03)
            right = photo_box[2] - margin
            w_c = max(int(self.W * 0.18), right - L)
            limit = min(B, photo_box[3])
            if dis is not None:
                limit = min(limit, dis[1] - gap)
            y_c = limit - h_c - margin
            if y_c < T:
                y_c = T
            return (right, y_c, w_c)
        px = (block.get("px_formats") or {}).get(self.fmt["id"], block.get("px"))
        if px is not None:
            cta_gap = int(float(px) * (self.W / 1080.0) * s)
            limit = dis[1] - gap if dis is not None else ty1
            if photo_box:
                limit = min(limit, photo_box[1] - int(self.H * 0.01))
            drawn = [r for r in rects if r[3] > 0]
            text_bottom = max((r[1] + r[2] for r in drawn), default=ty0)
            need = cta_gap + h_c
            room = limit - text_bottom
            if room < need and rects:
                shift = min(need - room, min(r[1] for r in rects) - ty0)
                if shift > 0:
                    for i, r in enumerate(rects):
                        rects[i] = (r[0], r[1] - shift, r[2], r[3])
                    text_bottom -= shift
            y_c = text_bottom + cta_gap
            if y_c + h_c > limit:
                y_c = limit - h_c
            return (Rt, max(ty0, y_c), width)
        if photo_box:
            limit = photo_box[1] - int(self.H * 0.01)
            if dis is not None:
                limit = min(limit, dis[1] - gap)
            y_c = limit - h_c
            if y_c >= ty1:
                return (Rt, y_c, width)
        return (Rt, max(T, ty1 - h_c), width)

    # ---- التكوين الكامل
    def _place(self, top_blocks, bottom_blocks, width, s, ty0, avail, fid, group_gap,
               photo_box=None, ty1=None):
        """يحسب مكان كل بلوك من غير رسم. بيرجّع (rects, cta_block, total).

        اللي بيتنازل عند الضيق: المسافة (spacer) الأول، وبعدها الـCTA بيتنقل.
        النص واللوجو ما بيتغيّروش.
        """
        top_blocks = [dict(b) for b in top_blocks]
        bottom_blocks = [dict(b) for b in bottom_blocks]
        th = self.block_height(top_blocks, width, s)
        bh = self.block_height(bottom_blocks, width, s)
        total = th + bh + group_gap
        cta_block = None
        guard = 0
        unit = (self.W / 1080.0) * s
        while total > avail and bottom_blocks and guard < 8:
            guard += 1
            last = bottom_blocks[-1]
            if last.get("type") == "spacer":
                over = total - avail
                px = (last.get("px_formats") or {}).get(fid, last.get("px"))
                if px is None:
                    px = float(last.get("size", 0.02)) * self.W * s / unit
                new_px = float(px) - over / unit
                if new_px <= 0.5:
                    bottom_blocks.pop()
                else:
                    sp = dict(last)
                    sp["px"] = round(new_px, 2)
                    bottom_blocks[-1] = sp
            elif last.get("type") == "cta" and cta_block is None:
                cta_block = bottom_blocks.pop()
            else:
                break
            bh = self.block_height(bottom_blocks, width, s)
            total = th + bh + group_gap
        y = ty0 + max(0, (avail - total) // 2)
        rects = []
        for b in top_blocks:
            h, w, _ = self.one_block(None, 0, 0, width, b, s, measure_only=True)
            rects.append((b, y, h, w))
            y += h
        y += group_gap
        for b in bottom_blocks:
            h, w, _ = self.one_block(None, 0, 0, width, b, s, measure_only=True)
            rects.append((b, y, h, w))
            y += h
        cta_rect = None
        if cta_block is not None:
            cta_rect = self._place_cta(cta_block, s, width, rects, ty0, ty1, photo_box)
            self.report["cta_moved"] = True
        return rects, cta_block, cta_rect, total

    def _hits_logo(self, rects, tx1, logo_box):
        for (_b, y, h, w) in rects:
            rect = (tx1 - max(w, 0), y, max(w, 0), h)
            if self._rects_intersect(rect, logo_box):
                return True
        return False

    def render(self):
        text_box, photo_box = self.composition()
        tx0, ty0, tx1, ty1 = text_box
        width = tx1 - tx0
        fid = self.fmt["id"]
        keep = lambda bs: [b for b in bs if fid not in (b.get("skip_formats") or [])]
        top_blocks = keep(self.t.get("layout", {}).get("top", []))
        bottom_blocks = keep(self.t.get("layout", {}).get("bottom", []))

        # 0) اللوجو أول حاجة: مكانه وحجمه ثابتين في كل القوالب والفورمات
        logo_img, logo_box = self.logo_box()
        logo_gap = int(self.H * 0.01) if logo_box else 0
        reserve = (logo_box[3] + logo_gap) if logo_box else 0

        # 1) الحجم الأصلي للنص: أكبر تصبير يدخل المساحة الآمنة (من غير تصغير
        #    عشان اللوجو). اللوجو مش بيغيّر حجم النص خلاص.
        s = float((self.fmt.get("rules") or {}).get("size_max")
                  or self.t["rules"].get("size_max", 1.0))
        while s > 0.45:
            th = self.block_height(top_blocks, width, s)
            bh = self.block_height(bottom_blocks, width, s)
            if th + bh + int(self.H * 0.02) <= ty1 - ty0:
                break
            s -= 0.02
        else:
            self.warnings.append("النص مش داخل في المساحة الآمنة حتى بأصغر تكبير — قلّل سطور أو صغّر المقاسات.")

        # 2) التوزيع: بندوّر الأول من غير حجز. لو النص لمس مكان اللوجو، بنحجز
        #    مساحته من الأول ونعيد التوزيع. اللوجو نفسه ما بيتحركش.
        group_gap = int(48 * (self.W / 1080.0) * s)
        rects, cta_block, cta_rect, total = self._place(
            top_blocks, bottom_blocks, width, s, ty0, ty1 - ty0, fid, group_gap,
            photo_box, ty1)
        if logo_box and self._hits_logo(rects, tx1, logo_box):
            rects, cta_block, cta_rect, total = self._place(
                top_blocks, bottom_blocks, width, s, ty0 + reserve,
                (ty1 - ty0) - reserve, fid, group_gap, photo_box, ty1)

        canvas = Image.new("RGB", (self.W, self.H), self.C["base"])
        d = ImageDraw.Draw(canvas)

        if photo_box:
            radius = int(self.fmt.get("photo_radius", 0)) if self.fmt.get("layout") == "split" else 0
            if not self.has_photo():
                self.photo_slot(canvas, photo_box, d)
            if self.photo_panel(canvas, photo_box, radius):
                if self.fmt.get("layout") == "split":
                    spine = max(4, int(self.W * 0.005))
                    d.rectangle([photo_box[2], 0, photo_box[2] + spine, self.H],
                                fill=self.C["accent"] if self.t.get("assets", {}).get("spine") == "accent"
                                else self.C["rule"])

        for (b, y, _h, _w) in rects:
            self.one_block(d, tx1, y, width, b, s)

        if photo_box and self.t.get("content", {}).get("disclaimer"):
            self.draw_disclaimer(canvas, photo_box, d)

        if cta_block is not None and cta_rect is not None:
            self.one_block(d, cta_rect[0], cta_rect[1], cta_rect[2], cta_block, s)
        if logo_img is not None:
            canvas.paste(logo_img, (logo_box[0], logo_box[1]), logo_img)

        self.check_sizes(s)
        return canvas

    def draw_disclaimer(self, canvas, box, d):
        txt = self.t["content"]["disclaimer"]
        size = max(40 * (self.W / 1080.0), self.W * 0.037)
        self.shape.num_role = "numbers"
        tw, tp, bt = self.shape.measure_line(txt, "detail", size)
        pad = int(size * 0.4)
        rect = self.disclaimer_rect()
        if rect is None:
            return
        sx0, sy0, sx1, sy1 = rect
        self._disclaimer_box = rect
        d.rectangle([sx0, sy0, sx1, sy1], fill=self.C["base"])
        self.shape.draw_line(d, sx1 - pad, sy0 + pad - tp, txt, "detail", size, self.C["secondary"])
        self.report["lines"].append({"field": "disclaimer", "px": round(size, 1),
                                     "role": "detail", "chars": len(txt)})

    def check_sizes(self, s):
        r = self.t["rules"]
        min_px = float(r.get("min_font_px", 40))
        floors = {"headline": float(r.get("headline_min_px", 90)),
                  "cta": float(r.get("cta_min_px", 45))}
        for ln in self.report["lines"]:
            if ln["px"] < min_px:
                self.warnings.append(
                    f"«{ln['field']}» {ln['px']}px أصغر من الحد الأدنى {int(min_px)}px")
        fid = self.fmt["id"]
        for b in (self.t.get("layout", {}).get("top", []) + self.t.get("layout", {}).get("bottom", [])):
            if fid in (b.get("skip_formats") or []):
                continue
            if b.get("type") == "line" and b.get("primary"):
                px = float(b.get("size", 0.05)) * self.W * s
                if px < floors["headline"]:
                    self.warnings.append(
                        f"العنوان {round(px)}px أصغر من {int(floors['headline'])}px المطلوبة")
            if b.get("type") == "cta":
                px = float(b.get("size", 0.045)) * self.W * s
                if px < floors["cta"]:
                    self.warnings.append(
                        f"الـCTA {round(px)}px أصغر من {int(floors['cta'])}px المطلوبة")
        self.report["scale"] = round(s, 3)

    def contrast_report(self):
        pairs = {
            "secondary/base": (self.C["secondary"], self.C["base"]),
            "accent/base": (self.C["accent"], self.C["base"]),
            "muted/base": (self.C["muted"], self.C["base"]),
            "base/accent(CTA)": (self.C["base"], self.C["accent"]),
        }
        return {k: contrast(a, b) for k, (a, b) in pairs.items()}


# ----------------------------------------------------------------------------- main
def main():
    ap = argparse.ArgumentParser(description="مولّد إعلانات المقاسات من قالب JSON")
    ap.add_argument("template")
    ap.add_argument("--out", default="out")
    ap.add_argument("--formats", nargs="*", default=None, help="ids من formats (افتراضي: الكل)")
    ap.add_argument("--photo", default=None, help="override لمسار الصورة")
    ap.add_argument("--logo", default=None)
    ap.add_argument("--fonts-dir", default=None)
    ap.add_argument("--pdf", default=None, help="اسم ملف PDF المجمّع")
    args = ap.parse_args()

    tpl_path = Path(args.template).resolve()
    tpl = json.loads(tpl_path.read_text(encoding="utf-8"))
    base = tpl_path.parent.parent  # engine/

    fonts_dir = args.fonts_dir or tpl.get("fonts_dir") or (base / "assets" / "fonts")
    fonts_dir = Path(fonts_dir)
    if not fonts_dir.is_absolute():
        fonts_dir = (base / fonts_dir).resolve()
    assets = dict(tpl.get("assets") or {})
    for k, v in list(assets.items()):
        if isinstance(v, str) and v and not Path(v).is_absolute():
            assets[k] = str(base / v)
    if args.photo:
        assets["photo"] = args.photo
    if args.logo:
        assets["logo"] = args.logo

    book = FontBook(tpl.get("fonts"), fonts_dir)
    out_dir = Path(args.out)
    out_dir.mkdir(parents=True, exist_ok=True)

    wanted = args.formats or [f["id"] for f in tpl["formats"]]
    images, summary = [], {"template": tpl.get("template", {}).get("name"), "formats": [],
                           "warnings": [], "fonts": {k: str(v.get("file")) for k, v in
                                                     (tpl.get("fonts") or {}).items()},
                           "photo": bool(assets.get("photo") and Path(assets["photo"]).exists())}
    for fmt in tpl["formats"]:
        if fmt["id"] not in wanted:
            continue
        r = Renderer(tpl, fmt, book, assets)
        img = r.render()
        name = f"{tpl.get('template', {}).get('name', 'ad')}-{fmt['id']}.png"
        path = out_dir / name
        img.save(path, optimize=True)
        images.append(img)
        r.report["warnings"] = r.warnings
        r.report["contrast"] = r.contrast_report()
        summary["formats"].append(r.report)
        summary["warnings"] += [f"{fmt['id']}: {w}" for w in r.warnings]
        print(f"✔ {path}  {img.size[0]}×{img.size[1]}  scale={r.report['scale']}")

    summary["warnings"] += book.warnings
    if images:
        pdf_name = args.pdf or f"{tpl.get('template', {}).get('name', 'ad')}-all-formats.pdf"
        pdf_path = out_dir / pdf_name
        images[0].save(pdf_path, save_all=True, append_images=images[1:], resolution=150.0)
        print(f"✔ {pdf_path}  ({len(images)} صفحات)")
        summary["pdf"] = str(pdf_path)

    (out_dir / "summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2),
                                         encoding="utf-8")
    if summary["warnings"]:
        print("\nتحذيرات:")
        for w in summary["warnings"]:
            print("  ⚠", w)
    print(f"\nالملخص: {out_dir / 'summary.json'}")


if __name__ == "__main__":
    main()
