# -*- coding: utf-8 -*-
"""qc.py — بوابة الفحص الآلي قبل اعتماد أي تصميم أو فيديو.

أي فشل في فحص إلزامي (blocking) بيمنع اعتماد التصدير النهائي.
technical_pass = الملفات سليمة تقنيًا، release_ok = كمان البيانات مؤكدة والوضع final.
"""
from __future__ import annotations

import json
import subprocess
from pathlib import Path

from .angles import BANNED
from .facts import numbers_in

BLOCKING = {
    "numbers.source", "claims.banned", "layout.safe", "design.contrast",
    "text.collision", "frame.deadspace", "layout.balance",
    "typography.coverage", "assets.resolution", "assets.present", "video.streams", "video.spec", "video.decode",
    "video.motion", "audio.present", "audio.levels", "formats.complete",
    # الفحوص اللي كشفت عيوب حقيقية في مراجعة البكسلات: قص عند الكادر، لون علامة
    # مختلف بين الفيديو والستاتيك، وحقل بيسقط في مقاس.
    "layout.inside_frame", "design.palette_parity", "content.field_parity",
}

NESTED_ROLES = (frozenset(("cta_label", "cta_button")),)


def _overlap(a, b):
    x0 = max(a[0], b[0])
    y0 = max(a[1], b[1])
    x1 = min(a[2], b[2])
    y1 = min(a[3], b[3])
    if x1 <= x0 or y1 <= y0:
        return 0.0
    return float((x1 - x0) * (y1 - y0))


def check_collision(rep: Report, layout_reports: list, tolerance: float = 0.02):
    """تصادم على الصناديق المرسومة فعلًا (textbbox الحقيقي)، مش على نموذج التخطيط."""
    problems = []
    for lr in layout_reports:
        els = lr.get("elements") or []
        for i in range(len(els)):
            for j in range(i + 1, len(els)):
                a, b = els[i], els[j]
                if frozenset((a["role"], b["role"])) in NESTED_ROLES:
                    continue
                ov = _overlap(a["box"], b["box"])
                if ov <= 0:
                    continue
                small = min((a["box"][2] - a["box"][0]) * (a["box"][3] - a["box"][1]),
                            (b["box"][2] - b["box"][0]) * (b["box"][3] - b["box"][1]))
                if small > 0 and ov / small > tolerance:
                    problems.append(f"{lr['format']}/{lr['scene']}: "
                                    f"{a['role']} × {b['role']} ({ov / small:.0%})")
    rep.add("text.collision", not problems,
            "صفر تصادم في كل المشاهد والمقاسات" if not problems
            else "تصادم: " + "؛ ".join(problems[:6]))


def analyze_video_frames(path, panels, fps: int = 30, step: float = 0.25,
                         cell: int = 6, flat_std: float = 3.2, settle: float = 0.55):
    """تحليل بكسلات الإطارات المفكوكة: أكبر منطقة فاضية جوه البلوكات.

    panels: [(t0, t1, [(x0,y0,x1,y1), ...]), ...] بنِسَب الكادر (0..1).
    أول `settle` ثانية من كل مشهد بتتخطّى لأنها أنيميشن دخول.
    الصور مستثناة لأنها محتوى، والقياس على المساحة المصممة (بلوكات + خلفية).
    """
    import numpy as np
    probe = ffprobe(path)
    w = h = None
    for st in probe.get("streams", []):
        if st.get("codec_type") == "video":
            w, h = int(st["width"]), int(st["height"])
    if not w:
        return {"ok": False, "reason": "مفيش فيديو", "frames": []}
    sw, sh = 108, max(1, int(round(108 * h / w)))
    cmd = ["ffmpeg", "-v", "error", "-i", str(path), "-vf", f"scale={sw}:{sh}",
           "-f", "rawvideo", "-pix_fmt", "gray", "-"]
    raw = subprocess.run(cmd, capture_output=True).stdout
    fsize = sw * sh
    total = len(raw) // fsize
    if not total:
        return {"ok": False, "reason": "مفيش إطارات", "frames": []}
    keep = max(1, int(round(step * fps)))
    worst = {"t": 0.0, "frac": 0.0, "scene": None}
    bad = []
    for idx in range(0, total, keep):
        fr = np.frombuffer(raw[idx * fsize:(idx + 1) * fsize], dtype=np.uint8).reshape(sh, sw)
        t = idx / float(fps)
        rects, sec = [], None
        for (t0, t1, rr) in panels:
            if t0 - 1e-6 <= t < t1:
                sec = round(t0, 2)
                if t - t0 >= settle:
                    rects = rr
                break
        if not rects:
            continue
        gy, gx = max(1, sh // cell), max(1, sw // cell)
        occ = np.zeros((gy, gx), dtype=bool)
        for r in rects:
            y0, y1 = int(r[1] * gy), max(int(r[1] * gy) + 1, int(r[3] * gy))
            x0, x1 = int(r[0] * gx), max(int(r[0] * gx) + 1, int(r[2] * gx))
            occ[y0:y1, x0:x1] = True
        empty = np.zeros((gy, gx), dtype=bool)
        for y in range(gy):
            for x in range(gx):
                if not occ[y, x]:
                    continue
                blk = fr[y * cell:(y + 1) * cell, x * cell:(x + 1) * cell]
                empty[y, x] = float(blk.std()) < flat_std
        largest = _largest_region(empty)
        # الفراغ بيتقاس على الكادر كله (الصور مستثناة) مش على البلوك
        frac = largest / float(gy * gx)
        if frac > worst["frac"]:
            worst = {"t": round(t, 2), "frac": round(frac, 3), "scene": sec}
        if frac > 0.22:
            bad.append({"t": round(t, 2), "frac": round(frac, 3)})
    return {"ok": not bad, "worst": worst, "bad_frames": bad[:8],
            "bad_count": len(bad), "sampled": len(range(0, total, keep))}


def _largest_region(mask) -> int:
    import numpy as np
    seen = np.zeros_like(mask, dtype=bool)
    best = 0
    gy, gx = mask.shape
    for y in range(gy):
        for x in range(gx):
            if not mask[y, x] or seen[y, x]:
                continue
            stack = [(y, x)]
            seen[y, x] = True
            n = 0
            while stack:
                cy, cx = stack.pop()
                n += 1
                for dy, dx in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                    ny, nx = cy + dy, cx + dx
                    if 0 <= ny < gy and 0 <= nx < gx and mask[ny, nx] and not seen[ny, nx]:
                        seen[ny, nx] = True
                        stack.append((ny, nx))
            best = max(best, n)
    return best


def check_deadspace(rep: Report, analyses: dict):
    if not analyses:
        rep.add("frame.deadspace", False, "مفيش تحليل إطارات")
        return
    problems, worst_txt = [], []
    for fid, a in analyses.items():
        if not a.get("ok"):
            w = a.get("worst") or {}
            problems.append(f"{fid}: {a.get('reason') or ('فراغ في ' + str(a.get('bad_count')) + ' إطار، أسوأ ' + str(w.get('frac')) + ' عند ' + str(w.get('t')) + 'ث')}")
            continue
        w = a.get("worst") or {}
        worst_txt.append(f"{fid}: أسوأ {w.get('frac')} عند {w.get('t')}ث")
        if a.get("bad_count"):
            problems.append(f"{fid}: {a['bad_count']} إطار فيه فراغ كبير "
                            f"(أسوأ {w.get('frac')} عند {w.get('t')}ث)")
    rep.add("frame.deadspace", not problems,
            "؛ ".join(worst_txt) if not problems else "؛ ".join(problems))


def _srgb(c):
    c = c / 255.0
    return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4


def luminance(hex_color: str) -> float:
    h = hex_color.lstrip("#")
    r, g, b = (int(h[i:i + 2], 16) for i in (0, 2, 4))
    return 0.2126 * _srgb(r) + 0.7152 * _srgb(g) + 0.0722 * _srgb(b)


def contrast(a: str, b: str) -> float:
    la, lb = luminance(a), luminance(b)
    hi, lo = max(la, lb), min(la, lb)
    return round((hi + 0.05) / (lo + 0.05), 2)


def ffprobe(path) -> dict:
    cmd = ["ffprobe", "-v", "error", "-print_format", "json", "-show_format", "-show_streams",
           str(path)]
    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode != 0:
        return {}
    try:
        return json.loads(r.stdout)
    except json.JSONDecodeError:
        return {}


def decode_ok(path) -> tuple:
    cmd = ["ffmpeg", "-v", "error", "-i", str(path), "-f", "null", "-"]
    r = subprocess.run(cmd, capture_output=True, text=True)
    return r.returncode == 0, r.stderr.strip()[-400:]


def frame_hashes(path, times=(0.3, 1.0, 2.0)) -> list:
    out = []
    for t in times:
        cmd = ["ffmpeg", "-v", "error", "-ss", str(t), "-i", str(path), "-frames:v", "1",
               "-f", "rawvideo", "-pix_fmt", "gray", "-"]
        r = subprocess.run(cmd, capture_output=True)
        if r.returncode == 0 and r.stdout:
            out.append(hash(r.stdout))
    return out


class Report:
    def __init__(self):
        self.checks = []

    def add(self, cid, ok, detail, warn_only=False):
        status = "pass" if ok else ("warn" if warn_only else "fail")
        self.checks.append({"id": cid, "status": status, "detail": detail,
                            "blocking": cid in BLOCKING})
        return ok

    @property
    def failures(self):
        return [c for c in self.checks if c["status"] == "fail"]

    @property
    def warnings(self):
        return [c for c in self.checks if c["status"] == "warn"]

    def as_dict(self, mode: str):
        return {
            "mode": mode,
            "technical_pass": not self.failures,
            "release_ok": (not self.failures) and mode == "final",
            "checks": self.checks,
            "failures": [c["id"] for c in self.failures],
            "warnings": [c["id"] for c in self.warnings],
        }

    def markdown(self, mode: str) -> str:
        d = self.as_dict(mode)
        head = ["# تقرير فحص الجودة (QC)", "",
                f"- الوضع: `{mode}`",
                f"- سليم تقنيًا: {'نعم' if d['technical_pass'] else 'لا'}",
                f"- جاهز للنشر النهائي: {'نعم' if d['release_ok'] else 'لا'}", "",
                "| الفحص | النتيجة | إلزامي | التفاصيل |", "|---|---|---|---|"]
        for c in self.checks:
            icon = {"pass": "✔", "warn": "⚠", "fail": "✖"}[c["status"]]
            head.append(f"| `{c['id']}` | {icon} {c['status']} | "
                        f"{'نعم' if c['blocking'] else 'لا'} | {c['detail']} |")
        return "\n".join(head) + "\n"


def check_copy(rep: Report, facts, angle, story):
    allowed = facts.allowed_numbers()
    bad = []
    texts = [angle.get(k, "") for k in ("hook", "headline", "primary_text", "description")]
    for sc in story["scenes"]:
        texts.append(sc.get("headline") or "")
        texts.append(sc.get("kicker") or "")
        texts.append(sc.get("detail") or "")
        texts.append((sc.get("price") or {}).get("value") or "")
        for st in sc.get("stats", []) or []:
            texts.append(st.get("value", ""))
    for t in texts:
        for n in numbers_in(str(t)):
            if n not in allowed and n.replace(",", "") not in allowed:
                bad.append(n)
    rep.add("numbers.source", not bad,
            "كل الأرقام مصدرها بيانات المشروع" if not bad
            else "أرقام مش في البيانات: " + ", ".join(sorted(set(bad))))

    claims = [b for b in BANNED if any(b in str(t) for t in texts)]
    rep.add("claims.banned", not claims,
            "مفيش ادعاءات ممنوعة" if not claims else "ادعاءات: " + ", ".join(claims))


def check_layout(rep: Report, layout_reports: list):
    problems = []
    for lr in layout_reports:
        box = lr.get("ink_box")
        if not box:
            problems.append(f"{lr['format']}/{lr['scene']}: مفيش نص مرسوم")
            continue
        x0, y0, x1, y1 = box
        s = lr["safe"]
        if x0 < s["side"] - 1 or x1 > lr["w"] - s["side"] + 1:
            problems.append(f"{lr['format']}/{lr['scene']}: النص خارج الآمن أفقيًا")
        if y0 < s["top"] - 1 or y1 > lr["h"] - s["bottom"] + 1:
            problems.append(f"{lr['format']}/{lr['scene']}: النص خارج الآمن رأسيًا")
    rep.add("layout.safe", not problems,
            "كل النصوص جوه المساحة الآمنة" if not problems else "؛ ".join(problems[:6]))


def check_contrast(rep: Report, layout_reports: list, minimum: float = 4.5):
    bad, worst = [], None
    for lr in layout_reports:
        c = contrast(lr["ink"], lr["fill"])
        worst = c if worst is None else min(worst, c)
        if c < minimum:
            bad.append(f"{lr['format']}/{lr['scene']}: {c}:1")
    rep.add("design.contrast", not bad,
            f"أقل تباين {worst}:1 (الحد {minimum}:1)" if not bad
            else "تباين ضعيف: " + "؛ ".join(bad))


def check_balance(rep: Report, layout_reports: list):
    """توازن التكوين: البلوك لازم ياخد مساحة معقولة من الكادر (مش كارت صغير ولا ياكله)."""
    problems = []
    for lr in layout_reports:
        p = lr.get("panel")
        if not p:
            continue
        share = ((p[3] - p[1]) * (p[2] - p[0])) / float(lr["w"] * lr["h"])
        if share < 0.14:
            problems.append(f"{lr['format']}/{lr['scene']}: البلوك {share:.0%} من الكادر")
        if share > 0.62:
            problems.append(f"{lr['format']}/{lr['scene']}: البلوك {share:.0%} من الكادر")
    rep.add("layout.balance", not problems,
            "نِسَب البلوكات متوازنة" if not problems else "؛ ".join(problems[:6]))


def check_resolution(rep: Report, rows: list, limit: float = 1.6):
    """ممنوع تكبير صامت لصورة المشروع. بنقيس التكبير الفعلي لكل مقاس."""
    if not rows:
        rep.add("assets.resolution", True, "مفيش صورة مشروع في التشغيل", warn_only=True)
        return
    bad, details = [], []
    for r in rows:
        details.append(f"{r['format']}: تكبير {r['upscale']:.2f}× · "
                       f"{r['visible'] * 100:.0f}% من الصورة ظاهر")
        if r["upscale"] > limit:
            bad.append(f"{r['format']}: {r['upscale']:.2f}×")
    rep.add("assets.resolution", not bad,
            "؛ ".join(details) if not bad
            else f"تكبير فوق {limit}×: " + "؛ ".join(bad))


def check_typography(rep: Report, font_path: Path | None, family: str = ""):
    """الخط المستخدم فعليًا لازم يغطي المحارف العربية والرموز — مفيش fallback صامت."""
    if not font_path or not Path(font_path).exists():
        rep.add("typography.coverage", False, f"ملف الخط مش موجود: {font_path}")
        return
    from . import typography as TY
    face = TY.Face(family=family or Path(font_path).stem, file=Path(font_path))
    cov = TY.coverage(face)
    missing = {k: v["missing"] for k, v in cov.items() if v["missing"]}
    join = TY.joining(face)
    mixed = TY.mixed_direction(face)
    problems = []
    if missing:
        problems.append(f"محارف ناقصة: {missing}")
    if not join["joined"]:
        problems.append("الحروف مش متوصلة")
    if not mixed["ok"]:
        problems.append("اتجاه مختلط غير سليم")
    rep.add("typography.coverage", not problems,
            f"{face.family}: تغطية كاملة · وصل سليم · اتجاه مختلط سليم" if not problems
            else f"{face.family}: " + "؛ ".join(problems))


def check_assets(rep: Report, assets):
    missing = [i for i in assets.items if not i["exists"]]
    rep.add("assets.present", not missing,
            "كل الأصول موجودة" if not missing
            else "مفقود: " + ", ".join(i["role"] for i in missing))


def check_video(rep: Report, video: dict, expected: dict):
    path = Path(video["path"])
    info = ffprobe(path)
    streams = info.get("streams", [])
    v = [s for s in streams if s.get("codec_type") == "video"]
    a = [s for s in streams if s.get("codec_type") == "audio"]
    rep.add("video.streams", bool(v),
            f"{len(v)} مسار فيديو، {len(a)} مسار صوت" if v else "مفيش مسار فيديو")
    ok_spec, detail = True, []
    if v:
        st = v[0]
        detail.append(f"{st.get('width')}x{st.get('height')}")
        if int(st.get("width", 0)) != expected["w"] or int(st.get("height", 0)) != expected["h"]:
            ok_spec = False
        num, den = (st.get("r_frame_rate") or "0/1").split("/")
        fps = float(num) / float(den or 1)
        detail.append(f"{fps:g}fps")
        if abs(fps - expected["fps"]) > 0.01:
            ok_spec = False
        dur = float(info.get("format", {}).get("duration", 0))
        detail.append(f"{dur:.2f}s")
        if abs(dur - expected["duration"]) > 0.15:
            ok_spec = False
        detail.append(f"{path.stat().st_size // 1024}KB")
    rep.add("video.spec", ok_spec and bool(v), " ".join(detail) if v else "مفيش مسار")
    ok, err = decode_ok(path)
    rep.add("video.decode", ok, "فك الترميز كامل بدون أخطاء" if ok else err)
    hashes = frame_hashes(path)
    rep.add("video.motion", len(set(hashes)) >= 2,
            f"{len(set(hashes))} إطار مختلف من {len(hashes)} عيّنة"
            if len(set(hashes)) >= 2 else "الإطارات متطابقة — مفيش حركة")


def check_audio(rep: Report, audio_info: dict | None):
    if not audio_info:
        rep.add("audio.present", False, "مفيش مسار صوت")
        rep.add("audio.levels", False, "مفيش قياسات")
        return
    rep.add("audio.present", True,
            f"VO: {audio_info.get('vo_status')} — " + "؛ ".join(audio_info.get("notes", [])))
    m = audio_info.get("measured") or {}
    lufs, tp, rms = m.get("input_i"), m.get("input_tp"), m.get("rms_db")
    ok = (lufs is not None and -20 <= lufs <= -11 and tp is not None and tp <= -1.0
          and rms is not None and rms > -40)
    rep.add("audio.levels", ok,
            f"Loudness {lufs} LUFS · True Peak {tp} dBTP · RMS {rms} dB" if ok
            else f"مستويات غير مقبولة: {m}")


def check_formats(rep: Report, produced: dict, requested: list):
    missing = [f for f in requested if f not in produced]
    rep.add("formats.complete", not missing,
            "كل المقاسات المطلوبة موجودة" if not missing else "ناقص: " + ", ".join(missing))


def check_confirmation(rep: Report, facts, mode: str):
    if mode == "final":
        rep.add("data.confirmed", facts.numbers_confirmed,
                "الأرقام مؤكدة من المطور" if facts.numbers_confirmed
                else "الوضع final لكن الأرقام مش مؤكدة")
    else:
        rep.add("data.confirmed", True,
                f"الوضع {mode}: المخرجات معلّمة كغير نهائية", warn_only=True)


def check_marks_inside(rep: Report, layout_reports: list, tol: int = 2):
    """كل نص مرسوم لازم يكون جوه الكادر وجوه المساحة الآمنة.

    الفحص القديم كان بيقيس ink_box بعد ما الصورة تقصّه عند حدود الكادر، فما كانش
    يقدر يشوف القص أبدًا. هنا بنقيس صناديق العناصر المرسومة نفسها قبل القص.
    """
    problems, overflow = [], []
    for lr in layout_reports:
        W, H, s = lr["w"], lr["h"], lr["safe"]
        for el in lr.get("elements") or []:
            b = el.get("box") or []
            if len(b) != 4:
                continue
            if b[0] < -tol or b[1] < -tol or b[2] > W + tol or b[3] > H + tol:
                problems.append(f"{lr['format']}/{lr['scene']}/{el['role']}: خارج الكادر")
            elif (b[0] < s["side"] - tol or b[2] > W - s["side"] + tol
                  or b[1] < s["top"] - tol or b[3] > H - s["bottom"] + tol):
                problems.append(f"{lr['format']}/{lr['scene']}/{el['role']}: خارج الآمن")
        for o in lr.get("overflow") or []:
            overflow.append(f"{lr['format']}/{lr['scene']}/{o['role']}: "
                            f"{o['width']}px > {o['maxw']}px")
    ok = not problems and not overflow
    detail = "كل النص المرسوم جوه الكادر والآمن" if ok else "؛ ".join((problems + overflow)[:6])
    rep.add("layout.inside_frame", ok, detail)


def _dominant_dark(path, threshold: int = 60):
    """أكتر لون غامق مساحةً في صورة — ده لون البانل في الستاتيك."""
    from PIL import Image
    im = Image.open(path).convert("RGB")
    im.thumbnail((360, 360))
    counts = {}
    for r, g, b in im.getdata():
        if 0.299 * r + 0.587 * g + 0.114 * b < threshold:
            counts[(r, g, b)] = counts.get((r, g, b), 0) + 1
    if not counts:
        return None, 0
    col = max(counts, key=counts.get)
    return col, counts[col]


def check_palette_parity(rep: Report, video_palette: dict, static_dir=None, tol: int = 6):
    """لون البانل في الفيديو لازم يكون نفسه في الستاتيك لنفس المشروع."""
    if not static_dir:
        rep.add("design.palette_parity", True, "مفيش ستاتيك في التشغيل — مش متقاس",
                warn_only=True)
        return
    pngs = sorted(Path(static_dir).glob("*.png"))
    if not pngs:
        rep.add("design.palette_parity", True, "مفيش ستاتيك في التشغيل — مش متقاس",
                warn_only=True)
        return
    panel = video_palette.get("green", "")
    pr = tuple(int(panel.lstrip("#")[i:i + 2], 16) for i in (0, 2, 4)) if panel else None
    problems, seen = [], []
    for png in pngs:
        col, n = _dominant_dark(png)
        if col is None:
            continue
        seen.append(f"{png.stem}: {col}")
        if pr and max(abs(a - b) for a, b in zip(col, pr)) > tol:
            problems.append(f"{png.stem}: الستاتيك {col} والفيديو {pr}")
    if not seen:
        rep.add("design.palette_parity", True, "مفيش لون غامق مقاس في الستاتيك",
                warn_only=True)
        return
    rep.add("design.palette_parity", not problems,
            "لون البانل واحد في الفيديو والستاتيك" if not problems
            else "؛ ".join(problems[:4]))


def check_field_parity(rep: Report, layout_reports: list):
    """نفس الإعلان لازم يحمل نفس الحقول في كل مقاس — مفيش حقل يسقط في مقاس."""
    import re as _re
    per = {}
    for lr in layout_reports:
        base = set()
        for el in lr.get("elements") or []:
            role = _re.sub(r"_\d+$", "", str(el.get("role", "")))
            if role:
                base.add(role)
        per.setdefault(lr["format"], set()).update(base)
    if len(per) < 2:
        rep.add("content.field_parity", True, "مقاس واحد في التشغيل — مش مقارن",
                warn_only=True)
        return
    allroles = set().union(*per.values())
    problems = []
    for fid, roles in per.items():
        missing = sorted(allroles - roles)
        if missing:
            problems.append(f"{fid}: ناقص {', '.join(missing)}")
    rep.add("content.field_parity", not problems,
            f"كل المقاسات فيها نفس الحقول ({len(allroles)} حقل)" if not problems
            else "؛ ".join(problems[:4]))
