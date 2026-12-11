# Payment Plan Focus

| | |
|---|---|
| **الاستخدام** | نظام السداد هو الرسالة: مقدم + قسط + مدة. |
| **الجمهور** | مشتري بيخطط ماليًا وأول سكن. |
| **نوع المشروع** | اقتصادي / متوسط |
| **المقاسات** | 9x16، 4x5 |
| **الملف** | `design.json` |

## نقاط القوة

- بيجاوب أكبر سؤال
- بيشتغل كستوري عمودي

## نقاط الضعف

- خطر امتثال عالي
- محتاج 3 أرقام مؤكدة

## المتغيرات

- مقدم منخفض
- قسط شهري ثابت
- مدة طويلة

## القيود

- الأرقام من نفس نظام السداد
- ممنوع أرقام غير مؤكدة

## التشغيل

```bash
python3 engine/preflight.py projects/example/project.json \
  --design templates/stories/payment-plan-focus/design.json --out out/payment-plan-focus --preview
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
