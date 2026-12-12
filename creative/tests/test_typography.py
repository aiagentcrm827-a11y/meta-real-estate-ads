# -*- coding: utf-8 -*-
"""اختبارات محرك التايبوغرافي: التحميل، الهاش، التغطية، الوصل، الاتجاه المختلط."""
import hashlib
import json
import shutil
import tempfile
import unittest
from pathlib import Path

from creative import typography as TY

ROOT = Path(__file__).resolve().parents[2]
CAIRO = ROOT / "engine" / "assets" / "fonts" / "Cairo-VF.ttf"


class BuiltinTest(unittest.TestCase):
    def test_builtin_face_present(self):
        face = TY.resolve("Cairo")
        self.assertTrue(face.exists)
        self.assertTrue(face.builtin)

    def test_unknown_face_raises_no_silent_fallback(self):
        with self.assertRaises(TY.FontError):
            TY.resolve("NotARealFace")

    def test_coverage_complete(self):
        cov = TY.coverage(TY.resolve("Cairo"))
        for cat, data in cov.items():
            self.assertEqual(data["missing"], [], f"{cat}: محارف ناقصة")

    def test_joining(self):
        self.assertTrue(TY.joining(TY.resolve("Cairo"))["joined"])

    def test_mixed_direction(self):
        self.assertTrue(TY.mixed_direction(TY.resolve("Cairo"))["ok"])

    def test_weights_render(self):
        rep = TY.weights_report(TY.resolve("Cairo"))
        self.assertEqual(set(rep), {"400", "700", "900"})
        self.assertLess(rep["400"], rep["900"], "الوزن الغامق لازم يبقى أعرض")


class RegistryTest(unittest.TestCase):
    """registry صناعي: نثبت إن القارئ بيفهمه، وبيتحقق من الهاش، وبيرفض الغلط."""

    def setUp(self):
        self.dir = Path(tempfile.mkdtemp(prefix="fonts-"))
        self.file = self.dir / "Face.ttf"
        shutil.copy(CAIRO, self.file)
        self.sha = hashlib.sha256(self.file.read_bytes()).hexdigest()
        self.reg = self.dir / "fonts.json"

    def _write(self, sha):
        self.reg.write_text(json.dumps({"faces": [
            {"family": "Face", "file": "Face.ttf", "licence": "OFL 1.1",
             "source_url": "https://example.invalid/face", "sha256": sha}]},
            ensure_ascii=False), encoding="utf-8")

    def test_registry_parsed_and_verified(self):
        self._write(self.sha)
        face = TY.resolve("Face", self.reg)
        self.assertEqual(face.family, "Face")
        TY.verify(face)
        self.assertEqual(TY.coverage(face)["letters"]["missing"], [])

    def test_hash_mismatch_rejected(self):
        self._write("0" * 64)
        face = TY.resolve("Face", self.reg)
        with self.assertRaises(TY.FontError):
            TY.verify(face)

    def test_missing_file_rejected(self):
        self.reg.write_text(json.dumps([{"family": "Ghost", "file": "Ghost.ttf"}]),
                            encoding="utf-8")
        face = TY.resolve("Ghost", self.reg)
        with self.assertRaises(TY.FontError):
            TY.verify(face)

    def test_audit_reports_problems(self):
        self._write("0" * 64)
        rep = TY.audit(registry=self.reg)
        self.assertTrue(rep["problems"])


if __name__ == "__main__":
    unittest.main()
