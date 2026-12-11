#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
sizes.py — باتش المقاسات: تركيبة واحدة تطلع كل مقاسات ميتا بإعادة تخطيط حقيقية.

الاستخدام:
    python3 engine/sizes.py engine/templates/sizes-batch.json --out out-sizes

كل حاجة في ملف البارامترات: المحتوى، الألوان، أحجام النص المقفولة، مساحات الأمان
لكل مقاس، وتخطيط كل مقاس (مكان الصورة، الباندات الصلبة، صندوق النص، المحاذاة).
الصورة بتتقص حول نقطة تركيز محسوبة لكل نسبة أبعاد (تحليل حواف)، مش قص أوسط.

المخرجات: PNG لكل مقاس + summary.json فيه المساحات الآمنة والقياسات الفعلية
وأقل مسافة بين أي نص وحدود المنطقة الآمنة.
"""

import argparse
import json
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter

sys.path.insert(0, str(Path(__file__).resolve().parent))
from render import FontBook, Shaper, hex_rgb, contrast  # noqa: E402


# ------------------------------------------------------------------ نقطة التركيز
def _edge_map(im, width=120):
    """خريطة أهمية: تفاصيل (high-pass) × ميل للمباني (لمعة عالية وتشبع واطي).
    الشجر والسما ليهم تفاصيل كتير بس مش موضوع الإعلان، فبيتقفلوا هنا."""
    from PIL import ImageChops, ImageFilter
    g = im.convert("RGB").resize((width, max(1, int(width * im.height / im.width))))
    gray = g.convert("L")
    blur = gray.filter(ImageFilter.BoxBlur(3))
    detail = ImageChops.difference(gray, blur)
    detail = detail.point(lambda x: min(255, x * 3))
    hsv = g.convert("HSV")
    sat = hsv.split()[1]
    val = hsv.split()[2]
    struct = ImageChops.multiply(val, ImageChops.invert(sat))          # V*(1-S)
    w = struct.point(lambda x: int(0.25 * 255 + 0.75 * x))              # 0.25..1.0
    out = ImageChops.multiply(detail, w)
    return out, out.width, out.height


def _integral(px, w, h):
    """جدول مجموع تراكمي عشان نحسب متوسط الطاقة في أي مستطيل بسرعة."""
    tab = [[0.0] * (w + 1) for _ in range(h + 1)]
    for y in range(h):
        row = 0.0
        for x in range(w):
            row += px[x, y]
            tab[y + 1][x + 1] = tab[y][x + 1] + row
    return tab


def _box_mean(tab, x0, y0, x1, y1):
    x0, y0 = max(0, x0), max(0, y0)
    area = max(1, (x1 - x0) * (y1 - y0))
    s = tab[y1][x1] - tab[y0][x1] - tab[y1][x0] + tab[y0][x0]
    return s / area


def focal_point(im, target_w, target_h, visible=None, zoom=1.0, bias=0.10):
    """بيرجّع (fx, fy) بين 0 و1: النقطة اللي القص حولها بيحافظ على أكبر قدر من التفاصيل.
    bias بيميل ناحية المنتصف لو الطاقه متقاربة."""
    e, w, h = _edge_map(im)
    px = e.load()
    tab = _integral(px, w, h)
    sw, sh = im.size
    sc = max(target_w / sw, target_h / sh) * zoom
    win_w = min(w, max(1, int(round(target_w / sc / sw * w))))
    win_h = min(h, max(1, int(round(target_h / sc / sh * h))))
    if not visible:
        visible = [(0, 0, target_w, target_h)]
    best, best_score = (0.5, 0.5), -1e18
    steps = 12
    for i in range(steps + 1):
        fx = i / steps
        for j in range(steps + 1):
            fy = j / steps
            x0 = int((w - win_w) * fx)
            y0 = int((h - win_h) * fy)
            tot, area = 0.0, 0.0
            for (vx0, vy0, vx1, vy1) in visible:
                mx0 = x0 + int(vx0 / target_w * win_w)
                mx1 = x0 + int(vx1 / target_w * win_w)
                my0 = y0 + int(vy0 / target_h * win_h)
                my1 = y0 + int(vy1 / target_h * win_h)
                mx0, my0 = max(0, mx0), max(0, my0)
                mx1, my1 = min(w, mx1), min(h, my1)
                if mx1 <= mx0 or my1 <= my0:
                    continue
                a = (mx1 - mx0) * (my1 - my0)
                tot += _box_mean(tab, mx0, my0, mx1, my1) * a
                area += a
            score = tot / area if area else 0
            # ميل خفيف للمنتصف عشان ما نروحش على حرف الصورة من غير سبب
            score -= bias * (((fx - 0.5) ** 2 + (fy - 0.5) ** 2) ** 0.5) * _box_mean(tab, 0, 0, w, h)
            if score > best_score:
                best_score, best = score, (fx, fy)
    return best


def cover_crop(im, w, h, fx, fy, zoom=1.0):
    sw, sh = im.size
    sc = max(w / sw, h / sh) * zoom
    nw, nh = int(sw * sc + 0.5), int(sh * sc + 0.5)
    im = im.resize((nw, nh), Image.LANCZOS)
    x0 = int((nw - w) * fx)
    y0 = int((nh - h) * fy)
    return im.crop((x0, y0, x0 + w, y0 + h))


# ------------------------------------------------------------------ الرسم
class Batch:
    def __init__(self, params, out_dir):
        self.p = params
        self.out = Path(out_dir)
        self.out.mkdir(parents=True, exist_ok=True)
        self.book = FontBook(params.get("fonts"), params.get("fonts_dir", "assets/fonts"))
        self.shape = Shaper(self.book, params)
        self.C = {k: hex_rgb(v) for k, v in params["colors"].items()}
        self.report = {"batch": params.get("batch", {}), "sizes": [], "warnings": []}

    # -- المقاسات: النص مقفول، بيتقاس على الضلع الأقصر عشان يفضل بنفس الحضور
    def px(self, name, short):
        base = float(self.p["type_px"][name])
        return base * (short / 1080.0)

    def gap(self, name, short):
        return int(round(float(self.p["spacing_px"][name]) * (short / 1080.0)))

    def block_h(self, b, short, width):
        kind = b["t"]
        if kind == "space":
            return self.gap(b["px"], short)
        if kind == "hero":
            num = b.get("text") or self.p["content"][b["field"]]
            unit = self.p["content"].get(b.get("unit_field", ""), "")
            n = self.px(b.get("size", "hero"), short)
            _, tp, bt = self.shape.measure_line(num, "numbers", n)
            h = bt - tp
            if unit:
                us = self.px("unit", short)
                _, utp, ubt = self.shape.measure_line(unit, "detail", us)
                h += int(n * 0.10) + (ubt - utp)
            return int(h)
        if kind == "row":
            size = self.px(b.get("size", "detail"), short)
            tops, bots = [], []
            for f in b["fields"]:
                _, tp, bt = self.shape.measure_line(self.p["content"][f], b.get("role", "detail"), size)
                tops.append(tp)
                bots.append(bt)
            return int(max(bots) - min(tops)) + int(size * 0.45)
        if kind == "cta":
            size = self.px(b.get("size", "cta"), short)
            _, tp, bt = self.shape.measure_line(self.p["content"][b["field"]], "detail", size)
            return int(bt - tp) + 2 * int(size * 0.55)
        # line
        size = self.px(b.get("size", "detail"), short)
        _, tp, bt = self.shape.measure_line(self.p["content"][b["field"]], b.get("role", "detail"), size)
        return int(bt - tp) + int(size * 0.42)

    def stack_h(self, blocks, short, width):
        return sum(self.block_h(b, short, width) for b in blocks)

    def draw_block(self, d, b, x0, x1, y, short, align):
        """يرسم بلوك واحد ويرجّع (الارتفاع، bbox النص الفعلي)."""
        kind = b["t"]
        width = x1 - x0
        if kind == "space":
            h = self.gap(b["px"], short)
            return h, None
        color = self.C.get(b.get("color", "on_dark"))
        anchor_x = x1 if align == "right" else (x0 + width // 2 if align == "center" else x0)
        if kind == "hero":
            num = b.get("text") or self.p["content"][b["field"]]
            n = self.px(b.get("size", "hero"), short)
            self.shape.num_role = "numbers"
            nw, tp, bt = self.shape.measure_line(num, "numbers", n)
            # الرقم ممكن يطلع بره الصندوق (لحظة بصرية) — بنحسب bbox الحقيقي
            if align == "right":
                bx = anchor_x - nw
            elif align == "center":
                bx = x0 + (width - nw) // 2
            else:
                bx = anchor_x
            self.shape.draw_line(d, bx + nw, y - tp, num, "numbers", n, color)
            bbox = [bx, y, bx + nw, y + (bt - tp)]
            y2 = y + (bt - tp)
            unit = self.p["content"].get(b.get("unit_field", ""), "")
            if unit:
                us = self.px("unit", short)
                self.shape.num_role = "numbers"
                _, utp, ubt = self.shape.measure_line(unit, "detail", us)
                y2 += int(n * 0.10)
                uw, _, _ = self.shape.measure_line(unit, "detail", us)
                ux = x1 - uw if align == "right" else (x0 + width // 2 - uw // 2 if align == "center" else x0)
                self.shape.draw_line(d, ux + uw, y2 - utp, unit, "detail", us, self.C.get("on_dark"))
                bbox = [min(bbox[0], ux), bbox[1], max(bbox[2], ux + uw), y2 + (ubt - utp)]
                y2 += (ubt - utp)
            return int(y2 - y), bbox
        if kind == "row":
            size = self.px(b.get("size", "detail"), short)
            texts = [self.p["content"][f] for f in b["fields"]]
            gap = int(size * 0.5)
            wid = sum(self.shape.width(t, b.get("role", "detail"), size) for t in texts) + gap * (len(texts) - 1)
            while wid > width and size > 10:
                size *= 0.97
                wid = sum(self.shape.width(t, b.get("role", "detail"), size) for t in texts) + gap * (len(texts) - 1)
            tops, bots = [], []
            for t in texts:
                _, tp, bt = self.shape.measure_line(t, b.get("role", "detail"), size)
                tops.append(tp); bots.append(bt)
            tp, bt = min(tops), max(bots)
            x = x1 if align == "right" else (x0 + (width - wid) // 2 + wid if align == "center" else x0)
            baseline = y - tp
            for t in texts:
                x = self.shape.draw_line(d, x, baseline, t, b.get("role", "detail"), size, color) - gap
            bbox = [x + gap, y, (x1 if align == "right" else x + wid), y + (bt - tp)]
            return int(bt - tp) + int(size * 0.45), bbox
        if kind == "cta":
            size = self.px(b.get("size", "cta"), short)
            txt = self.p["content"][b["field"]]
            pad_x, pad_y = int(size * 1.1), int(size * 0.55)
            tw, tp, bt = self.shape.measure_line(txt, "detail", size)
            while tw + pad_x * 2 > width and size > 10:
                size *= 0.97
                pad_x, pad_y = int(size * 1.1), int(size * 0.55)
                tw, tp, bt = self.shape.measure_line(txt, "detail", size)
            bw, bh = tw + pad_x * 2, (bt - tp) + pad_y * 2
            bx = (x1 - bw) if align == "right" else (x0 + (width - bw) // 2 if align == "center" else x0)
            d.rounded_rectangle([bx, y, bx + bw, y + bh], radius=int(size * 0.18),
                                fill=self.C[b.get("bg", "accent")])
            self.shape.draw_line(d, bx + pad_x + tw, y + pad_y - tp, txt, "detail", size,
                                 self.C[b.get("fg", "base")])
            return int(bh), [bx, y, bx + bw, y + bh]
        # line
        size = self.px(b.get("size", "detail"), short)
        txt = self.p["content"][b["field"]]
        tw, tp, bt = self.shape.measure_line(txt, b.get("role", "detail"), size)
        while tw > width and size > 10:
            size *= 0.97
            tw, tp, bt = self.shape.measure_line(txt, b.get("role", "detail"), size)
        bx = x1 - tw if align == "right" else (x0 + (width - tw) // 2 if align == "center" else x0)
        self.shape.num_role = "numbers"
        self.shape.draw_line(d, bx + tw, y - tp, txt, b.get("role", "detail"), size, color)
        return int(bt - tp) + int(size * 0.42), [bx, y, bx + tw, y + (bt - tp)]

    @staticmethod
    def visible_rects(spec, W, H):
        bands = [tuple(int(v) for v in r[:4]) for r in spec.get("bands", [])]
        rects = [(0, 0, W, H)]
        for (bx, by, bw, bh) in bands:
            out = []
            for (x0, y0, x1, y1) in rects:
                if bx >= x1 or bx + bw <= x0 or by >= y1 or by + bh <= y0:
                    out.append((x0, y0, x1, y1))
                    continue
                if by > y0:
                    out.append((x0, y0, x1, by))
                if by + bh < y1:
                    out.append((x0, by + bh, x1, y1))
                if bx > x0:
                    out.append((x0, max(y0, by), bx, min(y1, by + bh)))
                if bx + bw < x1:
                    out.append((bx + bw, max(y0, by), x1, min(y1, by + bh)))
            rects = [r for r in out if r[2] - r[0] > 8 and r[3] - r[1] > 8]
        return rects

    def render_size(self, spec, photo):
        W, H = int(spec["w"]), int(spec["h"])
        short = min(W, H)
        canvas = Image.new("RGB", (W, H), self.C[spec.get("bg", "base")])
        d = ImageDraw.Draw(canvas)
        info = {"id": spec["id"], "size": [W, H], "short_side": short}

        # 1) الصور: إما مناطق بمصدر محدد، أو صورة كاملة بتلقائي
        areas = spec.get("photo_areas")
        if photo and areas:
            sw, sh = photo.size
            for a in areas:
                rx, ry, rw, rh = [int(v) for v in a["rect"]]
                f0 = a.get("src", [0, 0, 1, 1])
                piece = photo.crop((int(f0[0] * sw), int(f0[1] * sh),
                                    int(f0[2] * sw), int(f0[3] * sh)))
                fx2, fy2 = a.get("focus", [0.5, 0.5])
                canvas.paste(cover_crop(piece, rw, rh, fx2, fy2,
                                        float(a.get("zoom", 1.0))), (rx, ry))
            info["photo_areas"] = [list(map(int, a["rect"])) for a in areas]
        elif photo:
            zoom = float(spec.get("zoom", 1.0))
            fr = spec.get("focus_rect")
            vis = [tuple(fr)] if fr else self.visible_rects(spec, W, H)
            fx, fy = focal_point(photo, W, H, visible=vis, zoom=zoom)
            if spec.get("focus"):
                fx, fy = float(spec["focus"][0]), float(spec["focus"][1])
            info["focal_point"] = [round(fx, 3), round(fy, 3)]
            info["zoom"] = zoom
            canvas.paste(cover_crop(photo, W, H, fx, fy, zoom), (0, 0))
            sec = spec.get("secondary")
            if sec:
                rx, ry, rw, rh = [int(v) for v in sec["rect"]]
                f0 = sec.get("src", [0, 0, 1, 1])
                sw, sh = photo.size
                piece = photo.crop((int(f0[0] * sw), int(f0[1] * sh),
                                    int(f0[2] * sw), int(f0[3] * sh)))
                canvas.paste(cover_crop(piece, rw, rh, 0.5, 0.5), (rx, ry))

        # 2) الباندات الصلبة (شكل صلب فوق الصورة — ممنوع نص على المبنى)
        for r in spec.get("bands", []):
            x, y, w, h = [int(v) for v in r[:4]]
            key = r[4] if len(r) > 4 else "base"
            d.rectangle([x, y, x + w, y + h], fill=self.C[key])
        info["bands"] = spec.get("bands", [])

        # 3) النص جوه صندوق النص، مكدّس رأسيًا ومتوسّط
        tx0, ty0, tx1, ty1 = [int(v) for v in spec["text_box"]]
        align = spec.get("align", "right")
        blocks = spec.get("blocks") or self.p["blocks"]
        width = tx1 - tx0
        total = self.stack_h(blocks, short, width)
        bpos0 = spec.get("badge", {}).get("pos", "bottom-left")
        badge_reserve = 0
        if self.p["content"].get("disclaimer") and not bpos0.startswith("inline"):
            badge_reserve = int(self.px("badge", short) * 1.4) + self.gap("s", short)
        area_h = max(0, (ty1 - ty0) - badge_reserve)
        slack = max(0, area_h - total)
        n_gaps = max(1, len(blocks) - 1)
        if spec.get("distribute"):
            y = ty0
            extra = slack // n_gaps
        else:
            y = ty0 + slack // 2
            extra = 0
        boxes = []
        for b in blocks:
            h, bb = self.draw_block(d, b, tx0, tx1, y, short, align)
            if bb:
                boxes.append(bb)
            y += h + extra

        # 4) البادج (تصور فني) جوه المساحة الآمنة
        if self.p["content"].get("disclaimer"):
            self.shape.num_role = "numbers"
            size = self.px("badge", short)
            txt = self.p["content"]["disclaimer"]
            tw, tp, bt = self.shape.measure_line(txt, "detail", size)
            pad = int(size * 0.4)
            bw, bh = tw + pad * 2, (bt - tp) + pad * 2
            bpos = bpos0
            if bpos.startswith("inline") and boxes and tx0 + bw + 16 <= boxes[-1][0]:
                sx = tx0
                sy = (boxes[-1][1] + boxes[-1][3]) // 2 - bh // 2
            elif bpos.startswith("inline"):
                sx = tx0
                sy = (boxes[-1][3] + 10) if boxes else ty0
            else:
                sx = tx0 if "left" in bpos else tx1 - bw
                sy = ty1 - bh if "bottom" in bpos else ty0
                if "bottom" in bpos and boxes:
                    sy = min(sy, boxes[-1][3] + self.gap("s", short))
                    sy = max(sy, boxes[-1][3] + 4)
            d.rectangle([sx, sy, sx + bw, sy + bh], fill=self.C["base"])
            self.shape.draw_line(d, sx + bw - pad, sy + pad - tp, txt, "detail", size, self.C["on_dark"])
            boxes.append([sx, sy, sx + bw, sy + bh])
            info["badge"] = {"pos": bpos, "rect": [sx, sy, sx + bw, sy + bh], "px": round(size, 1)}

        # 5) فحص المنطقة الآمنة: كل نص لازم يقع جوه الحدود
        safe = spec["safe"]
        sx0, sy0 = int(safe["sides"]), int(safe["top"])
        sx1, sy1 = W - int(safe["sides"]), H - int(safe["bottom"])
        info["safe_rect"] = [sx0, sy0, sx1, sy1]
        clear = {"left": 10 ** 6, "top": 10 ** 6, "right": 10 ** 6, "bottom": 10 ** 6}
        for b in boxes:
            clear["left"] = min(clear["left"], b[0] - sx0)
            clear["top"] = min(clear["top"], b[1] - sy0)
            clear["right"] = min(clear["right"], sx1 - b[2])
            clear["bottom"] = min(clear["bottom"], sy1 - b[3])
        info["clearance_px"] = {k: int(v) for k, v in clear.items()}
        if min(clear.values()) < 0:
            self.report["warnings"].append(
                f"{spec['id']}: نص خارج المنطقة الآمنة ({ {k: int(v) for k, v in clear.items() if v < 0} })")
        info["text_boxes"] = [[int(v) for v in b] for b in boxes]
        info["type_px"] = {k: round(self.px(k, short), 1) for k in self.p["type_px"]}
        return canvas, info

    def run(self, photo_path):
        photo = None
        if photo_path and Path(photo_path).exists():
            photo = Image.open(photo_path).convert("RGB")
        else:
            self.report["warnings"].append("مفيش صورة — الباندات لوحدها.")
        files = []
        for spec in self.p["sizes"]:
            canvas, info = self.render_size(spec, photo)
            name = f"{self.p['batch'].get('name', 'batch')}-{spec['id']}.png"
            path = self.out / name
            canvas.save(path)
            info["file"] = str(path)
            files.append(str(path))
            self.report["sizes"].append(info)
        (self.out / "summary.json").write_text(
            json.dumps(self.report, ensure_ascii=False, indent=2), encoding="utf-8")
        return files


def main():
    ap = argparse.ArgumentParser(description="باتش المقاسات: تركيبة واحدة لكل مقاسات ميتا")
    ap.add_argument("params")
    ap.add_argument("--out", default="out-sizes")
    ap.add_argument("--photo", default=None)
    args = ap.parse_args()

    params = json.loads(Path(args.params).read_text(encoding="utf-8"))
    photo = args.photo or params.get("assets", {}).get("photo")
    b = Batch(params, args.out)
    files = b.run(photo)
    for f in files:
        print("✔", f)
    print("\nالملخص:", Path(args.out) / "summary.json")
    if b.report["warnings"]:
        print("\nتحذيرات:")
        for w in b.report["warnings"]:
            print("  ⚠", w)


if __name__ == "__main__":
    main()
