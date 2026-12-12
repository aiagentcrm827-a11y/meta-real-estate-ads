# تشغيل مشروع حقيقي من البيانات لإعلان جاهز

## 1. وين تحط البيانات والملفات

المستودع عام، فممنوع فيه أي مادة مشروع حقيقية (سعر، رقم، صورة، لوجو، اسم مطور).
كل حاجة حقيقية بتتحط في مجلد بره git، مثلاً `out/real/`:

```
out/real/
  assets/okardia-render.jpg     # صورة/رندر المشروع
  assets/cs-logo.jpg            # اللوجو الرسمي كما هو
  data/project.json             # بيانات المشروع
```

## 2. ملف المشروع

```json
{
  "project": {"name": "...", "slug": "...", "developer": "...", "location": "...",
              "type": "compound", "tier": "mid", "stage": "off-plan",
              "units": "شقق", "areas": "120–180 م²"},
  "brand":   {"name": "...", "logo": "out/real/assets/cs-logo.jpg",
              "colors": {"green": "#0A235C"}, "fonts": {"display": "Jomhuria"}},
  "content": {"price": "2.4 مليون جنيه", "offer": "مقدم 10%", "installment": "قسط 8,000",
              "delivery": "تسليم 2027", "cta": "كلمنا واتساب",
              "disclaimer": "تصور فني", "numbering": "arabic_indic"},
  "contact": {"whatsapp": "01xxxxxxxxx"},
  "assets":  {"photo": "out/real/assets/okardia-render.jpg",
              "photo_source": "rendering", "focus_x": 0.5, "focus_y": 0.45},
  "formats": ["9x16", "4x5", "1x1", "16x9"],
  "provenance": {"numbers_confirmed_by_developer": true, "source": "..."}
}
```

`photo_source`: `real_photography` (صورة فوتوغرافية) · `rendering` · `conceptual` · `ai`.
أي حاجة غير `real_photography` بتفرض إفصاح «تصور فني» على كل مخرج.

## 3. التشغيل

```bash
python3 -m creative run --project out/real/data/project.json --out out/real
```

المخرجات: `video/*.mp4` لكل مقاس · `static/*.png` + PDF · `qc-report.md` ·
`manifest.json` · `angles.md` · `storyboard-*.md`.

## 4. الأوضاع والأشرطة

| الوضع | الشرط | العلامة على المخرج |
|---|---|---|
| `final` | `numbers_confirmed_by_developer: true` وبدون `demo_data` | مفيش شريط — جاهز للنشر |
| `preview` | أرقام غير مؤكدة | شريط أحمر «بيانات غير مؤكدة — معاينة» |
| `sample` | `demo_data: true` | شريط «بيانات تجريبية» |

الإفصاح «تصور فني» مستقل عن الوضع: بيتحكم فيه `photo_source` بس.

## 5. دقة الصورة (ممنوع التكبير الصامت)

`layout.MAX_UPSCALE = 1.6`. لو التركيب محتاج تكبير أكتر، بيتحول تلقائيًا لشريط
صورة بعرض الكادر (`photo-band`) بدل قص كامل. والـQC بيطبع لكل مقاس التكبير الفعلي
ونسبة الصورة الظاهرة، وبيفشل لو التكبير فوق الحد.

مثال: رندر 1280×716 → 9:16 شريط بتكبير 1.00× وصورة كاملة، بدل قص بتكبير 2.68×.

## 6. اللوجو

بيتستخدم كما هو: بدون إعادة رسم أو تلوين أو مط. لو محتاج شفافية، استخدم نسخة
شفافة من الأصول بدل ما تقص الصورة يدويًا. لو الخلفية اللي في اللوجو مش مناسبة،
سيب اللوجو زي ما هو وظبّط لوحة المشروع (`brand.colors`) عشان يتماشى معاه.

## 7. البيانات الناقصة

النظام ما بيخترعش. أي حقيقة ناقصة بتتشال من الزوايا والمشاهد، والزوايا اللي مش
قابلة للبناء بتتسجل في `angles.json` بسببها. لو البيانات التجارية كلها ناقصة،
بيتبني أقل عدد زوايا ممكن (زاوية الهوية) وبتحذير واضح باللي ناقص.
