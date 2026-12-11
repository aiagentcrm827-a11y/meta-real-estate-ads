# Feature Comparison

| | |
|---|---|
| **الاستخدام** | مقارنة نوعين وحدة أو نظامين سداد في كادر واحد. |
| **الجمهور** | مشتري في مرحلة مقارنة ومحتاج معلومة. |
| **نوع المشروع** | كمباوند / متوسط |
| **المقاسات** | 1x1، 4x5 |
| **الملف** | `design.json` |

## نقاط القوة

- بيجاوب سؤال المقارنة
- بيقلل الشك

## نقاط الضعف

- زحمة معلومات
- مش بيشتغل على 9:16

## المتغيرات

- وحدة صغيرة مقابل كبيرة
- مقدم منخفض مقابل مدة أطول

## القيود

- ممنوع خلط نظامين سداد
- أقصى سطرين لكل جانب

## التشغيل

```bash
python3 engine/preflight.py projects/example/project.json \
  --design templates/feed/feature-comparison/design.json --out out/feature-comparison --preview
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
