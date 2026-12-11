# خطوط المحرك

| الدور | الملف | المصدر | الرخصة |
|---|---|---|---|
| headline (العنوان) | `Cairo-VF.ttf` — variation Black | Google Fonts — Cairo (Mohamed Gaber) | SIL Open Font License 1.1 — استخدام تجاري مسموح |
| detail / CTA / numbers | نفس `Cairo-VF.ttf` بأوزان Bold / Medium / Regular | Google Fonts — Cairo | SIL OFL 1.1 |
| بديل تفاصيل طويلة | `Amiri-Bold.ttf` · `Amiri-Regular.ttf` | Google Fonts — Amiri | SIL OFL 1.1 |
| بديل أرقام | `Alexandria-var.ttf` | Google Fonts — Alexandria | SIL OFL 1.1 |

**القرار المعتمد:** Cairo Black هو خط العناوين النهائي. فلسطين (KO Type) خرج من النظام: ملفه مش في الريبو ومش على Google Fonts، فكان بيكسر إعادة الإنتاج.

## التحميل

```bash
bash engine/assets/fonts/fetch_fonts.sh
```

بينزّل الأربعة ملفات من Google Fonts. الملفات نفسها **مش مرفوعة في الريبو** (`.gitignore` بيستثنيها) — كل مطور وCI بينزّلها مرة واحدة.

## قواعد ثابتة

- **ممنوع** بانوراما نسخ (ملفه تالف: الجيم بتطلع مربع) وبادين ديسبلاي (اتشال بقرار رجب).
- التصميم الواحد بعائلة واحدة أساسية + توكنات رقمية. ممنوع خلط عائلات.
- أي خط جديد لازم يغطي العربية كاملة وله وزن Black، ويتسجل في `project.json > brand.fonts` بمصدره.
