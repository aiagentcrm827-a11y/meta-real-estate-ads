# -*- coding: utf-8 -*-
"""cli.py — أوامر التشغيل."""
from __future__ import annotations

import argparse
import json
from pathlib import Path

from . import angles as A
from . import demo as DEMO
from . import pipeline
from . import script as SCR
from .facts import Facts


def main(argv=None):
    ap = argparse.ArgumentParser(prog="creative", description="نظام الإنتاج الإبداعي")
    sub = ap.add_subparsers(dest="cmd", required=True)

    r = sub.add_parser("run", help="تشغيل كامل على مشروع")
    r.add_argument("--project", required=True)
    r.add_argument("--out", default="out/creative")
    r.add_argument("--formats", default="9x16,4x5,1x1")
    r.add_argument("--angle", type=int, default=0, help="ترتيب الزاوية (0 = الأولى)")
    r.add_argument("--no-static", action="store_true")
    r.add_argument("--no-video", action="store_true")
    r.add_argument("--vo", default=None, help="ملف VO جاهز (wav)")
    r.add_argument("--vo-dir", default=None,
                   help="مجلد مقاطع VO لكل مشهد (scene-1.wav …) — بيعيد توقيت المشاهد")
    r.add_argument("--fps", type=int, default=30)
    r.add_argument("--crf", type=int, default=19)
    r.add_argument("--no-qc", action="store_true", help="رندر بس، والفحص في خطوة تانية")

    a = sub.add_parser("angles", help="توليد الزوايا فقط")
    a.add_argument("--project", required=True)
    a.add_argument("--out", default=None)

    f = sub.add_parser("facts", help="حقائق المشروع فقط")
    f.add_argument("--project", required=True)

    m = sub.add_parser("mux", help="إعادة تركيب صوت VO على MP4 موجود")
    m.add_argument("--run", default="out/creative")
    m.add_argument("--vo", default=None,
                   help="ملف WAV فيه الصوت (من غيره: المسار الإرشادي)")

    v = sub.add_parser("vo-lines", help="سطور VO لكل مشهد (نص جاهز للتسجيل)")
    v.add_argument("--project", default=None, help="مشروع؛ من غيره بيانات العينة")
    v.add_argument("--angle", type=int, default=0)
    v.add_argument("--out", default="out/vo-lines")

    d = sub.add_parser("demo", help="عينة كاملة من بيانات تجريبية")
    d.add_argument("--out", default="out/demo")
    d.add_argument("--formats", default="9x16,4x5,1x1")
    d.add_argument("--vo", default=None)
    d.add_argument("--vo-dir", default=None)
    d.add_argument("--fps", type=int, default=30)
    d.add_argument("--no-qc", action="store_true")
    d.add_argument("--no-static", action="store_true")
    d.add_argument("--no-video", action="store_true")

    args = ap.parse_args(argv)
    if args.cmd == "run":
        fmts = tuple(x.strip() for x in args.formats.split(",") if x.strip())
        m = pipeline.run(args.project, args.out, formats=fmts, angle_index=args.angle,
                         make_static=not args.no_static, make_video=not args.no_video,
                         vo=args.vo, fps=args.fps, crf=args.crf, vo_dir=args.vo_dir,
                         do_qc=not args.no_qc)
        print(json.dumps({k: m[k] for k in ("mode", "angle", "formats", "duration",
                                            "elapsed_seconds", "qc")},
                         ensure_ascii=False, indent=2))
        return 0
    if args.cmd == "angles":
        facts = Facts.load(args.project)
        res = A.generate(facts)
        print(json.dumps(res, ensure_ascii=False, indent=2))
        return 0
    if args.cmd == "facts":
        facts = Facts.load(args.project)
        print(facts.report_md())
        return 0
    if args.cmd == "vo-lines":
        from . import vo as VO
        if args.project:
            facts = Facts.load(args.project)
        else:
            import tempfile
            facts = Facts.load(DEMO.write_project(Path(tempfile.mkdtemp()) / "data"))
        ch = SCR.build_script(A.generate(facts)["angles"][args.angle], facts)
        print(json.dumps(VO.write_lines(ch, args.out), ensure_ascii=False, indent=2))
        return 0
    if args.cmd == "mux":
        out = pipeline.remux(args.run, args.vo)
        print(json.dumps(out, ensure_ascii=False, indent=2)[:1500])
        return 0
    if args.cmd == "demo":
        m = DEMO.run(args.out, formats=tuple(x.strip() for x in args.formats.split(",")),
                     vo=args.vo, make_static=not args.no_static,
                     make_video=not args.no_video, vo_dir=args.vo_dir, fps=args.fps,
                     do_qc=not args.no_qc)
        print(json.dumps({k: m[k] for k in ("mode", "angle", "formats", "duration",
                                            "elapsed_seconds", "qc")},
                         ensure_ascii=False, indent=2))
        return 0
    return 2
