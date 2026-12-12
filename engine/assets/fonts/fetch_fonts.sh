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

# ---- مكتبة خطوط الدِسبلاي العربية (display/) ----
# كلها SIL OFL 1.1 من مستودع Google Fonts الرسمي. الرخصة بتنزل جنب كل خط.
# المكتبة دي للعناوين بس — مفيش قالب أو default بيستخدمها (شوف display/README.md).
DL="$GF/ofl"
mkdir -p display
dl "$DL/jomhuria/Jomhuria-Regular.ttf"                "display/Jomhuria-Regular.ttf"
dl "$DL/jomhuria/OFL.txt"                             "display/OFL-jomhuria.txt"
dl "$DL/rakkas/Rakkas-Regular.ttf"                    "display/Rakkas-Regular.ttf"
dl "$DL/rakkas/OFL.txt"                               "display/OFL-rakkas.txt"
dl "$DL/kufam/Kufam%5Bwght%5D.ttf"                    "display/Kufam[wght].ttf"
dl "$DL/kufam/OFL.txt"                                "display/OFL-kufam.txt"
dl "$DL/baloobhaijaan2/BalooBhaijaan2%5Bwght%5D.ttf"  "display/BalooBhaijaan2[wght].ttf"
dl "$DL/baloobhaijaan2/OFL.txt"                       "display/OFL-baloobhaijaan2.txt"
dl "$DL/changa/Changa%5Bwght%5D.ttf"                  "display/Changa[wght].ttf"
dl "$DL/changa/OFL.txt"                               "display/OFL-changa.txt"
dl "$DL/lalezar/Lalezar-Regular.ttf"                  "display/Lalezar-Regular.ttf"
dl "$DL/lalezar/OFL.txt"                              "display/OFL-lalezar.txt"
dl "$DL/blaka/Blaka-Regular.ttf"                      "display/Blaka-Regular.ttf"
dl "$DL/blaka/OFL.txt"                                "display/OFL-blaka.txt"

echo
echo "خطوط المكتبة:"
ls -la display/*.ttf
