# Architectural Showcase

| | |
|---|---|
| **الاستخدام** | الصورة المعمارية هي البطل، والنص كابشن صغير. |
| **الجمهور** | مشتري بيقيّم التصميم والتشطيب. |
| **نوع المشروع** | فاخر / كمباوند |
| **المقاسات** | 1x1، 4x5، 16x9 |
| **الملف** | `design.json` |

## نقاط القوة

- بيبيع الشكل
- مفيد في مرحلة الوعي

## نقاط الضعف

- مش بيبيع سعر
- محتاج صورة عالية الجودة

## المتغيرات

- لقطة خارجية
- لقطة داخلية
- لقطة جوية

## القيود

- ممنوع نص فوق تفاصيل المبنى
- إفصاح إلزامي لو رندر

## التشغيل

```bash
python3 engine/preflight.py projects/example/project.json \
  --design templates/feed/architectural-showcase/design.json --out out/architectural-showcase --preview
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
