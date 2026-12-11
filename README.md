# نظام إنتاج إعلانات عقارية على Meta

مولّد كرياتيف عقاري عام: بياخد بيانات مشروع من ملف JSON، يفحصها، ويرندر أربع مقاسات + PDF + تقرير. القواعد الإبداعية والامتثال مكتوبة في `brain/`، والمشاريع في `projects/`، والقوالب في `templates/`.

## 1. ما هو المشروع؟
محرك Python (Pillow + libraqm) بيبني صور إعلانات عربية RTL من بيانات مشروع، مع فاليديتور بيمنع البيانات غير المؤكدة من الوصول للإنتاج.

## 2. ما المشكلة التي يحلها؟
- كتابة أرقام غير مؤكدة في إعلان عقاري = خطر قانوني وسمعة.
- تصاميم بتتصغّر لحد ما تبقى غير مقروءة.
- كل مشروع كان محتاج تعديل كود عشان يطلع كرياتيف.
- تصميم واحد مكرر على كل المشاريع بدل اتجاهات إبداعية مختلفة.

النظام بيحل التلاتة: **بيانات مؤكدة أو مفيش إنتاج**، **حد أدنى صارم لأحجام الخط**، و**إضافة مشروع بدون كود**.

## 3. كيف يعمل؟
```
project.json ─┐
              ├─→ config.compose() ─→ validator (15 فحص) ─→ preflight ─→ 4 PNG + PDF + summary.json + report.md
design.json ──┘                                                │
                                                               └─ بيانات غير مؤكدة؟ → إنتاج ممنوع (exit 2)، معاينة بشريط أحمر فقط
```

## 4. هيكل الملفات
```
brain/            12 ملف قواعد (creative-rules.md هو الأم)
engine/
  render.py       المحرك: تخطيط + RTL + رسم
  config.py       تحميل ودمج بيانات المشروع + الهوية
  validator.py    15 فحص قبل الإنتاج
  preflight.py    فحص → منع/معاينة → رندر → تقرير
  stills.py       رندر قالب Remotion الثابت (params/okardia.json)
  sizes.py        غلاف قديم لـ stills.py
  assets/         خطوط + placeholders
  templates/      design-template.json · project-template.json · okardia.json
  tests/          اختبارات فعلية (unittest)
projects/         مشروع لكل مجلد (okardia-gardens · example)
templates/        12 قالب إبداعي (feed · stories · reels · carousels)
winners/          أرشيف تحليلي للإعلانات الفائزة
research/         المصادر والأسئلة المفتوحة
scripts/          validate-project.py · setup-environment.sh
params/           okardia.json — مصدر الحقيقة لناحية Remotion (مكانه ما اتغيرش)
.github/workflows/validate.yml
```

## 5. المتطلبات
- Python 3.9+
- Pillow
- **libraqm** (تشكيل العربية — من غيره الحروف بتتكسر)
- خطوط: `bash engine/assets/fonts/fetch_fonts.sh` (مش في الريبو — OFL من Google Fonts)
- صور placeholder: `python3 engine/assets/placeholders/make_placeholders.py` (مش في الريبو — بتتولّد بالكود)

## 6. تثبيت البيئة
```bash
bash scripts/setup-environment.sh
```
السكربت بيتأكد من Python وPillow وlibraqm والخطوط، وبيشغّل الاختبارات.

## 7. بدء مشروع جديد
```bash
mkdir -p projects/my-project/assets
cp engine/templates/project-template.json projects/my-project/project.json
cp projects/_template.md projects/my-project/data.md
```
املأ `project.json`: المشروع، المطور، الموقع، الجمهور، المحتوى، التواصل، الأصول، والمصادر.
`numbers_confirmed_by_developer` تفضل `false` لحد ما المطور يأكد.

## 8. إضافة الهوية البصرية
- الافتراضي في `engine/templates/design-template.json` (Cairo Black للعنوان، كحلي/أبيض/برتقالي).
- لتخصيص المشروع: `brand.colors` و`brand.fonts` في `project.json`.
- **اللوحة لكل مشروع.** ممنوع فرض لون واحد على كل المشاريع.
- أي لوحة لازم تعدّي فحص التباين (4.5:1 حد أدنى).

## 9. إضافة الصور والخطوط
- الصورة واللوجو في `projects/<name>/assets/`.
- `assets.photo_source`: `real_photography` · `rendering` · `conceptual` · `ai`.
- لو `rendering` أو `conceptual` أو `ai` → `content.disclaimer` إلزامي.
- خطوط جديدة: حط الملف في `engine/assets/fonts/` وعرّفه في `brand.fonts`. لازم يغطي العربية وله وزن Black.

## 10. إنتاج الإعلانات
```bash
# معاينة (مسموحة ببيانات غير مؤكدة، بشريط أحمر)
python3 engine/preflight.py projects/my-project/project.json --out out/my --preview

# إنتاج (بيتوقف لو البيانات غير مؤكدة)
python3 engine/preflight.py projects/my-project/project.json --out out/my
```
المخرجات: `*.png` لكل مقاس + `*-all-formats.pdf` + `summary.json` + `report.md`.

## 11. تشغيل Validator
```bash
python3 scripts/validate-project.py projects/my-project/project.json
python3 scripts/validate-project.py projects/my-project/project.json --json
```
15 فحص: الحقول المطلوبة · الأنواع · الصورة · اللوجو · الخطوط · HEX · التباين · أحجام الخط · الهوامش · دخول النص · المقاسات · **تأكيد الأرقام** · الادعاءات · الإفصاح · Placeholders.

## 12. اختبار التصميم
```bash
python3 -m unittest discover -s engine/tests -t . -v
```
بيغطي: قراءة JSON · الخطوط · العربية · RTL · النص المختلط · الأرقام · الرندر لأربع مقاسات · PDF · التباين · الهوامش · منع الأرقام غير المؤكدة · الـ12 قالب.
التقييم البشري (100 نقطة) في `brain/quality-control.md`.

## 13. تسجيل إعلان فائز
```bash
mkdir -p winners/<slug>
cp winners/_template.json winners/<slug>/entry.json
```
املأ كل الحقول من بيانات المنصة الفعلية، وحط التصميم `creative.png`، وأضف سطر في `winners/index.json`.
**ممنوع** تسجيل إعلان كـWinner من غير بيانات. راجع `winners/README.md`.

## 14. المساهمة
- فرع مستقل، ممنوع الـcommit على `main` قبل المراجعة.
- شغّل الاختبارات + الفاليديتور قبل أي PR (CI بيشغّلهم برضه).
- ممنوع كود بيحتوي اسم مشروع أو سعر أو رقم تليفون.
- ممنوع تغييرات غير مختبرة تُرفع على إنها مكتملة.
- القواعد الجديدة تتكتب في `brain/` بوسمها (`[مصدر]` · `[مقيس]` · `[افتراض — يتختبر]` · `[يتأكد من Meta]` · `[قرار تصميمي]`).

## حالة معروفة (مش مخفية)
| البند | الحالة |
|---|---|
| أرقام أوكارديا | غير مؤكدة من المطور → ممنوع إنتاجها (`projects/okardia-gardens/project.json`) |
| أصول أوكارديا (صورة/لوجو) | مش في الريبو → الفاليديتور بيفشل لحد ما تتحط في `assets/` |
| مواصفات Meta الرسمية | مش موثقة — محاولة القراءة رجعت SOURCE_NOT_AVAILABLE (`research/sources.md`) |
| نص أوكارديا الطويل | تحذيرات 38–39px على القالب القديم — قرار تقصير النص للمستخدم |
| `params/okardia.json` | مصدر حقيقة Remotion، مكانه ما اتغيرش |

## حماية البيانات (مهمة قبل أي كوميت)

المستودع ده منظومة عامة: ممنوع فيه أي بيانات مشروع حقيقي — سعر، مقدم، قسط، رقم تواصل، اسم مطور، تحليل جمهور، أو بيانات شخصية.

- **الفحص التلقائي:** `python scripts/check_sensitive.py` بيدوّر على أرقام موبايل حقيقية، وأرقام/مبالغ كبيرة جوه ملفات البيانات (`params/`، `projects/`، `engine/templates/`)، وخانات `whatsapp`/`phone` اللي فيها قيمة مش placeholder. أي مخالفة بترجّع كود خروج 1.
- **في CI:** خطوة «فحص تسريب بيانات المشروعات» بتفشل الـworkflow على أي push على `main` أو أي pull request فيه مخالفة.
- **قيم معروفة إنها اتسربت قبل كده:** حطها في `.leak-patterns.local` (سطر لكل قيمة) وشغّل الفحص بـ`--patterns-file`. الملف ده **مش متتبَّع في git** ومذكور في `.gitignore`.
- **قبل الكوميت محليًا:** `python scripts/check_sensitive.py` — لو طلع نضيف، اكمّل.
- ملفات البيانات بتتحط فيها placeholders بس (`<السعر>`، `<المقدم>`، `""`)، والقيم الحقيقية بتتحقن وقت الإنتاج من مصدر خارجي.
