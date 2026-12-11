# templates/ — القوالب الإبداعية

12 اتجاه إبداعي، كل واحد **فكرة بصرية مختلفة** مش نفس التصميم بلون تاني. كل قالب ليه `template.md` (الاستخدام والقيود) و`design.json` (ملف هوية كامل بيقراه المحرك).

## الفهرس

| # | القالب | العائلة | المقاسات | الفكرة |
|---|---|---|---|---|
| 1 | `feed/minimal-luxury` | feed | 1:1 · 4:5 · 9:16 · 16:9 | مساحة تنفس عالية، رقم واحد، بلا زحمة |
| 2 | `feed/bold-typography` | feed | 1:1 · 4:5 · 16:9 | العنوان هو الصورة، حجم ضخم |
| 3 | `feed/hero-number` | feed | 1:1 · 4:5 · 9:16 | رقم واحد هو الرسالة كلها |
| 4 | `feed/architectural-showcase` | feed | 1:1 · 4:5 · 16:9 | الصورة المعمارية بتحتل أغلب الكادر |
| 5 | `feed/price-focus` | feed | 1:1 · 4:5 · 9:16 | السعر أو القسط هو الزاوية |
| 6 | `feed/location-focus` | feed | 1:1 · 4:5 · 16:9 | اسم المكان هو العنوان |
| 7 | `feed/feature-comparison` | feed | 1:1 · 4:5 | مقارنة في كادر واحد |
| 8 | `stories/payment-plan-focus` | stories | 9:16 · 4:5 | مقدم + قسط + مدة |
| 9 | `stories/full-image-creative` | stories | 9:16 · 4:5 | صورة كاملة ونص فوقها |
| 10 | `reels/lifestyle-marketing` | reels | 9:16 · 4:5 · 1:1 | مشهد حياة |
| 11 | `carousels/social-proof` | carousels | 1:1 · 4:5 | إثبات اجتماعي موثق |
| 12 | `carousels/carousel-storytelling` | carousels | 1:1 · 4:5 | قصة على كروت |

## التشغيل

```bash
python3 engine/preflight.py projects/example/project.json \
  --design templates/feed/bold-typography/design.json \
  --out out/bold --preview
```

## القواعد
- **ممنوع** استخدام نفس القالب على كل المشاريع. اختار القالب حسب نوع المشروع والجمهور (الجدول في كل `template.md`).
- **ممنوع** استخدام نفس القالب في كل المقاسات لو التكوين مش مناسب — كل قالب بيحدد مقاساته.
- القالب بيغيّر **التكوين واللوحة**، مش القواعد: التباين، الحدود الدنيا للأحجام، المساحات الآمنة، والامتثال سارية على كل القوالب.
- كل القوالب متأكد إنها بترندر 4 مقاسات بدون تحذيرات (`engine/tests/test_templates.py`).
- إضافة قالب جديد: مجلد في العائلة المناسبة + `design.json` + `template.md` + سطر في الجدول فوق + تشغيل الاختبارات.
