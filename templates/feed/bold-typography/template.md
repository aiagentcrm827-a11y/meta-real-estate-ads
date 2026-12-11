# Bold Typography

| | |
|---|---|
| **الاستخدام** | عنوان قصير قوي هو الفكرة كلها. الكلمة هي الصورة. |
| **الجمهور** | جمهور سريع التمرير، حساس للرسالة المباشرة. |
| **نوع المشروع** | أي نوع |
| **المقاسات** | 1x1، 4x5، 16x9 |
| **الملف** | `design.json` |

## نقاط القوة

- أعلى وضوح على الموبايل
- بيشتغل من غير صورة قوية

## نقاط الضعف

- محتاج كلمة بطل قوية
- بيبان بسيط لو الكلمة ضعيفة

## المتغيرات

- عنوان فوق صورة معتمة
- عنوان بلا صورة

## القيود

- العنوان 2–4 كلمات
- ممنوع كيكر

## التشغيل

```bash
python3 engine/preflight.py projects/example/project.json \
  --design templates/feed/bold-typography/design.json --out out/bold-typography --preview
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
