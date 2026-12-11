# engine — محرك توليد الإعلانات

بياخد `project.json` (بيانات المشروع) + `design.json` (الهوية والقوالب) → PNG لكل مقاس + PDF + تقرير.

## الأمر الأساسي

```bash
# معاينة (بتشتغل ببيانات غير مؤكدة، بشريط أحمر)
python3 engine/preflight.py projects/example/project.json --out out/example --preview

# إنتاج (بيتوقف لو الأرقام مش مؤكدة)
python3 engine/preflight.py projects/my-project/project.json --out out/my
```

المخرجات في `out/`:
- `<slug>-1x1.png` · `<slug>-4x5.png` · `<slug>-9x16.png` · `<slug>-16x9.png`
- `<slug>-all-formats.pdf` — الأربعة للمراجعة
- `summary.json` — المقاس، الـscale، أحجام كل سطر بالبكسل، نسب التباين، التحذيرات، حالة الفحص
- `report.md` — نفس الحاجة مقروءة

## الملفات

| الملف | مسؤوليته |
|---|---|
| `render.py` | التخطيط والرسم: RTL، تشكيل العربية، الصورة، الإفصاح، الـPDF |
| `config.py` | تحميل ودمج بيانات المشروع + الهوية، والحقول المطلوبة والـenums |
| `validator.py` | 15 فحص قبل الإنتاج (بيمنع الأرقام غير المؤكدة) |
| `preflight.py` | فحص → منع/معاينة → رندر → تقرير |
| `stills.py` + `sizes.py` | رندر قالب Remotion الثابت من `params/okardia.json` (مسار قديم، لسه شغال) |
| `templates/design-template.json` | الهوية الافتراضية + المقاسات + المساحات الآمنة |
| `templates/project-template.json` | قالب بيانات مشروع جديد (كله placeholders) |
| `templates/okardia.json` | قالب أوكارديا بالطريقة القديمة (لسه بيشتغل بـ`render.py` مباشرة) |

## المتطلبات

- Python 3.9+ و Pillow مبني بـ **libraqm** (تشكيل عربي حقيقي). لو raqm مش موجود المحرك بيقف ويقول، مش بيطلّع نص مكسّر.
- الخطوط: `bash engine/assets/fonts/fetch_fonts.sh` (Cairo + بدائل، OFL من Google Fonts).
- صور placeholder: `python3 engine/assets/placeholders/make_placeholders.py` (حتمية، زي الخطوط مش مرفوعة).
- الاتنين بيتشغلوا تلقائيًا من `scripts/setup-environment.sh` وقبل اختبارات CI.

## الخيارات

| الخيار | الوظيفة |
|---|---|
| `--design PATH` | ملف هوية/قالب تاني (القوالب في `templates/`) |
| `--out DIR` | مجلد المخرجات |
| `--formats 1x1 9x16` | مقاسات محددة |
| `--preview` | يسمح بالرندر ببيانات غير مؤكدة + شريط أحمر |
| `--fonts-dir DIR` | مجلد خطوط تاني |
| `--pdf NAME` | اسم ملف الـPDF |

## إضافة مشروع جديد

**مفيش كود بيتعدل.** شوف `projects/README.md`:
`projects/<slug>/project.json` + `assets/` + `data.md`، وبعدها `preflight`.

## تشغيل مباشر بقالب واحد (المسار القديم)

```bash
python3 engine/render.py engine/templates/okardia.json --out out/ok
```
بيقرا القالب مباشرة من غير فحص. استخدمه للتجارب السريعة بس، ومش هيمنع بيانات غير مؤكدة.
