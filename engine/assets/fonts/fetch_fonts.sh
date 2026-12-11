#!/usr/bin/env bash
# تحميل خطوط المحرك.
# أميري وأليكساندرية من Google Fonts (رخصة OFL — استخدام تجاري مسموح).
# فلسطين (KO Type) ملف مشترى — مش بينزل من نت، لازم يتحط يدويًا في نفس المجلد.
set -euo pipefail
cd "$(dirname "$0")"

GF="https://raw.githubusercontent.com/google/fonts/main"
dl () { echo "→ $2"; curl -sSL --max-time 60 -o "$2" "$1"; }

dl "$GF/ofl/amiri/Amiri-Bold.ttf" "Amiri-Bold.ttf"
dl "$GF/ofl/amiri/Amiri-Regular.ttf" "Amiri-Regular.ttf"
dl "$GF/ofl/alexandria/Alexandria%5Bwght%5D.ttf" "Alexandria-var.ttf"

if [ ! -f "Palestine-Regular.otf" ]; then
  cat <<'MSG'

⚠ ناقص ملف العنوان: Palestine-Regular.otf
   ده ملف KO Type المشترى (ZIP فيه OTF واحد، 19,512 بايت).
   حطّه في نفس المجلد باسم Palestine-Regular.otf قبل أي توليد.
   لحد ما يوصل، المحرك هيشتغل بخط البديل (أميري بولد) ويطبع تحذير في summary.json.
MSG
fi

ls -la *.ttf *.otf 2>/dev/null || true
