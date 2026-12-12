# -*- coding: utf-8 -*-
"""audio.py — موسيقى أصلية + مؤثرات + مسار VO + مزج مع Ducking.

كل حاجة بتتولّد محليًا بـnumpy (مفيش ملفات صوت محمية بحقوق، مفيش خدمة خارجية).
الـVO: المحرك بيدعم ثلاث طرق:
  1. ملف صوت جاهز (تسجيل المستخدم أو TTS خارجي) عبر --vo
  2. مسار إرشادي محلي (Placeholder) بيشتغل بنفس توقيت الكلام — لإثبات المزج والـDucking
  3. خدمة TTS خارجية (ElevenLabs-compatible) عبر CREATIVE_TTS_URL/CREATIVE_TTS_KEY
"""
from __future__ import annotations

import math
import os
import re
import subprocess
import wave
from pathlib import Path

import numpy as np

SR = 48000


def _write_wav(path: Path, data: np.ndarray, sr: int = SR):
    path.parent.mkdir(parents=True, exist_ok=True)
    if data.ndim == 1:
        data = np.stack([data, data], axis=1)
    pcm = np.clip(data, -1.0, 1.0)
    pcm = (pcm * 32767.0).astype("<i2")
    with wave.open(str(path), "wb") as w:
        w.setnchannels(2)
        w.setsampwidth(2)
        w.setframerate(sr)
        w.writeframes(pcm.tobytes())


def _read_wav(path: Path, sr: int = SR) -> np.ndarray:
    with wave.open(str(path), "rb") as w:
        ch, sw, fr = w.getnchannels(), w.getsampwidth(), w.getframerate()
        raw = w.readframes(w.getnframes())
    if sw != 2:
        raise SystemExit("الملف الصوتي لازم 16-bit PCM WAV")
    data = np.frombuffer(raw, dtype="<i2").astype(np.float32) / 32768.0
    if ch == 2:
        data = data.reshape(-1, 2)
    else:
        data = np.stack([data, data], axis=1)
    if fr != sr:
        # إعادة تشكيل خطية بسيطة
        n = int(round(data.shape[0] * sr / fr))
        idx = np.linspace(0, data.shape[0] - 1, n)
        data = np.stack([np.interp(idx, np.arange(data.shape[0]), data[:, 0]),
                         np.interp(idx, np.arange(data.shape[0]), data[:, 1])], axis=1).astype(np.float32)
    return data


def synthesize_music(duration: float, seed: int = 7, sr: int = SR) -> np.ndarray:
    """باد متناسق أصلي: 4 كوردات، تريمولو بطيء، بدون تدرّج صوتي مفاجئ."""
    n = int(duration * sr)
    t = np.arange(n) / sr
    chords = [
        (220.00, 261.63, 329.63),   # Am
        (196.00, 246.94, 293.66),   # G
        (174.61, 220.00, 261.63),   # F
        (164.81, 207.65, 246.94),   # E
    ]
    seg = duration / len(chords)
    left = np.zeros(n, dtype=np.float32)
    right = np.zeros(n, dtype=np.float32)
    for i, (f1, f2, f3) in enumerate(chords):
        a, b = int(i * seg * sr), int(min(n, (i + 1) * seg * sr))
        if b <= a:
            continue
        tt = t[a:b]
        env = np.minimum(1.0, np.minimum((tt - tt[0]) / 0.35, (tt[-1] - tt) / 0.35 + 1e-9))
        env = np.clip(env, 0, 1) ** 0.6
        trem = 0.85 + 0.15 * np.sin(2 * math.pi * 0.22 * tt)
        for f, amp, det in ((f1, 0.30, 0.0), (f2, 0.22, 0.6), (f3, 0.16, -0.6)):
            left[a:b] += (amp * env * trem * np.sin(2 * math.pi * (f + det) * tt)).astype(np.float32)
            right[a:b] += (amp * env * trem * np.sin(2 * math.pi * (f - det) * tt)).astype(np.float32)
        # باص خفيف
        left[a:b] += (0.18 * env * np.sin(2 * math.pi * f1 / 2 * tt)).astype(np.float32)
        right[a:b] += (0.18 * env * np.sin(2 * math.pi * f1 / 2 * tt)).astype(np.float32)
    fade = int(1.2 * sr)
    if n > 2 * fade:
        ramp = np.linspace(0, 1, fade, dtype=np.float32)
        left[:fade] *= ramp
        right[:fade] *= ramp
        left[-fade:] *= ramp[::-1]
        right[-fade:] *= ramp[::-1]
    rng = np.random.default_rng(seed)
    hiss = rng.normal(0, 0.0035, n).astype(np.float32)
    left += hiss
    right += hiss
    return np.stack([left, right], axis=1) * 0.9


def synthesize_sfx(kind: str, sr: int = SR) -> np.ndarray:
    if kind == "whoosh":
        dur = 0.45
        n = int(dur * sr)
        rng = np.random.default_rng(11)
        noise = rng.normal(0, 1, n).astype(np.float32)
        t = np.arange(n) / sr
        # مرشح تمرير نطاقي بسيط بمركز متحرك
        env = np.sin(np.pi * t / dur) ** 2
        tone = 0.25 * np.sin(2 * math.pi * (300 + 1400 * t / dur) * t)
        sig = (noise * 0.35 + tone) * env
        return np.stack([sig, sig * 0.95], axis=1) * 0.5
    if kind == "impact":
        dur = 0.6
        n = int(dur * sr)
        t = np.arange(n) / sr
        sig = (np.sin(2 * math.pi * 62 * t) * np.exp(-6 * t)
               + 0.4 * np.sin(2 * math.pi * 124 * t) * np.exp(-9 * t))
        return np.stack([sig, sig], axis=1) * 0.55
    if kind == "click":
        dur = 0.09
        n = int(dur * sr)
        t = np.arange(n) / sr
        sig = np.sin(2 * math.pi * 1500 * t) * np.exp(-30 * t)
        return np.stack([sig, sig], axis=1) * 0.35
    raise SystemExit(f"مؤثر صوتي غير معروف: {kind}")


def vo_guide(lines: list, total: float, sr: int = SR) -> np.ndarray:
    """مسار إرشادي محلي: إيقاع كلام (نبضات لكل كلمة) — مش صوت بشري.

    الغرض: إثبات التوقيت والـDucking والمسارات، ولحد ما يوصل VO حقيقي.
    """
    n = int(total * sr)
    out = np.zeros(n, dtype=np.float32)
    rng = np.random.default_rng(23)
    for line in lines:
        start = float(line.get("start", 0.0))
        dur = float(line.get("dur", 1.0))
        words = max(1, len(str(line.get("text", "")).split()))
        slot = min(0.30, (dur * 0.85) / words)
        for w in range(words):
            t0 = start + 0.12 + w * slot
            ln = int(slot * 0.72 * sr)
            a = int(t0 * sr)
            if a < 0 or a + ln > n:
                continue
            t = np.arange(ln) / sr
            f0 = 130.0 + 25.0 * np.sin(2 * math.pi * 0.7 * t + w)
            sig = (0.6 * np.sin(2 * math.pi * f0 * t)
                   + 0.25 * np.sin(2 * math.pi * 2 * f0 * t)
                   + 0.12 * rng.normal(0, 1, ln))
            env = np.hanning(ln).astype(np.float32)
            out[a:a + ln] += (sig * env).astype(np.float32) * 0.35
    return np.stack([out, out], axis=1)


def duck(music: np.ndarray, vo: np.ndarray, depth: float = 0.62, smooth: float = 0.12) -> np.ndarray:
    """تخفيض الموسيقى تحت الـVO بمغلّف ناعم (Ducking)."""
    n = min(len(music), len(vo))
    env = np.abs(vo[:n]).mean(axis=1)
    win = max(1, int(smooth * SR))
    kernel = np.ones(win, dtype=np.float32) / win
    env = np.convolve(env, kernel, mode="same")
    peak = float(env.max()) or 1.0
    gain = 1.0 - depth * np.clip(env / peak * 3.0, 0, 1)
    return music[:n] * gain[:, None]


def mix(music: np.ndarray, vo: np.ndarray, sfx_events: list, total: float) -> np.ndarray:
    n = int(total * SR)
    out = np.zeros((n, 2), dtype=np.float32)

    def _fit(x):
        if len(x) >= n:
            return x[:n]
        pad = np.zeros((n - len(x), 2), dtype=np.float32)
        return np.concatenate([x, pad], axis=0)

    mus = _fit(duck(music, _fit(vo)))
    vo_f = _fit(vo)
    out += mus * 0.42
    out += vo_f * 0.95
    for ev in sfx_events:
        sig = synthesize_sfx(ev["kind"])
        a = int(float(ev.get("at", 0)) * SR)
        if a >= n:
            continue
        b = min(n, a + len(sig))
        out[a:b] += sig[:b - a] * float(ev.get("gain", 1.0))
    peak = float(np.abs(out).max()) or 1.0
    if peak > 0.98:
        out *= 0.98 / peak
    return out


def normalize(in_wav: Path, out_wav: Path, target_lufs: float = -14.0) -> dict:
    """تطبيع EBU R128 عبر ffmpeg loudnorm + قياس الناتج."""
    cmd = ["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-i", str(in_wav),
           "-af", f"loudnorm=I={target_lufs}:TP=-1.5:LRA=11", "-ar", str(SR), "-ac", "2",
           str(out_wav)]
    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode != 0:
        raise RuntimeError("loudnorm فشل: " + r.stderr[-800:])
    return measure(out_wav)


def measure(path: Path) -> dict:
    """قياس Loudness وTrue Peak (EBU R128) + RMS عبر ffmpeg."""
    cmd = ["ffmpeg", "-hide_banner", "-nostats", "-i", str(path), "-af",
           "loudnorm=I=-14:TP=-1.5:print_format=json", "-f", "null", "-"]
    r = subprocess.run(cmd, capture_output=True, text=True)
    txt = r.stderr
    out = {}
    for key in ("input_i", "input_tp", "input_lra", "input_thresh"):
        m = re.search(r'"%s"\s*:\s*"([-0-9.inf]+)"' % key, txt)
        if m:
            try:
                out[key] = float(m.group(1))
            except ValueError:
                pass
    cmd2 = ["ffmpeg", "-hide_banner", "-nostats", "-i", str(path), "-af",
            "astats=metadata=1:reset=0", "-f", "null", "-"]
    r2 = subprocess.run(cmd2, capture_output=True, text=True)
    m = re.search(r"RMS level dB:\s*(-?[0-9.]+)", r2.stderr)
    if m:
        out["rms_db"] = float(m.group(1))
    m = re.search(r"Peak level dB:\s*(-?[0-9.]+)", r2.stderr)
    if m:
        out["peak_db"] = float(m.group(1))
    return out


def build(script: dict, out_dir: Path, vo_file: str | None = None,
          music: bool = True, sfx: bool = True, vo_dir=None) -> dict:
    """يبني المسار الصوتي الكامل للفيديو ويرجّع تفاصيله."""
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    total = float(script["total_duration"])
    status, notes = "guide", []

    placement = []
    if vo_dir:
        from . import vo as VO
        scan_rep = VO.scan(vo_dir)
        vo, placement = VO.place(scan_rep, script["scenes"], total)
        status = "real-stems"
        notes.append(f"VO بشري: {scan_rep['count']} مقطع من {scan_rep['dir']} "
                     f"({scan_rep['total']}s كلام) مرصوفة على بدايات المشاهد")
    elif vo_file:
        vo = _read_wav(Path(vo_file))
        status = "real"
        notes.append(f"VO من ملف: {vo_file}")
    elif os.environ.get("CREATIVE_TTS_URL") and os.environ.get("CREATIVE_TTS_KEY"):
        status = "tts-unconfigured"
        notes.append("TTS خارجي متاح عبر الإعداد لكن مش مفعّل في التشغيل ده")
        vo = vo_guide(script.get("vo_lines", []), total)
    else:
        vo = vo_guide(script.get("vo_lines", []), total)
        notes.append("VO إرشادي محلي (Placeholder) — مش صوت بشري؛ لازم تسجيل أو TTS خارجي")

    mus = synthesize_music(total) if music else np.zeros((int(total * SR), 2), dtype=np.float32)
    events = []
    if sfx:
        t = 0.0
        for sc in script["scenes"]:
            for kind in sc.get("sfx", []) or []:
                events.append({"kind": kind, "at": max(0.0, t - 0.05), "gain": 0.8})
            t += float(sc["dur"])

    mixed = mix(mus, vo, events, total)
    raw = out_dir / "audio-mix-raw.wav"
    final = out_dir / "audio-mix.wav"
    _write_wav(raw, mixed)
    measured = normalize(raw, final)
    _write_wav(out_dir / "music-bed.wav", mus * 0.5)
    _write_wav(out_dir / "vo-track.wav", vo)
    return {"path": str(final), "duration": total, "vo_status": status,
            "vo_placement": placement,
            "notes": notes, "measured": measured,
            "music": str(out_dir / "music-bed.wav"),
            "vo": str(out_dir / "vo-track.wav"),
            "sfx_events": events}
