# Full Image Creative

| | |
|---|---|
| **الاستخدام** | الصورة بتغطي الكادر والنص فوقها في شريط مقروء. |
| **الجمهور** | جمهور بصري في الستوري والريلز. |
| **نوع المشروع** | فاخر / ساحلي |
| **المقاسات** | 9x16، 4x5 |
| **الملف** | `design.json` |

## نقاط القوة

- أعلى تأثير بصري
- بيشتغل في الستوري

## نقاط الضعف

- خطر قراءة عالي لو التباين ضعيف
- محتاج صورة ممتازة

## المتغيرات

- شريط فوق
- شريط تحت

## القيود

- طبقة تظليل مقاسة تحت النص
- ممنوع نص فوق تفاصيل معمارية

## التشغيل

```bash
python3 engine/preflight.py projects/example/project.json \
  --design templates/stories/full-image-creative/design.json --out out/full-image-creative --preview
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
