#!/usr/bin/env python3
"""توليد صور Placeholder الحتمية (بدل ما تكون ملفات باينري في الريبو).

زي الخطوط: الملفات مش بتترفع، وبتتولّد مرة واحدة بأمر واحد.

    python3 engine/assets/placeholders/make_placeholders.py

المخرجات حتمية (نفس البايتات في كل تشغيل على نفس إصدار Pillow) عشان أي
فرق يبان في git لو حد غيّر الكود بالغلط.
"""
from __future__ import annotations

import pathlib

from PIL import Image, ImageDraw

HERE = pathlib.Path(__file__).resolve().parent

# ألوان رمادية محايدة: الـplaceholder مش المفروض يباني كأنه تصميم.
BG = (226, 226, 226)
FG = (140, 140, 140)
ACCENT = (198, 156, 74)


def _logo(size: int = 512) -> Image.Image:
    img = Image.new("RGB", (size, size), BG)
    d = ImageDraw.Draw(img)
    pad = size // 8
    d.rectangle([pad, pad, size - pad, size - pad], outline=FG, width=max(2, size // 64))
    d.line([pad, pad, size - pad, size - pad], fill=FG, width=max(2, size // 128))
    d.line([size - pad, pad, pad, size - pad], fill=FG, width=max(2, size // 128))
    d.text((size // 2 - 24, size // 2 - 6), "LOGO", fill=ACCENT)
    return img


def _photo(w: int = 1200, h: int = 1500) -> Image.Image:
    img = Image.new("RGB", (w, h), BG)
    d = ImageDraw.Draw(img)
    for i in range(h):
        shade = 214 - int(34 * i / h)
        d.line([(0, i), (w, i)], fill=(shade, shade, shade))
    d.rectangle([w // 10, h // 10, w - w // 10, h - h // 10], outline=FG, width=6)
    d.line([w // 10, h // 10, w - w // 10, h - h // 10], fill=FG, width=3)
    d.line([w - w // 10, h // 10, w // 10, h - h // 10], fill=FG, width=3)
    d.text((w // 2 - 30, h // 2 - 6), "PHOTO", fill=ACCENT)
    return img


def main() -> None:
    logo = HERE / "logo-placeholder.png"
    photo = HERE / "photo-placeholder.jpg"
    _logo().save(logo, format="PNG", optimize=True)
    # quality/subsampling ثابتين + مفيش exif: نفس البايتات كل مرة.
    _photo().save(photo, format="JPEG", quality=85, subsampling=2, optimize=True, progressive=False)
    for p in (logo, photo):
        print(f"{p.relative_to(HERE.parent.parent.parent)}  {p.stat().st_size} bytes")


if __name__ == "__main__":
    main()
