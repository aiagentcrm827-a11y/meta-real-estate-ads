#!/usr/bin/env bash
# تحميل خطوط المحرك من Google Fonts (رخصة OFL — استخدام تجاري مسموح).
# الخطوط مش مرفوعة في الريبو: بيتحمّلها كل مطور/CI مرة واحدة.
#
#   bash engine/assets/fonts/fetch_fonts.sh
set -euo pipefail
cd "$(dirname "$0")"

GF="https://raw.githubusercontent.com/google/fonts/main"
dl () { echo "→ $2"; curl -sSL --fail --max-time 90 -o "$2" "$1"; }

# الخط الأساسي: Cairo (عنوان Black + تفاصيل + أرقام) — متغير المحاور slnt,wght
dl "$GF/ofl/cairo/Cairo%5Bslnt,wght%5D.ttf" "Cairo-VF.ttf"
# بديل عربي للتفاصيل الطويلة
dl "$GF/ofl/amiri/Amiri-Bold.ttf" "Amiri-Bold.ttf"
dl "$GF/ofl/amiri/Amiri-Regular.ttf" "Amiri-Regular.ttf"
# بديل للأرقام (أوزان متغيرة)
dl "$GF/ofl/alexandria/Alexandria%5Bwght%5D.ttf" "Alexandria-var.ttf"

echo
echo "الملفات:"
ls -la *.ttf
echo
echo "تمام. الخطوط مش بتترفع في الريبو — .gitignore بيستثنيها."
