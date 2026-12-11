# Lifestyle Marketing

| | |
|---|---|
| **الاستخدام** | مشهد حياة في المشروع: عيلة أو حديقة أو صباح. |
| **الجمهور** | أسرة بتتخيل نفسها في المكان. |
| **نوع المشروع** | كمباوند / ساحلي |
| **المقاسات** | 9x16، 4x5، 1x1 |
| **الملف** | `design.json` |

## نقاط القوة

- بيع الحالة مش الوحدة
- قوي في الفيديو

## نقاط الضعف

- مش بيجاوب سعر
- محتاج إفصاح لو تصور

## المتغيرات

- مشهد حديقة
- مشهد مدخل
- مشهد داخلي

## القيود

- إفصاح تصور تخيلي لو مش صورة حقيقية
- ممنوع ناس غير مصرح بصورهم

## التشغيل

```bash
python3 engine/preflight.py projects/example/project.json \
  --design templates/reels/lifestyle-marketing/design.json --out out/lifestyle-marketing --preview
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
