# -*- coding: utf-8 -*-
"""verify_all.py — تحقق واحد شامل: اختبارات + 52 تركيبة + عينة إنتاج.

    python3 -m creative.tools.verify_all            # كل حاجة
    python3 -m creative.tools.verify_all --fast     # من غير العينة الكاملة
"""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
BASELINE = ROOT / "creative" / "tests" / "baseline-52.json"


def run(cmd, label):
    print(f"\n=== {label} ===")
    r = subprocess.run(cmd, cwd=str(ROOT), capture_output=True, text=True)
    tail = (r.stdout + r.stderr).strip().splitlines()[-6:]
    for line in tail:
        print("  " + line)
    return r.returncode == 0, r


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--fast", action="store_true", help="من غير عينة الإنتاج الكاملة")
    a = ap.parse_args(argv)
    results = {}

    ok, _ = run([sys.executable, "-m", "unittest", "discover", "-s", "engine/tests", "-t", "."],
                "اختبارات المحرك القديم")
    results["engine_tests"] = ok

    ok, _ = run([sys.executable, "-m", "unittest", "discover", "-s", "creative/tests", "-t", "."],
                "اختبارات النظام الجديد")
    results["creative_tests"] = ok

    if BASELINE.exists():
        ok, r = run([sys.executable, "-m", "creative.tools.render_matrix",
                     "--diff", str(BASELINE)], "52 تركيبة مقابل خط الأساس")
        results["matrix_identical"] = ok
    else:
        print("\n⚠ خط أساس الـ52 مش موجود — اتخطى")
        results["matrix_identical"] = None

    ok, _ = run([sys.executable, "-m", "creative.typography"], "تدقيق مكتبة الخطوط")
    results["typography_audit"] = ok

    if not a.fast:
        ok, _ = run([sys.executable, "-m", "creative", "demo", "--out", "out/verify",
                     "--formats", "9x16,4x5,1x1,16x9"], "عينة إنتاج كاملة")
        results["demo"] = ok
        qc = Path("out/verify/qc.json")
        if qc.exists():
            data = json.loads(qc.read_text(encoding="utf-8"))
            print(f"\nQC: سليم تقنيًا = {data['technical_pass']} · إخفاقات = {data['failures']}")

    print("\n=== الخلاصة ===")
    for k, v in results.items():
        mark = "✔" if v else ("—" if v is None else "✖")
        print(f"  {mark} {k}")
    return 0 if all(v in (True, None) for v in results.values()) else 1


if __name__ == "__main__":
    sys.exit(main())
