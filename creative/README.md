# creative — نظام الإنتاج الإبداعي

بيحوّل بيانات مشروع عقاري إلى إعلانات جاهزة للاختبار على Meta: زوايا تسويقية،
سيناريوهات وVO، ستوري بورد، تصميمات ثابتة (بالمحرك الحالي)، وفيديو حقيقي بمشاهد
متعددة وصوت، مع بوابة فحص قبل أي اعتماد.

## التشغيل السريع

```bash
# عينة كاملة من بيانات تجريبية (مش بيانات مشروع حقيقي)
python3 -m creative demo --out out/demo

# مشروع حقيقي
python3 -m creative run --project projects/<name>/project.json --out out/<name>

# أجزاء لوحدها
python3 -m creative facts  --project projects/<name>/project.json
python3 -m creative angles --project projects/<name>/project.json
```

خيارات `run`: `--formats 9x16,4x5,1x1` · `--angle 0` · `--no-static` · `--no-video`
· `--vo path/to/vo.wav` · `--fps 30` · `--crf 19`

```bash
# أول ما يوصل تسجيل VO: ركّبه على نفس الفيديوهات من غير إعادة رندر
python3 -m creative mux --run out/real --vo vo.wav
```

## المراحل

```
project.json
   → facts      حقائق المشروع + تصنيف مؤكد/ناقص
   → angles     5–10 زوايا (Hook · جمهور · اعتراض · Primary · Headline · Description · CTA)
   → script     مشاهد + VO + نص على الشاشة + توقيت
   → storyboard لقطة/كاميرا/انتقال/أصول لكل مشهد
   → assets     الصور واللوجو والخطوط + تصنيف حقيقي/توضيحي
   → static     التصميمات الثابتة (engine/preflight.py — المحرك الحالي)
   → video      إطارات Pillow → ffmpeg → MP4 (9:16 · 4:5 · 1:1 · 16:9)
   → qc         بوابة فحص: أرقام · ادعاءات · آمن · تباين · صوت · صلاحية MP4
   → report.md  تقرير التشغيل + manifest.json
```

## الملفات

| الملف | الوظيفة |
|---|---|
| `facts.py` | قراءة بيانات المشروع، تصنيف مؤكد/ناقص، قائمة الأرقام المسموحة |
| `angles.py` | مكتبة زوايا + توليد + تحقق (أرقام من البيانات فقط، ممنوع ادعاءات) |
| `script.py` | سيناريو من 5–6 مشاهد، VO مقصوص على مدة المشهد |
| `storyboard.py` | إثراء المشاهد + تحقق + Markdown |
| `assets.py` | حل الأصول وتصنيفها + sha256 |
| `layout.py` | هندسة كل مقاس (إعادة تركيب، مساحة آمنة، أحجام خطوط) |
| `video.py` | محرك الفيديو: حركة كاميرا، تحريك نص، Motion Graphics، انتقالات، MP4 |
| `audio.py` | موسيقى أصلية + مؤثرات + مسار VO + Ducking + EBU R128 |
| `typography.py` | محرك التايبوغرافي: مكتبة الخطوط، الهاش، التغطية، الوصل، الاتجاه المختلط |
| `qc.py` | 17 فحص، 16 إلزامي (منها تصادم النص وفراغ الإطارات وتغطية الخط) |
| `pipeline.py` | التشغيل الكامل |
| `demo.py` | بيانات تجريبية مولدة (بتتكتب في `out/` مش في git) |

## الأوضاع (mode)

| الوضع | إمتى | العلامة على المخرج |
|---|---|---|
| `final` | أرقام مؤكدة من المطور | مفيش علامة — جاهز للنشر |
| `sample` | بيانات تجريبية (`provenance.demo_data`) | شريط «بيانات تجريبية» |
| `preview` | أرقام غير مؤكدة | شريط «بيانات غير مؤكدة — معاينة» + شريط على التصميمات |

`qc.release_ok` بيبقى `true` في وضع `final` بس، حتى لو الفحص التقني ناجح.

## اعتماديات

Python 3.9+ · Pillow · libraqm · ffmpeg · numpy. مفيش Node ولا Chromium في مسار الإنتاج.

## الصوت

- الموسيقى والمؤثرات: بتتولّد محليًا (أصلية، مفيش حقوق).
- الـVO: `--vo file.wav` لتسجيل جاهز، أو مسار إرشادي محلي (Placeholder) لإثبات
  التوقيت والمزج، أو خدمة TTS خارجية عبر `CREATIVE_TTS_URL`/`CREATIVE_TTS_KEY`.
  المسار الإرشادي **مش صوت بشري** وبيتسجل كده في تقرير الـQC.
- نص الـVO بيتولّد من غير أي أرقام مكتوبة: الأرقام بتتنطق بالعامية
  (`spoken_number` → «تمانية آلاف» · «عشرة في المية» · «ألفين وسبعة وعشرين»)،
  وفيه اختبار بيمنع أي رقم في نص الصوت.

## الخطوط

الخط بيتختار من بيانات المشروع: `brand.fonts.display`. الافتراضي Cairo-VF.
مكتبة الخطوط في `engine/assets/fonts/display/` مع registry فيه الرخصة والمصدر والهاش.
`python3 -m creative.typography` بيطبع تدقيق كامل، و`--json` للمخرجات المنظمة.
مفيش fallback صامت: خط ناقص أو محرف ناقص = فشل صريح.

## الاختبارات

```bash
python3 -m unittest discover -s creative/tests -t . -v
```

`test_engine_isolation.py` بيقفل ملفات `engine/` و`params/` و`scripts/check_sensitive.py`
بـsha256 — أي تغيير في المحرك القديم بيفشّل الاختبار لحد ما يتحدّث القفل بقرار واعي.
