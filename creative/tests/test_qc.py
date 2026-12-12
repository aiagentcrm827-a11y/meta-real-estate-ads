# -*- coding: utf-8 -*-
import json
import unittest
from pathlib import Path

from creative import angles as A
from creative import qc
from creative import script as S
from creative import storyboard as SB
from creative.facts import Facts

ROOT = Path(__file__).resolve().parents[2]


class QcTest(unittest.TestCase):
    def setUp(self):
        data = json.loads((ROOT / "projects" / "example" / "project.json").read_text("utf-8"))
        self.facts = Facts.from_project(data)
        self.angle = A.generate(self.facts)["angles"][0]
        self.story = SB.enrich(S.build_script(self.angle, self.facts))

    def test_contrast_math(self):
        self.assertAlmostEqual(qc.contrast("#000000", "#FFFFFF"), 21.0, places=1)
        self.assertAlmostEqual(qc.contrast("#17352A", "#17352A"), 1.0, places=2)
        self.assertGreater(qc.contrast("#17352A", "#F6F1E7"), 4.5)

    def test_clean_copy_passes(self):
        rep = qc.Report()
        qc.check_copy(rep, self.facts, self.angle, self.story)
        self.assertTrue(all(c["status"] == "pass" for c in rep.checks))

    def test_invented_number_fails(self):
        story = json.loads(json.dumps(self.story))
        story["scenes"][0]["headline"] = "مقدم ٣٧٪"
        rep = qc.Report()
        qc.check_copy(rep, self.facts, self.angle, story)
        self.assertIn("numbers.source", [c["id"] for c in rep.failures])

    def test_banned_claim_fails(self):
        angle = dict(self.angle, primary_text="فرصة العمر في المشروع")
        rep = qc.Report()
        qc.check_copy(rep, self.facts, angle, self.story)
        self.assertIn("claims.banned", [c["id"] for c in rep.failures])

    def test_layout_outside_safe_fails(self):
        rep = qc.Report()
        qc.check_layout(rep, [{"format": "9x16", "scene": "s1", "w": 1080, "h": 1920,
                               "safe": {"top": 200, "bottom": 300, "side": 60},
                               "ink_box": [10, 10, 900, 200]}])
        self.assertIn("layout.safe", [c["id"] for c in rep.failures])

    def test_release_requires_final_mode(self):
        rep = qc.Report()
        rep.add("numbers.source", True, "ok")
        self.assertTrue(rep.as_dict("sample")["technical_pass"])
        self.assertFalse(rep.as_dict("sample")["release_ok"])
        self.assertTrue(rep.as_dict("final")["release_ok"])


if __name__ == "__main__":
    unittest.main()


class NewGatesTest(unittest.TestCase):
    """الفحوص اللي اتضافت بعد مراجعة البكسلات: لازم تفشل على العيب الحقيقي."""

    def _lr(self, fid="9x16", elements=None, overflow=None):
        return {"format": fid, "scene": "s1", "w": 1080, "h": 1920,
                "safe": {"top": 180, "bottom": 320, "side": 64},
                "ink": "#FFFFFF", "fill": "#0B1F3A",
                "ink_box": [100, 200, 900, 500], "panel": [0, 0, 1080, 520],
                "elements": elements or [], "overflow": overflow or []}

    def test_clipped_text_fails(self):
        from creative import qc as QC
        rep = QC.Report()
        lr = self._lr(elements=[{"role": "kicker", "box": [-40, 200, 900, 260]}])
        QC.check_marks_inside(rep, [lr])
        self.assertFalse(rep.as_dict("sample")["technical_pass"])

    def test_overflow_inside_safe_still_fails(self):
        from creative import qc as QC
        rep = QC.Report()
        lr = self._lr(elements=[{"role": "headline", "box": [70, 200, 1000, 400]}],
                      overflow=[{"role": "headline", "text": "x", "width": 990, "maxw": 860}])
        QC.check_marks_inside(rep, [lr])
        self.assertFalse(rep.as_dict("sample")["technical_pass"])

    def test_clean_layout_passes(self):
        from creative import qc as QC
        rep = QC.Report()
        lr = self._lr(elements=[{"role": "headline", "box": [100, 200, 900, 400]}])
        QC.check_marks_inside(rep, [lr])
        self.assertTrue(rep.as_dict("sample")["technical_pass"])

    def test_missing_field_in_one_format_fails(self):
        from creative import qc as QC
        rep = QC.Report()
        a = self._lr("9x16", elements=[{"role": "kicker", "box": [100, 200, 900, 260]},
                                       {"role": "detail", "box": [100, 300, 900, 340]}])
        b = self._lr("1x1", elements=[{"role": "kicker", "box": [100, 200, 900, 260]}])
        QC.check_field_parity(rep, [a, b])
        self.assertFalse(rep.as_dict("sample")["technical_pass"])
        self.assertIn("detail", json.dumps(rep.as_dict("sample"), ensure_ascii=False))

    def test_palette_mismatch_fails(self):
        from creative import qc as QC
        from PIL import Image
        import tempfile
        d = Path(tempfile.mkdtemp(prefix="cmo-pal-"))
        Image.new("RGB", (200, 200), (23, 52, 43)).save(d / "static-9x16.png")
        rep = QC.Report()
        QC.check_palette_parity(rep, {"green": "#0B1F3A"}, d)
        self.assertFalse(rep.as_dict("sample")["technical_pass"])

    def test_palette_match_passes(self):
        from creative import qc as QC
        from PIL import Image
        import tempfile
        d = Path(tempfile.mkdtemp(prefix="cmo-pal2-"))
        Image.new("RGB", (200, 200), (11, 31, 58)).save(d / "static-9x16.png")
        rep = QC.Report()
        QC.check_palette_parity(rep, {"green": "#0B1F3A"}, d)
        self.assertTrue(rep.as_dict("sample")["technical_pass"])
