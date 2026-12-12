# -*- coding: utf-8 -*-
"""vo.py — مسار الصوت البشري: مقاطع VO لكل مشهد، وإعادة توقيت الفيديو عليها.

الفكرة العملية: التسجيل البشري بيوصل مقاطع (scene-1.wav, scene-2.wav …). المقاطع
دي هي اللي بتحدد إيقاع الفيديو الحقيقي، مش العكس: مشهد أقصر من كلامه = كلام بيتقطع.
عشان كده المحرك:

  1. بيقرا المقاطع ويقيسها (بالصوت الفعلي من ffprobe، مش بتقدير).
  2. بيعيد توقيت المشاهد: مدة المشهد = max(المدة المخططة، مهلة + طول المقطع + ذيل).
  3. بيرصّ المقاطع على بدايات المشاهد الجديدة ويطلع مسار VO واحد.
  4. بيقول بصراحة أي مشهد اتطوّل، وأي مقطع زيادة مش مستخدم.

مفيش تخمين: لو عدد المقاطع مش مطابق لعدد المشاهد، أو مقطع ناقص، بيوقف بخطأ.
"""
from __future__ import annotations

import json
import re
import subprocess
from pathlib import Path

PAT = re.compile(r"scene-(\d+)([a-z]?)", re.IGNORECASE)


class VOError(RuntimeError):
    pass


def _dur(path: Path) -> float:
    r = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration",
                        "-of", "csv=p=0", str(path)], capture_output=True, text=True)
    if r.returncode != 0:
        raise VOError(f"مش قادر أقرا مقطع VO: {path} — {r.stderr.strip()[:200]}")
    try:
        return round(float(r.stdout.strip()), 3)
    except ValueError as exc:
        raise VOError(f"مدة غير مفهومة للمقطع {path}: {r.stdout!r}") from exc


def scan(vo_dir, limit: int | None = None) -> dict:
    """بيقرا مجلد المقاطع: scene-<رقم>[حرف].wav — الحرف = نسخة بديلة (take)."""
    d = Path(vo_dir)
    if not d.exists():
        raise VOError(f"مجلد VO مش موجود: {d}")
    found: dict = {}
    for p in sorted(d.glob("*.wav")):
        m = PAT.search(p.name)
        if not m:
            continue
        idx, take = int(m.group(1)), m.group(2).lower()
        found.setdefault(idx, {})[take] = p
    if not found:
        raise VOError(f"مفيش مقاطع VO بأسماء scene-<رقم>.wav في {d}")
    stems, alternates = [], []
    for idx in sorted(found):
        takes = found[idx]
        pick = takes.get("") or takes[sorted(takes)[0]]
        stems.append({"scene": idx, "file": str(pick), "name": pick.name, "dur": _dur(pick)})
        for t, p in sorted(takes.items()):
            if p != pick:
                alternates.append({"scene": idx, "take": t, "file": str(p),
                                   "dur": _dur(p)})
    if limit:
        stems = stems[:limit]
    return {"dir": str(d), "count": len(stems), "stems": stems,
            "alternates": alternates,
            "total": round(sum(s["dur"] for s in stems), 3)}


def retime(scenes: list, stems: dict, lead: float = 0.15, tail: float = 0.35) -> dict:
    """بيعيد توقيت المشاهد على مقاطع VO. بيرجّع المشاهد الجديدة + تقرير الفرق."""
    st = stems["stems"]
    if len(st) != len(scenes):
        raise VOError(f"عدد مقاطع VO ({len(st)}) مش مطابق لعدد المشاهد ({len(scenes)}) "
                      f"— لازم مقطع لكل مشهد، مش هخمّن.")
    out, rows = [], []
    for sc, stem in zip(scenes, st):
        planned = float(sc["dur"])
        need = round(lead + stem["dur"] + tail, 3)
        new = dict(sc)
        new["dur"] = max(planned, need)
        new["vo_file"] = stem["file"]
        new["vo_dur"] = stem["dur"]
        out.append(new)
        rows.append({"scene": stem["scene"], "planned": planned, "vo": stem["dur"],
                     "final": new["dur"], "extended": round(new["dur"] - planned, 3)})
    total = round(sum(r["final"] for r in rows), 3)
    return {"scenes": out, "rows": rows, "total": total,
            "extended_total": round(total - sum(r["planned"] for r in rows), 3),
            "lead": lead, "tail": tail}


def place(stems: dict, scenes: list, total: float, sr: int = 48000):
    """بيرصّ المقاطع على بدايات المشاهد ويرجّع مسار VO أحادي بعرض المدة الكلية."""
    import numpy as np
    from .audio import _read_wav
    n = int(round(total * sr))
    out = np.zeros(n, dtype=np.float32)
    t, rows = 0.0, []
    for sc, stem in zip(scenes, stems["stems"]):
        data = _read_wav(Path(stem["file"]), sr)
        mono = data.mean(axis=1) if data.ndim > 1 else data
        start = int(round((t + 0.15) * sr))
        end = min(n, start + len(mono))
        if end > start:
            out[start:end] += mono[:end - start].astype(np.float32)
        rows.append({"scene": stem["scene"], "at": round(t + 0.15, 3),
                     "vo_dur": stem["dur"], "scene_dur": round(float(sc["dur"]), 3),
                     "overrun": round(max(0.0, stem["dur"] - (float(sc["dur"]) - 0.15)), 3)})
        t += float(sc["dur"])
    return np.stack([out, out], axis=1), rows


def report_md(scan_rep: dict, rt: dict) -> str:
    lines = ["## مسار VO البشري", "",
             f"- المجلد: `{scan_rep['dir']}` · المقاطع: {scan_rep['count']} · "
             f"إجمالي الصوت: {scan_rep['total']} ثانية",
             "", "| مشهد | مقطع | طول الكلام | المدة المخططة | المدة النهائية | الإطالة |",
             "|---|---|---|---|---|---|"]
    for r in rt["rows"]:
        lines.append(f"| {r['scene']} | {r['vo']}s | {r['planned']}s | {r['final']}s | "
                     f"+{r['extended']}s |")
    lines += ["", f"إجمالي الفيديو بعد إعادة التوقيت: {rt['total']}s "
                  f"(+{rt['extended_total']}s عن المخطط)."]
    if scan_rep["alternates"]:
        alts = ", ".join(f"scene-{a['scene']}{a['take']} ({a['dur']}s)" for a in scan_rep["alternates"])
        lines.append(f"مقاطع بديلة مش مستخدمة: {alts}.")
    return "\n".join(lines) + "\n"


def lines_for_script(script: dict) -> list:
    """سطور VO لكل مشهد من السكربت، بالترتيب اللي محرك المونتاج بيتوقعه."""
    out = []
    for i, sc in enumerate(script["scenes"], start=1):
        out.append({"scene": i, "text": str(sc.get("vo") or "").strip(),
                    "planned": round(float(sc["dur"]), 3)})
    return out


def write_lines(script: dict, out_dir) -> dict:
    """بيكتب سطر لكل مشهد كملف نصي — عشان يتولّد منه مقطع بنفس النص بالظبط."""
    d = Path(out_dir)
    d.mkdir(parents=True, exist_ok=True)
    rows = lines_for_script(script)
    for r in rows:
        (d / f"scene-{r['scene']}.txt").write_text(r["text"] + "\n", encoding="utf-8")
    plan = {"scenes": rows, "total_planned": round(sum(r["planned"] for r in rows), 3),
            "naming": "scene-<رقم>.wav في مجلد واحد، ثم --vo-dir على المجلد ده",
            "match_guaranteed": "النص المسموع هو نفسه نص السكربت، فالمطابقة مضمونة بالبناء"}
    (d / "vo-plan.json").write_text(json.dumps(plan, ensure_ascii=False, indent=2),
                                    encoding="utf-8")
    return plan
