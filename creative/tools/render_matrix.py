# -*- coding: utf-8 -*-
"""render_matrix.py — يرندر كل قالب × كل مقاس ويسجّل sha256 لكل صورة.

الغرض: إثبات إن أي تغيير في النظام ما بيغيّرش مخرجات القوالب الحالية ولا بايت.

    python3 -m creative.tools.render_matrix --out /tmp/matrix-after.json
    python3 -m creative.tools.render_matrix --diff /tmp/matrix-before.json
"""
from __future__ import annotations

import argparse
import hashlib
import json
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def templates():
    tpl = sorted(ROOT.glob("templates/*/*/design.json"))
    default = ROOT / "engine" / "templates" / "design-template.json"
    return ([default] if default.exists() else []) + tpl


PROJECT = "projects/example/project.json"


def render_all(out_dir: Path, project: str = PROJECT) -> dict:
    """كل تصميم × كل مقاس، بدمج نفس بيانات المشروع — عبر preflight (المسار الرسمي)."""
    out_dir.mkdir(parents=True, exist_ok=True)
    hashes = {}
    for tpl in templates():
        name = str(tpl.relative_to(ROOT)).replace("/", "__")
        target = out_dir / name
        r = subprocess.run([sys.executable, str(ROOT / "engine" / "preflight.py"), project,
                            "--design", str(tpl), "--out", str(target), "--preview"],
                           cwd=str(ROOT), capture_output=True, text=True)
        if r.returncode not in (0, 1):
            hashes[name + ":ERROR"] = r.stderr.strip()[-300:]
            continue
        for png in sorted(target.glob("*.png")):
            hashes[f"{name}/{png.name}"] = hashlib.sha256(png.read_bytes()).hexdigest()
    return hashes


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=None, help="ملف JSON لبصمات التشغيل الحالي")
    ap.add_argument("--diff", default=None, help="ملف بصمات سابق للمقارنة")
    ap.add_argument("--keep", default=None, help="مجلد الرندر (افتراضي: مؤقت)")
    a = ap.parse_args(argv)
    work = Path(a.keep) if a.keep else Path(tempfile.mkdtemp(prefix="matrix-"))
    current = render_all(work)
    if a.out:
        Path(a.out).write_text(json.dumps(current, indent=2, sort_keys=True), encoding="utf-8")
    print(f"عدد الصور: {len(current)}")
    if a.diff:
        base = json.loads(Path(a.diff).read_text(encoding="utf-8"))
        added = sorted(set(current) - set(base))
        removed = sorted(set(base) - set(current))
        changed = sorted(k for k in base if k in current and base[k] != current[k])
        print(f"متطابق: {len(set(base) & set(current)) - len(changed)}")
        print(f"متغير: {len(changed)} · جديد: {len(added)} · ناقص: {len(removed)}")
        for k in changed[:10]:
            print("  ✖", k)
        for k in removed[:10]:
            print("  −", k)
        for k in added[:10]:
            print("  +", k)
        if changed or added or removed:
            return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
