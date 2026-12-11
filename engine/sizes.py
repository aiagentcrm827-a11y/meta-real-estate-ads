#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""sizes.py — غلاف رفيع: بيقرا نفس params/okardia.json اللي بيقراه القالب والفيديو.

مصدر واحد للحقيقة: ملف بارامترات واحد (schema القالب) فيه المحتوى والصور
ونقاط التركيز والمساحات الآمنة، وبيطلع منه:
  • الصور الثابتة بأي مقاس (عبر stills.py والتركيبات السبع)
  • الفيديو (في Remotion من نفس الملف)

الاستخدام:
    python3 engine/sizes.py params/okardia.json --out out-sizes
    python3 engine/sizes.py params/okardia.json --only 1x1

مفيش أي رقم أو نص جوّه الكود: كل حاجة من الملف.
"""
import argparse
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import stills  # noqa: E402


def main():
    ap = argparse.ArgumentParser(description="كل مقاسات ميتا من نفس ملف البارامترات")
    ap.add_argument("params", help="params/okardia.json")
    ap.add_argument("--out", default="out-sizes")
    ap.add_argument("--only", default=None, help="مقاس واحد بالاسم (9x16 / 4x5 / 1x1 / 16x9)")
    ap.add_argument("--fonts-dir", default=str(HERE.parent / "assets" / "fonts"))
    ap.add_argument("--photo-dir", default=str(HERE.parent / "assets"))
    a = ap.parse_args()

    p = json.loads(Path(a.params).read_text(encoding="utf-8"))
    p["_fonts_dir"] = a.fonts_dir
    p["_photo_dir"] = a.photo_dir
    if "stills" not in p:
        raise SystemExit("الملف مفيهوش مفتاح stills — استخدم params/okardia.json")

    st = stills.Stills(p)
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    rep = []
    for spec in p["stills"]:
        if a.only and spec["id"] != a.only:
            continue
        im, b = st.render(dict(spec))
        f = out / f"{p['name']}-{spec['id']}.png"
        im.save(f)
        bb = st.marks.get("headline") or [0, 0, 0, 0]
        W, H, sf = spec["w"], spec["h"], spec["safe"]
        rep.append({
            "id": spec["id"], "file": str(f), "comp": spec["comp"], "k": b["k"],
            "panel": b["panel"],
            "safe": sf,
            "headline_clearance": {"top": round(bb[1] - sf["top"], 1),
                                   "bottom": round((H - sf["bottom"]) - bb[3], 1),
                                   "left": round(bb[0] - sf["side"], 1),
                                   "right": round((W - sf["side"]) - bb[2], 1)},
        })
        print("✔", f)
    (out / "summary.json").write_text(json.dumps(rep, ensure_ascii=False, indent=2), encoding="utf-8")
    print("✔", out / "summary.json")


if __name__ == "__main__":
    main()
