# projects/ — المشاريع

كل مشروع في مجلد مستقل:

```
projects/<slug>/
├── project.json    # البيانات اللي المحرك بيقراها
├── data.md         # السرد الكامل + المصادر
├── assets/         # صورة المشروع واللوجو
└── README.md       # نظرة سريعة + مصدر الحقيقة
```

## إضافة مشروع جديد

1. `cp projects/_template.md projects/<slug>/data.md` واملأه.
2. `cp engine/templates/project-template.json projects/<slug>/project.json` واملأه.
3. حط الصورة واللوجو في `assets/`.
4. `python3 engine/preflight.py projects/<slug>/project.json --out out/<slug> --preview`
5. عدّل لحد ما التحذيرات تبقى صفر.
6. بعد تأكيد المطور للأرقام: `numbers_confirmed_by_developer: true` → إنتاج.

**مفيش كود بيتعدل عشان تضيف مشروع.** لو احتجت تعدل كود، ده باج في النظام.

## المشاريع الحالية

| المشروع | الحالة | الأرقام مؤكدة؟ |
|---|---|---|
| `okardia-gardens` | قيد التسويق | ❌ لأ — ملف البيع، مش تأكيد مطور |
| `example` | مشروع تجريبي (بيانات Placeholder) | ❌ لأ — بيانات وهمية للاختبار |

## قواعد
- ممنوع استخدام بيانات مشروع في مشروع تاني.
- ممنوع تجميع مقدم من نظام سداد مع مدة من نظام تاني.
- كل رقم مرتبط بمصدره في `provenance.source`.
- ممنوع صورة مش مصرح بها.
