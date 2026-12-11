#!/usr/bin/env bash
# تجهيز البيئة لتشغيل محرك الإعلانات.
#   bash scripts/setup-environment.sh
set -euo pipefail

cd "$(dirname "$0")/.."
echo "== Python =="
python3 --version
python3 -c "import sys; assert sys.version_info >= (3, 9), 'محتاج Python 3.9+'"

echo "== Pillow =="
if python3 -c "import PIL" 2>/dev/null; then
  python3 -c "import PIL; print('Pillow', PIL.__version__)"
else
  echo "Pillow مش مثبت — بنثبته:"
  python3 -m pip install --quiet --upgrade pillow
fi

echo "== libraqm (تشكيل العربية) =="
python3 -c "from PIL import features; print('raqm:', 'متاح' if features.check('raqm') else 'غير متاح'); raise SystemExit(0 if features.check('raqm') else 'libraqm مش موجود: apt-get install -y libraqm0 / brew install libraqm')"

echo "== الخطوط =="
missing=0
for f in engine/assets/fonts/Cairo-VF.ttf engine/assets/fonts/Amiri-Bold.ttf; do
  if [ -f "$f" ]; then echo "موجود: $f"; else echo "ناقص: $f"; missing=1; fi
done
if [ "$missing" = "1" ]; then
  echo "شغّل: bash engine/assets/fonts/fetch_fonts.sh"
  exit 1
fi

echo "== صور Placeholder =="
python3 engine/assets/placeholders/make_placeholders.py

echo "== اختبار سريع =="
python3 -m unittest discover -s engine/tests -t . -q

echo "== جاهز =="
echo "جرّب: python3 engine/preflight.py projects/example/project.json --out out/example --preview"
