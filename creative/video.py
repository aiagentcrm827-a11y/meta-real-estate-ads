# -*- coding: utf-8 -*-
"""video.py — محرك الفيديو الحقيقي: Pillow بيرسم كل إطار، ffmpeg بياخد rawvideo ويطلع MP4.

القرار المعماري: الإنتاج بـPython + Pillow + ffmpeg (مش Remotion). الأسباب:
  1. نفس خطوط وأرقام وتشكيل المحرك الحالي (libraqm/RTL) = صفر انحراف بصري.
  2. حتمية: نفس الإدخال = نفس الملف بالبايت.
  3. مفيش Node/Chromium في مسار الإنتاج.
  4. رخصة واحدة: Pillow + ffmpeg.
Remotion يفضل أداة معاينة في الاستوديو بس، وبرّه مسار الإنتاج.

كل عنصر نص بيترسم لوحده وبيتسجل صندوقه (textlayer) عشان بوابة الـQC تفحص
تصادم حقيقي على الصناديق المرسومة، مش على تقدير.
"""
from __future__ import annotations

import bisect
import hashlib
import subprocess
import sys
from pathlib import Path

from PIL import Image, ImageDraw

from . import fonts as FONTS
from . import layout as LAY
from . import textlayer as TL

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "engine"))

import stills  # noqa: E402

MAX_ZOOM = 1.14
TRANSITION_DUR = 0.30


def ease(x: float) -> float:
    x = max(0.0, min(1.0, x))
    return 1 - (1 - x) ** 3


def photo_upscale(comp: str, W: int, H: int, safe: dict, src) -> float:
    """كام مرة هنتكبّر صورة المشروع لو استخدمناها full-bleed في التركيب ده؟"""
    if not src:
        return 1.0
    sw, sh = src
    if comp == "inset-frame":
        w = (W - 2 * safe["side"])
        return max(1.0, w / sw)
    if comp in ("band-up", "band-low", "hero-card", "side-block", "stat-row"):
        return max(W / sw, H / sh)
    return 1.0


def photo_metrics(rect, src) -> tuple:
    """(التكبير الفعلي، نسبة الصورة الظاهرة) لصورة في مستطيل."""
    if not src or not rect:
        return (1.0, 1.0)
    sw, sh = src
    rw, rh = rect[2] - rect[0], rect[3] - rect[1]
    if rw <= 0 or rh <= 0:
        return (1.0, 1.0)
    scale = max(rw / sw, rh / sh)
    visible = (rw / scale) * (rh / scale) / float(sw * sh)
    return (round(scale, 3), round(min(1.0, visible), 3))


def compute_layout(st, sc: dict, comp: str, W: int, H: int, src=None) -> dict:
    """هندسة المشهد لمقاس واحد: بلوك + صورة + منطقة نص. إعادة تركيب، مش قص."""
    safe = st.p["_safe"]
    scale = st.p["_scale"]
    pad = 46 * scale
    x0, x1 = safe["side"], W - safe["side"]
    maxw = (x1 - x0) - 2 * pad
    disc = (st.p.get("brand") or {}).get("disclaimer") or ""
    disc_h = (st.p["_type"]["disc"] * scale * 2.1) if disc else 0
    k = TL.fit_k(st, sc, maxw)
    stack = TL.stack_height(st, sc, k)
    box_h = stack + 2 * pad + disc_h
    align, theme = "right", "dark"
    photo = [(0, 0, W, H)]

    # تكبير صامت = ممنوع: لو الصورة أصغر من إنها تتقص كامل، نعرضها كاملة في شريط
    if src and comp in ("band-up", "band-low", "hero-card", "side-block", "stat-row"):
        if photo_upscale(comp, W, H, safe, src) > LAY.MAX_UPSCALE:
            comp = "photo-band"

    if comp == "photo-band":
        # الصورة بعرض الكادر كامل (هي محتوى مش نص، فمش محتاجة هوامش جانبية)
        band_h = int(round(W * src[1] / src[0]))
        area_bottom = H - safe["bottom"]
        panel_top = area_bottom - stack - pad
        room = panel_top - 26 * scale - safe["top"] - band_h
        top = safe["top"] + max(0, int(room / 2))
        photo = [(0, top, W, top + band_h)]
        panel = (0, panel_top, W, H)
        area = (x0 + pad, panel_top + pad, x1 - pad, panel_top + pad + stack)
    elif comp == "band-up":
        area_top = safe["top"]
        panel = (0, 0, W, area_top + stack + pad + disc_h)
        area = (x0 + pad, area_top, x1 - pad, area_top + stack)
        photo = [(0, panel[3], W, H)]
    elif comp == "band-low":
        area_bottom = H - safe["bottom"]
        panel = (0, area_bottom - stack - pad, W, H)
        area = (x0 + pad, area_bottom - stack, x1 - pad, area_bottom)
    elif comp == "hero-card":
        align, theme = "center", "light"
        area_bottom = H - safe["bottom"]
        card_w = min(x1 - x0, max(W * 0.66, maxw * 0.9 + 2 * pad))
        cx0 = (W - card_w) / 2
        panel = (cx0, area_bottom - stack - pad, cx0 + card_w, area_bottom + pad + disc_h)
        area = (panel[0] + pad, area_bottom - stack, panel[2] - pad, area_bottom)
    elif comp == "side-block":
        pw = min(W * 0.60, max(W * 0.42, maxw * 0.55 + 2 * pad))
        area_bottom = H - safe["bottom"]
        panel = (W - pw, area_bottom - stack - pad, W, H)
        area = (panel[0] + pad, area_bottom - stack, W - safe["side"] - pad * 0.4,
                area_bottom)
    elif comp == "inset-frame":
        area_bottom = H - safe["bottom"]
        panel = (0, area_bottom - stack - pad, W, H)
        area = (x0 + pad, area_bottom - stack, x1 - pad, area_bottom)
        photo = [(x0, safe["top"], x1, panel[1] - 26 * scale)]
    elif comp == "stat-row":
        area_bottom = H - safe["bottom"]
        panel = (0, area_bottom - stack - pad, W, H)
        area = (x0 + pad, area_bottom - stack, x1 - pad, area_bottom)
    else:
        raise SystemExit(f"تركيب فيديو غير معروف: {comp}")

    # الشعار بيقعد في الركن الأعلى؛ أي بلوك نصي ملزوق في الأعلى لازم يسيب مساحته
    # وإلا آخر كلمة في الكيكر بتعدي تحته.
    if panel[1] <= safe["top"] + 2 and comp in ("band-up", "photo-band"):
        logo_w = int(min(W, H) * 0.085) + int(34 * scale)
        area = (area[0], area[1], max(area[0] + 40, area[2] - logo_w), area[3])

    return {"comp": comp, "panel": tuple(int(v) for v in panel), "area": tuple(int(v) for v in area),
            "photo": [tuple(int(v) for v in r) for r in photo],
            "align": align, "theme": theme, "k": k, "stack": stack}


class FrameRenderer:
    def __init__(self, params: dict, scenes: list, fps: int = 30, logo_path=None,
                 demo_badge: str | None = None):
        self.p = params
        self.fmt = params["_format"]
        self.W, self.H = self.fmt["w"], self.fmt["h"]
        self.fps = fps
        self.st = stills.Stills(params)
        # محرك التايبوغرافي بيدخل مسار الرسم هنا: نفس واجهة stills.Book بالظبط،
        # بس بأدوار وأوزان متحقَّقة ومفيش fallback صامت.
        self.typo = FONTS.Engine(params, fmt=params["_format"]["id"])
        self.st.B = FONTS.Brush(self.typo)
        self.C = self.st.C
        self._photo_cache = {}
        self.src_size = self._probe_photo()
        self.demo_badge = demo_badge
        self.prep = [self._prep(dict(s)) for s in scenes]
        self.starts, t = [], 0.0
        for pr in self.prep:
            self.starts.append(t)
            t += float(pr["sc"]["dur"])
        self.duration = round(t, 3)
        self.logo = None
        if logo_path and Path(logo_path).exists():
            lg = Image.open(logo_path).convert("RGBA")
            size = int(min(self.W, self.H) * 0.085)
            self.logo = lg.resize((size, size), Image.LANCZOS)

    def _probe_photo(self):
        """مقاس صورة المشروع الأصلي — أساس قرار التكبير."""
        for spec in (self.p.get("shots") or {}).values():
            src = (spec or {}).get("src")
            if src:
                path = Path(self.p["_photo_dir"]) / src
                if path.exists():
                    with Image.open(path) as im:
                        return im.size
        return None

    def _photo(self, key: str, rect):
        w, h = rect[2] - rect[0], rect[3] - rect[1]
        if w <= 0 or h <= 0:
            return None
        sp = (self.p.get("shots") or {}).get(key) or {}
        src = sp.get("src")
        if not src:
            return None
        path = Path(self.p["_photo_dir"]) / src
        if path not in self._photo_cache:
            if not path.exists():
                return None
            self._photo_cache[path] = Image.open(path).convert("RGB")
        base = self._photo_cache[path]
        s = max(w * MAX_ZOOM / base.width, h * MAX_ZOOM / base.height)
        return base.resize((max(1, int(base.width * s) + 1), max(1, int(base.height * s) + 1)),
                           Image.LANCZOS)

    def _prep(self, sc: dict) -> dict:
        sc["comp"] = self.p.get("_comp_map", {}).get(sc.get("comp"), sc.get("comp"))
        lay = compute_layout(self.st, sc, sc["comp"], self.W, self.H, self.src_size)
        layer = Image.new("RGBA", (self.W, self.H), (0, 0, 0, 0))
        d = ImageDraw.Draw(layer)
        marks = {}
        boxes = TL.draw(d, self.st, sc, lay["area"], lay["align"], lay["theme"], lay["k"], marks)
        theme = lay["theme"]
        ink = self.C["cream"] if theme == "dark" else self.C["green"]
        sub = self.C["kicker"] if theme == "dark" else self.C["mid"]
        fill = self.C["green"] if theme == "dark" else self.C["cream"]
        key = sc.get("shot") or "hero"
        focal = ((self.p.get("shots") or {}).get(key) or {}).get("focal", [0.5, 0.5])
        shots = [{"r": r, "base": self._photo(key, r), "motion": sc.get("motion"),
                  "focal": focal} for r in lay["photo"]]
        return {"sc": sc, "lay": lay, "layer": layer, "marks": marks, "elements": boxes,
                "shots": shots, "ink": ink, "sub": sub, "fill": fill, "theme": theme,
                "ink_box": layer.getbbox()}

    def _draw_shot(self, canvas, shot, lt: float, dur: float):
        r = shot["r"]
        w, h = r[2] - r[0], r[3] - r[1]
        base = shot["base"]
        if base is None or w <= 0 or h <= 0:
            ImageDraw.Draw(canvas).rectangle([r[0], r[1], r[2], r[3]], fill=self.C["mid"])
            return
        t = max(0.0, min(1.0, lt / max(dur, 0.01)))
        motion = shot.get("motion") or "still"
        zoom, pan = 1.0, 0.0
        if motion == "push":
            zoom = 1.0 + 0.11 * t
        elif motion == "pull":
            zoom = 1.11 - 0.11 * t
        elif motion == "pan-l":
            zoom, pan = 1.07, -0.06 + 0.12 * t
        elif motion == "pan-r":
            zoom, pan = 1.07, 0.06 - 0.12 * t
        cw = max(1, int(w * MAX_ZOOM / zoom))
        ch = max(1, int(h * MAX_ZOOM / zoom))
        fx, fy = shot["focal"]
        cx = fx * base.width + pan * base.width
        cy = fy * base.height
        x0 = int(max(0, min(base.width - cw, cx - cw / 2)))
        y0 = int(max(0, min(base.height - ch, cy - ch / 2)))
        canvas.paste(base.crop((x0, y0, x0 + cw, y0 + ch)).resize((w, h), Image.BILINEAR),
                     (r[0], r[1]))

    def _panel_offset(self, pr: dict, lt: float) -> int:
        ph = pr["lay"]["panel"][3] - pr["lay"]["panel"][1]
        k = 1 - ease(lt / 0.34)
        if pr["sc"]["comp"] == "band-up":
            return int(-ph * 0.20 * k)
        if pr["sc"]["comp"] == "hero-card":
            return int(ph * 0.10 * k)
        return int(ph * 0.16 * k)

    def _draw_panel(self, canvas, pr: dict, off: int, lt: float = 1.0):
        p = pr["lay"]["panel"]
        box = [p[0], p[1] + off, p[2], p[3] + off]
        d = ImageDraw.Draw(canvas)
        if pr["sc"]["comp"] == "hero-card":
            k = 0.95 + 0.05 * ease(lt / 0.30)
            cx, cy = (box[0] + box[2]) / 2, (box[1] + box[3]) / 2
            w, h = (box[2] - box[0]) * k / 2, (box[3] - box[1]) * k / 2
            d.rounded_rectangle([cx - w, cy - h, cx + w, cy + h],
                                radius=int(26 * self.st.p["_scale"]), fill=pr["fill"])
        else:
            d.rectangle(box, fill=pr["fill"])

    def _draw_text(self, canvas, pr: dict, lt: float, off: int):
        alpha = ease(lt / 0.42)
        if alpha <= 0.02:
            return
        reveal = ease(max(0.0, lt - 0.06) / 0.60)
        dy = off + int((1 - alpha) * 16)
        box = pr["ink_box"]
        if box is None:
            return
        x_from = int(box[2] - (box[2] - box[0]) * max(0.0, min(1.0, reveal)))
        y_to = max(1, self.H - max(0, dy))
        region = pr["layer"].crop((x_from, 0, self.W, y_to))
        if alpha < 0.995:
            region = region.copy()
            region.putalpha(region.getchannel("A").point(lambda v: int(v * alpha)))
        canvas.alpha_composite(region, (x_from, max(0, dy)))

    def _draw_accent(self, canvas, pr: dict, lt: float, off: int):
        box = pr["marks"].get("headline")
        if not box:
            return
        grow = ease(max(0.0, lt - 0.10) / 0.45)
        if grow <= 0.02:
            return
        w = int(min(self.W * 0.16, 130 * self.st.p["_scale"]) * grow)
        h = max(4, int(7 * self.st.p["_scale"]))
        y = box[1] - int(22 * self.st.p["_scale"]) + off
        ImageDraw.Draw(canvas).rectangle([box[2] - w, y, box[2], y + h], fill=self.C["orange"])

    def _draw_disclaimer(self, canvas, pr: dict, off: int):
        text = (self.p.get("brand") or {}).get("disclaimer")
        if not text:
            return
        p = pr["lay"]["panel"]
        avail = (p[2] - p[0]) - int(40 * self.st.p["_scale"])
        fs = int(self.p["_type"]["disc"] * self.st.p["_scale"])
        while fs > 11 and self.st.B.w(text, fs, 700) > avail:
            fs -= 1
        if fs <= 11:
            return
        f = self.st.B.font(fs, 700)
        color = self.C["cream"] if pr["theme"] == "dark" else self.C["green"]
        x = (p[0] + p[2]) // 2
        # الإفصاح يلزق في آخر المحتوى، مش مدفوع لحرف الكادر
        y = pr["lay"]["area"][3] + off + int(40 * self.st.p["_scale"])
        ImageDraw.Draw(canvas).text((x, y), text, font=f, fill=color + (255,), anchor="ms",
                                    direction="rtl", language="ar")

    def _draw_logo(self, canvas, lt: float):
        if self.logo is None:
            return
        a = ease(max(0.0, lt - 0.35) / 0.45)
        if a <= 0.02:
            return
        side = self.p["_safe"]["side"]
        lg = self.logo.copy()
        lg.putalpha(lg.getchannel("A").point(lambda v: int(v * a)))
        canvas.alpha_composite(lg, (self.W - side - lg.width, max(12, int(side * 0.4))))

    def _draw_demo_badge(self, canvas):
        if not self.demo_badge:
            return
        d = ImageDraw.Draw(canvas)
        fs = max(20, int(24 * self.st.p["_scale"]))
        f = self.st.B.font(fs, 700)
        w = int(self.st.B.w(self.demo_badge, fs, 700)) + int(28 * self.st.p["_scale"])
        h = int(fs * 1.7)
        x0, y0 = int(16 * self.st.p["_scale"]), int(16 * self.st.p["_scale"])
        d.rectangle([x0, y0, x0 + w, y0 + h], fill=(200, 30, 30, 235))
        d.text((x0 + w // 2, y0 + h // 2), self.demo_badge, font=f, fill=(255, 255, 255),
               anchor="mm", direction="rtl", language="ar")

    def _scene_frame(self, pr: dict, lt: float):
        dur = float(pr["sc"]["dur"])
        canvas = Image.new("RGBA", (self.W, self.H), self.C["green"] + (255,))
        for shot in pr["shots"]:
            self._draw_shot(canvas, shot, lt, dur)
        off = self._panel_offset(pr, lt)
        self._draw_panel(canvas, pr, off, lt)
        self._draw_accent(canvas, pr, lt, off)
        self._draw_text(canvas, pr, lt, off)
        self._draw_disclaimer(canvas, pr, off)
        self._draw_logo(canvas, lt)
        self._draw_demo_badge(canvas)
        return canvas

    def frame(self, idx: int):
        t = idx / float(self.fps)
        i = max(0, bisect.bisect_right(self.starts, t + 1e-9) - 1)
        pr = self.prep[i]
        lt = t - self.starts[i]
        img = self._scene_frame(pr, lt)
        tr = pr["sc"].get("transition")
        if tr in ("fade", "wipe") and i + 1 < len(self.prep):
            dur = float(pr["sc"]["dur"])
            if lt > dur - TRANSITION_DUR:
                a = ease((lt - (dur - TRANSITION_DUR)) / TRANSITION_DUR)
                nxt = self.prep[i + 1]
                img2 = self._scene_frame(nxt, max(0.0, lt - (dur - TRANSITION_DUR)))
                if tr == "fade":
                    img = Image.blend(img, img2, a)
                else:
                    cut = int(self.W * a)
                    if cut > 0:
                        img.paste(img2.crop((self.W - cut, 0, self.W, self.H)),
                                  (self.W - cut, 0))
                        bar = int(10 * self.st.p["_scale"])
                        ImageDraw.Draw(img).rectangle(
                            [self.W - cut - bar, 0, self.W - cut, self.H], fill=self.C["orange"])
        return img.convert("RGB")

    @property
    def frame_count(self) -> int:
        return int(round(self.duration * self.fps))

    def render(self, out_path, audio=None, crf: int = 19, preset: str = "medium",
               progress=None) -> dict:
        out_path = Path(out_path)
        out_path.parent.mkdir(parents=True, exist_ok=True)
        cmd = ["ffmpeg", "-hide_banner", "-loglevel", "error", "-y",
               "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{self.W}x{self.H}",
               "-r", str(self.fps), "-i", "-"]
        if audio:
            cmd += ["-i", str(audio)]
        cmd += ["-map", "0:v:0"]
        if audio:
            cmd += ["-map", "1:a:0", "-c:a", "aac", "-b:a", "192k", "-ar", "48000"]
        cmd += ["-c:v", "libx264", "-preset", preset, "-crf", str(crf),
                "-pix_fmt", "yuv420p", "-profile:v", "high", "-movflags", "+faststart",
                "-t", f"{self.duration:.3f}", "-fflags", "+bitexact", "-flags:v", "+bitexact",
                "-map_metadata", "-1", str(out_path)]
        proc = subprocess.Popen(cmd, stdin=subprocess.PIPE, stderr=subprocess.PIPE)
        hashes = []
        n = self.frame_count
        for idx in range(n):
            frame = self.frame(idx)
            data = frame.tobytes()
            if idx < 5 or idx in (n // 3, 2 * n // 3, n - 1):
                hashes.append(hashlib.sha256(data).hexdigest()[:16])
            try:
                proc.stdin.write(data)
            except BrokenPipeError:
                break
            if progress and idx % 30 == 0:
                progress(idx, n)
        try:
            proc.stdin.close()
        except BrokenPipeError:
            pass
        err = proc.stderr.read().decode("utf-8", "replace")
        rc = proc.wait()
        if rc != 0:
            raise RuntimeError("ffmpeg فشل:\n" + err[-2000:])
        return {"path": str(out_path), "frames": n, "fps": self.fps,
                "duration": self.duration, "width": self.W, "height": self.H,
                "size_bytes": out_path.stat().st_size, "frame_hashes": hashes,
                "sha256": hashlib.sha256(out_path.read_bytes()).hexdigest()}
