#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""تشغيل الفحص على مشروع من سطر الأوامر بدون رندر.

    python3 scripts/validate-project.py projects/example/project.json

كود الخروج: 0 = جاهز للإنتاج، 1 = فيه فشل، 2 = ملف مش موجود.
"""
import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "engine"))

import config  # noqa: E402
import validator  # noqa: E402


def main():
    ap = argparse.ArgumentParser(description="فحص مشروع عقاري قبل الإنتاج")
    ap.add_argument("project")
    ap.add_argument("--design", default=None)
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()

    p = Path(a.project)
    if not p.exists():
        print(f"ملف المشروع مش موجود: {p}", file=sys.stderr)
        return 2

    rep = validator.validate(config.load(p), config.load_design(a.design), ROOT)
    d = rep.as_dict()

    if a.json:
        print(json.dumps(d, ensure_ascii=False, indent=2))
    else:
        icon = {"pass": "OK", "warn": "!!", "fail": "XX", "skip": "--"}
        print(f"\nمشروع: {p}")
        print(f"جاهز للإنتاج: {'نعم' if d['production_ready'] else 'لا'}\n")
        for c in d["checks"]:
            print(f"[{icon.get(c['status'], '?')}] {c['check']}: {c['detail']}")
            if c["status"] in ("fail", "warn"):
                print(f"      الطريقة: {c['how']}")
        cnt = d["counts"]
        print(f"\nالمجموع: {cnt.get('pass', 0)} ناجح · {cnt.get('warn', 0)} تحذير · "
              f"{cnt.get('fail', 0)} فشل · {cnt.get('skip', 0)} متخطى")

    return 0 if d["production_ready"] else 1


if __name__ == "__main__":
    sys.exit(main())
