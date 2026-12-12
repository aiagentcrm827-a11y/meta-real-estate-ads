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
    "assets.present", "video.streams", "video.spec", "video.decode",
    "video.motion", "audio.present", "audio.levels", "formats.complete",
}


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
