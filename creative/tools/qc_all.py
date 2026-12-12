# -*- coding: utf-8 -*-
"""qc_all.py — فحص شامل على مجلد تشغيل كامل، من غير رندر جديد.

بيقرا تقارير الهندسة اللي كل مقاس سجّلها (`layout/<fid>.json`) وملفات الفيديو،
وبيعيد كل فحوص الـQC على الموجود. الفايدة: مقاس يتعمل في تشغيل لوحده، والفحص
الشامل (توازي الحقول، لون العلامة، القص عند الكادر) بيتقال على كل المقاسات مع بعض.

    python3 -m creative.tools.qc_all --run out/demo-vo
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from creative import layout as LAY  # noqa: E402
from creative import qc as QC  # noqa: E402


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--run", default="out/creative")
    a = ap.parse_args(argv)
    run = Path(a.run)
    reports = []
    for f in sorted((run / "layout").glob("*.json")):
        reports += json.loads(f.read_text(encoding="utf-8"))
    if not reports:
        print("مفيش تقارير هندسة في المجلد — شغّل الفيديو الأول")
        return 2
    project = json.loads((run / "data" / "project.json").read_text(encoding="utf-8"))
    videos = {p.stem: json.loads(p.read_text(encoding="utf-8"))
              for p in sorted((run / "video").glob("*.json"))}
    rep = QC.Report()
    QC.check_layout(rep, reports)
    QC.check_marks_inside(rep, reports)
    QC.check_contrast(rep, reports)
    QC.check_collision(rep, reports)
    QC.check_balance(rep, reports)
    QC.check_field_parity(rep, reports)
    QC.check_palette_parity(rep, LAY.palette(project),
                            run / "static" if (run / "static").exists() else None)
    spec = {fid: LAY.format_spec(fid) for fid in videos}
    for fid, v in videos.items():
        QC.check_video(rep, v, {"w": spec[fid]["w"], "h": spec[fid]["h"],
                                "fps": v.get("fps", 30),
                                "duration": v.get("duration", 0)})
    analyses = {}
    for f in sorted((run / "layout").glob("*.json")):
        rows = json.loads(f.read_text(encoding="utf-8"))
        if not rows:
            continue
        fid = rows[0]["format"]
        cand = sorted((run / "video").glob(f"*-{fid}.mp4"))
        if not cand:
            continue
        wins = [(w[0], w[1], w[2]) for r in rows for w in (r.get("windows") or [])]
        if not wins:
            continue
        analyses[fid] = QC.analyze_video_frames(str(cand[0]), wins,
                                                fps=int(videos.get(fid, {}).get("fps", 30)))
    if analyses:
        QC.check_deadspace(rep, analyses)
    QC.check_formats(rep, videos, sorted(videos))
    mode = "sample"
    qc = rep.as_dict(mode)
    (run / "qc.json").write_text(json.dumps(qc, ensure_ascii=False, indent=2), encoding="utf-8")
    (run / "qc.md").write_text(rep.markdown(mode), encoding="utf-8")
    print(json.dumps({"checks": len(qc["checks"]),
                      "failed": len(qc["failures"]),
                      "warnings": len(qc["warnings"]),
                      "technical_pass": qc["technical_pass"],
                      "failures": qc["failures"][:5]}, ensure_ascii=False, indent=2))
    return 0 if qc["technical_pass"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
