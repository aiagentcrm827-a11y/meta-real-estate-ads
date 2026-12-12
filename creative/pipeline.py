# -*- coding: utf-8 -*-
"""pipeline.py — التشغيل الكامل:
بيانات المشروع → حقائق → زوايا → سيناريوهات → ستوري بورد → أصول → تصميمات + فيديو → QC → تقرير
"""
from __future__ import annotations

import json
import shutil
import subprocess
import time
from pathlib import Path

from . import angles as A
from . import assets as AST
from . import audio as AUD
from . import layout as LAY
from . import qc as QC
from . import script as SCR
from . import storyboard as SB
from . import video as VID
from . import vo as VO
from .facts import Facts

ROOT = Path(__file__).resolve().parent.parent
ALL_FORMATS = ("9x16", "4x5", "1x1", "16x9")
BADGE = {"sample": "بيانات تجريبية", "preview": "بيانات غير مؤكدة — معاينة"}


def detect_mode(project: dict, facts: Facts) -> str:
    prov = project.get("provenance") or {}
    if prov.get("demo_data"):
        return "sample"
    if facts.numbers_confirmed:
        return "final"
    return "preview"


def _dump(path: Path, obj):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(obj, ensure_ascii=False, indent=2), encoding="utf-8")


def _static(project_path: Path, out: Path, mode: str) -> dict:
    """التصميمات الثابتة عبر المحرك الحالي نفسه (engine/preflight.py)."""
    cmd = ["python3", str(ROOT / "engine" / "preflight.py"), str(project_path),
           "--out", str(out)]
    if mode != "final":
        cmd.append("--preview")
    r = subprocess.run(cmd, cwd=str(ROOT), capture_output=True, text=True)
    summary = out / "summary.json"
    data = {}
    if summary.exists():
        data = json.loads(summary.read_text(encoding="utf-8"))
    return {"returncode": r.returncode, "stdout": r.stdout.strip()[-1500:],
            "stderr": r.stderr.strip()[-800:], "summary": data,
            "files": sorted(p.name for p in out.glob("*") if p.is_file())}


def run(project_path, out_dir="out/creative", formats=("9x16", "4x5", "1x1"),
        angle_index=0, make_static=True, make_video=True, vo=None, fps=30, crf=19,
        render_stills=True, vo_dir=None, do_qc=True) -> dict:
    t0 = time.time()
    project_path = Path(project_path)
    project = json.loads(project_path.read_text(encoding="utf-8"))
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)

    facts = Facts.from_project(project, str(project_path))
    mode = detect_mode(project, facts)
    _dump(out / "facts.json", facts.as_dict())
    (out / "facts.md").write_text(facts.report_md(), encoding="utf-8")

    # 1) الزوايا
    ang = A.generate(facts)
    _dump(out / "angles.json", ang)
    (out / "angles.md").write_text(_angles_md(ang), encoding="utf-8")

    # 2) السيناريوهات + الستوري بورد
    scripts = SCR.build_all(ang, facts, limit=max(1, len(ang["angles"])))
    _dump(out / "scripts.json", scripts)
    stories = []
    for sc in scripts:
        story = SB.enrich(sc)
        problems = SB.validate(story)
        story["validation"] = problems
        stories.append(story)
        (out / f"storyboard-{story['angle_id']}.md").write_text(
            SB.markdown(story, facts, next((a for a in ang["angles"]
                                            if a["id"] == story["angle_id"]), None)),
            encoding="utf-8")
    _dump(out / "storyboards.json", stories)

    chosen_angle = ang["angles"][angle_index]
    chosen = stories[angle_index]

    # 2ب) صوت بشري حقيقي: المقاطع هي اللي بتحدد توقيت المشاهد
    vo_scan, vo_retime = None, None
    if vo_dir:
        vo_scan = VO.scan(vo_dir)
        vo_retime = VO.retime(chosen["scenes"], vo_scan)
        chosen = dict(chosen, scenes=vo_retime["scenes"], total_duration=vo_retime["total"])
        stories[angle_index] = chosen
        _dump(out / "vo.json", {"scan": vo_scan, "retime": vo_retime})
        (out / "vo.md").write_text(VO.report_md(vo_scan, vo_retime), encoding="utf-8")

    # 3) الأصول
    assets = AST.resolve(project)
    _dump(out / "assets.json", assets.as_dict())
    shots, photo_dir = AST.shots_map(project)

    # 4) التصميمات الثابتة
    static = {"skipped": True}
    if make_static:
        static = _static(project_path, out / "static", mode)

    # 5) الفيديو
    badge = BADGE.get(mode)
    video_results, layout_reports, res_rows = {}, [], []
    audio_info = None
    if make_video:
        audio_info = AUD.build(chosen, out / "audio", vo_file=vo, vo_dir=vo_dir)
        for fid in formats:
            spec = LAY.format_spec(fid)
            params = LAY.format_params(project, facts, fid, shots, photo_dir)
            params["_comp_map"] = {c: LAY.comp_for(fid, c) for c in
                                   ("band-up", "band-low", "hero-card", "side-block",
                                    "inset-frame", "stat-row", "split-stack")}
            renderer = VID.FrameRenderer(params, chosen["scenes"], fps=fps,
                                         logo_path=assets.by_role("logo")["path"],
                                         demo_badge=badge)
            windows = []
            t_cursor = 0.0
            for pr in renderer.prep:
                p_ = pr["lay"]["panel"]
                # نطاق القياس = البلوك مقصوص على المساحة الآمنة (شريط UI مش مساحة تصميم)
                cy0 = max(p_[1], spec["safe"]["top"])
                cy1 = min(p_[3], renderer.H - spec["safe"]["bottom"])
                cx0 = max(p_[0], spec["safe"]["side"])
                cx1 = min(p_[2], renderer.W - spec["safe"]["side"])
                if cy1 - cy0 < 40 or cx1 - cx0 < 40:
                    cy0, cy1, cx0, cx1 = p_[1], p_[3], p_[0], p_[2]
                rect = (cx0 / renderer.W, cy0 / renderer.H,
                        cx1 / renderer.W, cy1 / renderer.H)
                windows.append((t_cursor, t_cursor + float(pr["sc"]["dur"]), [rect]))
                t_cursor += float(pr["sc"]["dur"])
                layout_reports.append({
                    "format": fid, "scene": pr["sc"]["id"], "w": renderer.W,
                    "h": renderer.H, "safe": spec["safe"], "ink": _hex(pr["ink"]),
                    "fill": _hex(pr["fill"]), "ink_box": list(pr["ink_box"] or []),
                    "elements": pr["elements"], "panel": list(p_),
                    "overflow": pr["marks"].get("__overflow__") or [],
                })
            _dump(out / "layout" / f"{fid}.json",
                  [dict(lr, windows=windows) for lr in layout_reports
                   if lr["format"] == fid])
            target = out / "video" / f"{project['project'].get('slug', 'project')}-{fid}.mp4"
            video_results[fid] = renderer.render(target, audio=audio_info["path"],
                                                 crf=crf)
            video_results[fid]["format"] = fid
            video_results[fid]["label"] = spec["label"]
            # إطار معاينة
            prev = out / "video" / f"preview-{fid}.png"
            renderer.frame(int(renderer.frame_count * 0.45)).save(prev)
            res_rows.append(_resolution_row(fid, renderer))
            video_results[fid]["preview_frame"] = str(prev)
            video_results[fid]["frame_analysis"] = QC.analyze_video_frames(
                target, windows, fps=fps)
            _dump(out / "video" / f"{fid}.json", video_results[fid])

    # 6) QC
    if not do_qc:
        _dump(out / "manifest.json", {"mode": mode, "formats": list(video_results),
                                      "qc": "skipped"})
        return {"mode": mode, "angle": chosen_angle["id"], "formats": list(video_results),
                "duration": chosen.get("total_duration"),
                "elapsed_seconds": round(time.time() - t0, 1),
                "qc": {"technical_pass": None, "skipped": True}}
    rep = QC.Report()
    QC.check_copy(rep, facts, chosen_angle, chosen)
    if layout_reports:
        QC.check_layout(rep, layout_reports)
        QC.check_marks_inside(rep, layout_reports)
        QC.check_contrast(rep, layout_reports)
        QC.check_collision(rep, layout_reports)
        QC.check_balance(rep, layout_reports)
        QC.check_field_parity(rep, layout_reports)
        QC.check_palette_parity(rep, LAY.palette(project),
                                out / "static" if make_static else None)
    QC.check_assets(rep, assets)
    if make_video:
        font_rel = LAY.font_file(project)
        fam = ((project.get("brand") or {}).get("fonts") or {}).get("display") or "Cairo"
        QC.check_typography(rep, Path(LAY.ROOT) / "engine" / "assets" / "fonts" / font_rel, fam)
    if video_results:
        QC.check_resolution(rep, res_rows)
        for fid in formats:
            QC.check_video(rep, video_results[fid],
                           {"w": LAY.format_spec(fid)["w"], "h": LAY.format_spec(fid)["h"],
                            "fps": fps, "duration": chosen["total_duration"]})
        QC.check_deadspace(rep, {f: video_results[f]["frame_analysis"] for f in formats})
        QC.check_audio(rep, audio_info)
    QC.check_formats(rep, video_results, list(formats) if make_video else [])
    QC.check_confirmation(rep, facts, mode)
    qc_dict = rep.as_dict(mode)
    _dump(out / "qc.json", qc_dict)
    (out / "qc-report.md").write_text(rep.markdown(mode), encoding="utf-8")

    manifest = {
        "project": project.get("project"),
        "mode": mode,
        "source": str(project_path),
        "angle": chosen_angle["id"],
        "formats": list(formats),
        "duration": chosen["total_duration"],
        "fps": fps,
        "elapsed_seconds": round(time.time() - t0, 1),
        "facts_missing": facts.missing,
        "facts_warnings": facts.warnings,
        "assets": assets.as_dict(),
        "static": {"returncode": static.get("returncode"),
                   "files": static.get("files", [])},
        "video": video_results,
        "audio": {k: v for k, v in (audio_info or {}).items() if k != "sfx_events"},
        "qc": {"technical_pass": qc_dict["technical_pass"],
               "release_ok": qc_dict["release_ok"],
               "failures": qc_dict["failures"], "warnings": qc_dict["warnings"]},
        "storyboards": [{"angle": s["angle_id"], "problems": s["validation"]} for s in stories],
        "created": time.strftime("%Y-%m-%dT%H:%M:%S"),
    }
    _dump(out / "manifest.json", manifest)
    (out / "report.md").write_text(_report_md(manifest, rep, facts, chosen, ang),
                                   encoding="utf-8")
    return manifest


def _resolution_row(fmt_id: str, renderer) -> dict:
    """أسوأ تكبير في المقاس ده (على كل المشاهد)."""
    src = renderer.src_size
    worst_up, worst_vis = 1.0, 1.0
    for pr in renderer.prep:
        rects = pr["lay"].get("photo") or []
        if not rects:
            continue
        up, vis = VID.photo_metrics(rects[0], src)
        if up > worst_up:
            worst_up, worst_vis = up, vis
    return {"format": fmt_id, "upscale": worst_up, "visible": worst_vis,
            "src": list(src) if src else None}


def _hex(rgb):
    return "#%02X%02X%02X" % tuple(int(x) for x in rgb[:3])


def _angles_md(ang: dict) -> str:
    rows = ["# الزوايا التسويقية", "", f"عدد الزوايا: {ang['count']}", "",
            "| # | الزاوية | Hook | العنوان | الجمهور | الاعتراض |", "|---|---|---|---|---|---|"]
    for i, a in enumerate(ang["angles"], 1):
        rows.append(f"| {i} | {a['name']} | {a['hook']} | {a['headline']} | "
                    f"{a['audience']} | {a['objection']} |")
    rows += ["", "## نصوص الإعلان", ""]
    for a in ang["angles"]:
        rows += [f"### {a['name']} (`{a['id']}`)", "",
                 f"- Primary Text: {a['primary_text']}",
                 f"- Headline: {a['headline']}",
                 f"- Description: {a['description']}",
                 f"- CTA: {a['cta']}", ""]
    if ang["skipped"]:
        rows += ["## زوايا مستبعدة", ""] + [f"- `{s['id']}`: {s['reason']}" for s in ang["skipped"]]
    return "\n".join(rows) + "\n"


def _report_md(manifest, rep, facts, story, ang) -> str:
    v = manifest["video"]
    lines = ["# تقرير تشغيل نظام الإنتاج الإبداعي", "",
             f"- المشروع: {manifest['project'].get('name')}",
             f"- الوضع: `{manifest['mode']}`",
             f"- الزاوية: `{manifest['angle']}`",
             f"- المدة: {manifest['duration']}ث @ {manifest['fps']}fps",
             f"- الزمن الكلي: {manifest['elapsed_seconds']}ث", ""]
    lines += ["## المخرجات", ""]
    if v:
        lines += ["| المقاس | الملف | المدة | الحجم |", "|---|---|---|---|"]
        for fid, r in v.items():
            lines.append(f"| {fid} ({r['label']}) | `{r['path']}` | {r['duration']}ث | "
                         f"{r['size_bytes'] // 1024}KB |")
    else:
        lines.append("- مفيش فيديو في التشغيل ده")
    if manifest["static"].get("files"):
        lines += ["", "## تصميمات ثابتة", ""] + [f"- `{f}`" for f in manifest["static"]["files"]]
    lines += ["", "## الحقائق الناقصة", ""]
    lines += [f"- `{k}`" for k in manifest["facts_missing"]] or ["- لا يوجد"]
    lines += ["", "## تحذيرات البيانات", ""]
    lines += [f"- {w}" for w in manifest["facts_warnings"]] or ["- لا يوجد"]
    lines += ["", rep.markdown(manifest["mode"])]
    return "\n".join(lines) + "\n"


def remux(run_dir="out/creative", vo=None, keep_backup: bool = True) -> dict:
    """يعيد تركيب الصوت على MP4 موجود من غير ما يعيد رندر الفيديو.

    الاستخدام: أول ما يوصل تسجيل VO جاهز، بنستبدل المسار الصوتي بس.
    """
    import shutil
    run_dir = Path(run_dir)
    manifest_path = run_dir / "manifest.json"
    if not manifest_path.exists():
        raise SystemExit(f"مفيش manifest في {run_dir} — شغّل run الأول")
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    stories = json.loads((run_dir / "storyboards.json").read_text(encoding="utf-8"))
    audio = AUD.build(stories[0], run_dir / "audio", vo_file=vo)
    results = {}
    for fid, info in (manifest.get("video") or {}).items():
        src = Path(info["path"])
        if not src.exists():
            continue
        tmp = src.with_suffix(".remux.mp4")
        cmd = ["ffmpeg", "-hide_banner", "-loglevel", "error", "-y",
               "-i", str(src), "-i", audio["path"],
               "-map", "0:v:0", "-map", "1:a:0", "-c:v", "copy",
               "-c:a", "aac", "-b:a", "192k", "-ar", "48000",
               "-t", f"{float(info['duration']):.3f}", "-movflags", "+faststart", str(tmp)]
        r = subprocess.run(cmd, capture_output=True, text=True)
        if r.returncode != 0:
            results[fid] = {"ok": False, "error": r.stderr.strip()[-300:]}
            continue
        if keep_backup:
            shutil.copy2(src, src.with_suffix(".silent-backup.mp4"))
        tmp.replace(src)
        results[fid] = {"ok": True, "path": str(src), "size_bytes": src.stat().st_size}
    manifest["audio"] = {k: v for k, v in audio.items() if k != "sfx_events"}
    manifest["remux"] = {"vo": vo, "results": {k: v.get("ok") for k, v in results.items()}}
    _dump(manifest_path, manifest)
    return {"audio": manifest["audio"], "videos": results}
