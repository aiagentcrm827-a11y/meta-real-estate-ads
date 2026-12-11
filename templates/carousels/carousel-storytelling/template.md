# Carousel Storytelling

| | |
|---|---|
| **الاستخدام** | قصة على كروت: كل كارت فكرة واحدة والآخر CTA. |
| **الجمهور** | جمهور بيدور على تفاصيل ومستعد يتفاعل. |
| **نوع المشروع** | كمباوند / متوسط |
| **المقاسات** | 1x1، 4x5 |
| **الملف** | `design.json` |

## نقاط القوة

- بيحكي قصة كاملة
- بيرفع وقت المشاهدة

## نقاط الضعف

- محتاج تخطيط لكل كارت
- أول كارت لازم يوقف لوحده

## المتغيرات

- 5 كروت: مشكلة ← حل ← دليل ← سعر ← CTA
- 3 كروت مختصرة

## القيود

- كل كارت فكرة واحدة
- نفس الهوية على كل الكروت

## التشغيل

```bash
python3 engine/preflight.py projects/example/project.json \
  --design templates/carousels/carousel-storytelling/design.json --out out/carousel-storytelling --preview
```

## مثال بيانات Placeholder

```json
{
  "content": {
    "headline_word": "<الكلمة البطلة>",
    "hero_number": "<رقم مؤكد>",
    "hero_unit": "م²",
    "offer": "<مقدم مؤكد>",
    "installment": "<قسط مؤكد>",
    "delivery": "<تسليم مؤكد>",
    "price": "<سعر مؤكد>",
    "cta": "<فعل + وسيلة>",
    "disclaimer": "<إفصاح لو رندر>"
  }
}
```
