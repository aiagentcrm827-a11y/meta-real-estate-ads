#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""preflight.py — خط الإنتاج الكامل: فحص → رندر → تقرير.

الترتيب مش قابل للتغيير:
  1. config.compose  → قالب مدمج من بيانات المشروع + الهوية
  2. validator.validate → 14 فحص
  3. لو فيه خطأ ومفيش --preview → مفيش رندر خالص (exit 2)
  4. رندر كل المقاسات + PDF
  5. summary.json + report.md

الـ Preview مسموح ببيانات غير مؤكدة، بس بيتحط عليه شريط «غير معتمد» على كل صورة،
وبيتكتب في الـ summary إنه preview. ممنوع يتنشر.

الاستخدام:
    python3 engine/preflight.py projects/example/project.json --out out/
    python3 engine/preflight.py projects/example/project.json --out out/ --preview
"""
import argparse
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import config  # noqa: E402
import validator  # noqa: E402
import render as R  # noqa: E402
from PIL import Image, ImageDraw  # noqa: E402

BAND_TEXT = "غير معتمد — بيانات غير مؤكدة"


def stamp_preview(img):
    """شريط واضح على الصورة إنها Preview مش إعلان جاهز."""
    im = img.convert("RGB").copy()
    d = ImageDraw.Draw(im, "RGBA")
    W, H = im.size
    h = max(70, int(H * 0.075))
    d.rectangle([0, H - h, W, H], fill=(200, 30, 30, 235))
    size = max(28, int(h * 0.42))
    try:
        from PIL import ImageFont
        f = ImageFont.truetype(str(Path(__file__).parent / "assets" / "fonts" / "Cairo-VF.ttf"), size)
        try:
            f.set_variation_by_name("Bold")
        except Exception:  # noqa: BLE001
            pass
    except Exception:  # noqa: BLE001
        f = None
    if f:
        d.text((W // 2, H - h // 2), BAND_TEXT, font=f, fill=(255, 255, 255), anchor="mm",
               direction="rtl", language="ar")
    return im


def run(project_path, design_path=None, out_dir="out", preview=False, formats=None,
        fonts_dir=None, pdf_name=None):
    project = config.load(project_path)
    design = config.load_design(design_path)
    rep = validator.validate(project, design)
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)

    summary = {
        "project": config.get(project, "project.name"),
        "source": str(project_path),
        "preview": bool(preview),
        "production_ready": rep.production_ready,
        "validator": rep.as_dict(),
        "formats": [],
        "warnings": [],
        "files": [],
    }

    if not rep.production_ready and not preview:
        summary["blocked"] = True
        (out / "summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2),
                                          encoding="utf-8")
        return 2, summary

    # P0-2: compose ممكن يرفض بيانات (رقم عربي، مسافات، نظام أرقام غلط).
    # الرفض ده لازم يبقى منع واضح بكود 2 ورسالة، مش traceback.
    try:
        tpl = config.compose(project, design)
    except (ValueError, SystemExit) as e:
        summary["blocked"] = True
        summary["compose_error"] = f"{type(e).__name__}: {e}"
        summary["validator"]["checks"].append({
            "id": "compose", "check": "تركيب القالب", "status": "fail",
            "detail": str(e), "how": "config.compose"})
        summary["validator"]["production_ready"] = False
        summary["validator"]["counts"]["fail"] = summary["validator"]["counts"].get("fail", 0) + 1
        (out / "summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2),
                                          encoding="utf-8")
        return 2, summary
    if fonts_dir:
        tpl["fonts_dir"] = fonts_dir
    fdir = Path(tpl["fonts_dir"])
    if not fdir.is_absolute():
        fdir = config.ROOT / fdir
    book = R.FontBook(tpl["fonts"], fdir)

    wanted = formats or [f["id"] for f in tpl["formats"]]
    images = []
    for fmt in tpl["formats"]:
        if fmt["id"] not in wanted:
            continue
        rr = R.Renderer(tpl, fmt, book, tpl["assets"])
        img = rr.render()
        if preview:
            img = stamp_preview(img)
        path = out / f"{tpl['template']['name']}-{fmt['id']}.png"
        img.save(path, optimize=True)
        images.append(img)
        rr.report["warnings"] = rr.warnings
        rr.report["contrast"] = rr.contrast_report()
        rr.report["preview"] = bool(preview)
        summary["formats"].append(rr.report)
        summary["warnings"] += [f"{fmt['id']}: {w}" for w in rr.warnings]
        summary["files"].append(str(path))

    summary["warnings"] += book.warnings
    if images:
        pdf_path = out / (pdf_name or f"{tpl['template']['name']}-all-formats.pdf")
        images[0].save(pdf_path, save_all=True, append_images=images[1:], resolution=150.0)
        summary["files"].append(str(pdf_path))
        summary["pdf"] = str(pdf_path)

    (out / "summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2),
                                      encoding="utf-8")
    lines = [f"# تقرير الإنتاج — {summary['project']}", "",
             f"- الوضع: {'Preview (غير معتمد)' if preview else 'إنتاج'}",
             f"- جاهز للإنتاج: {'نعم' if rep.production_ready else 'لا'}",
             f"- المقاسات: {', '.join(f['id'] for f in tpl['formats'] if f['id'] in wanted)}", ""]
    for f in summary["formats"]:
        lines.append(f"## {f['format']} — {f['size'][0]}×{f['size'][1]} (scale {f.get('scale')})")
        for k, v in (f.get("contrast") or {}).items():
            lines.append(f"- تباين {k}: {v}:1")
        for w in f.get("warnings") or []:
            lines.append(f"- ⚠ {w}")
        lines.append("")
    (out / "report.md").write_text("\n".join(lines), encoding="utf-8")
    # معاينة ناجحة = 0. الإنتاج الناجح = 0. الإنتاج ببيانات غير مؤكدة = 2 (اتمنع فوق).
    return (0 if (preview or rep.production_ready) else 1), summary


def main():
    ap = argparse.ArgumentParser(description="فحص + رندر + تقرير لمشروع عقاري")
    ap.add_argument("project")
    ap.add_argument("--design", default=None)
    ap.add_argument("--out", default="out")
    ap.add_argument("--preview", action="store_true")
    ap.add_argument("--formats", nargs="*", default=None)
    ap.add_argument("--fonts-dir", default=None)
    ap.add_argument("--pdf", default=None)
    a = ap.parse_args()

    code, s = run(a.project, a.design, a.out, a.preview, a.formats, a.fonts_dir, a.pdf)
    if s.get("blocked"):
        print("✘ الإنتاج موقوف — الفحص رجّع أخطاء:")
        for c in s["validator"]["checks"]:
            if c["status"] == "fail":
                print(f"  ✘ {c['check']}: {c['detail']}")
        print("\nللحصول على Preview بعلامة غير معتمد: أضف --preview")
    else:
        for f in s["files"]:
            print("✔", f)
        if s["warnings"]:
            print("تحذيرات:")
            for w in s["warnings"]:
                print("  ⚠", w)
    sys.exit(code)


if __name__ == "__main__":
    main()
