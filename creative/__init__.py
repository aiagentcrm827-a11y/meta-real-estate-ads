# -*- coding: utf-8 -*-
"""creative — نظام الإنتاج الإبداعي (Creative Production Module).

الطبقات:
  facts      → حقائق المشروع وتصنيفها مؤكد/ناقص
  angles     → 5–10 زوايا تسويقية
  script     → سيناريو + VO + نص على الشاشة + توقيت
  storyboard → مشاهد محددة لكل فيديو
  assets     → تجهيز الأصول البصرية وتصنيفها
  layout     → هندسة كل مقاس (إعادة تركيب مش قص)
  video      → محرك الفيديو (Pillow + ffmpeg)
  audio      → موسيقى ومؤثرات وVO والمزج
  qc         → بوابة الفحص الآلي
  pipeline   → التشغيل الكامل

المحرك القديم (engine/) ما بيتعدلش: بنستخدم منه stills.build/shot/text وأدوات القياس.
"""
__version__ = "0.1.0"
