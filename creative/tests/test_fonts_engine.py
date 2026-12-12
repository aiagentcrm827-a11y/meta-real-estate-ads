# -*- coding: utf-8 -*-
"""اختبارات محرك التايبوغرافي ومسار VO البشري.

كل اختبار هنا بيقيس حاجة حقيقية في الملفات المرسومة أو المقاسات، مش بيقارن
إعدادات بنفسها.
"""
import json
import tempfile
import unittest
from pathlib import Path

import numpy as np

from creative import angles as A
from creative import assets as AST
from creative import audio as AUD
from creative import demo as DEMO
from creative import fonts as F
from creative import layout as LAY
from creative import script as SCR
from creative import typography as TY
from creative import video as VID
from creative import vo as VO
from creative.facts import Facts

ROOT = Path(__file__).resolve().parents[2]


def _project(tmp):
    p = DEMO.write_project(Path(tmp) / "data")
    return Path(p), json.loads(Path(p).read_text(encoding="utf-8"))


def _renderer(project, facts, fid="9x16", fps=6):
    shots, photo_dir = AST.shots_map(project)
    params = LAY.format_params(project, facts, fid, shots, photo_dir)
    params["_comp_map"] = {c: LAY.comp_for(fid, c) for c in
                           ("band-up", "band-low", "hero-card", "side-block",
                            "inset-frame", "stat-row", "split-stack")}
    chosen = SCR.build_script(A.generate(facts)["angles"][0], facts)
    return VID.FrameRenderer(params, [dict(s) for s in chosen["scenes"]], fps=fps)


class LibraryTest(unittest.TestCase):
    """المكتبة: سبع واجهات OFL، هاشات مطابقة، وتغطية عربية حقيقية."""

    def test_seven_display_faces_present_and_verified(self):
        disp = [f for f in TY.faces() if not f.builtin]
        self.assertEqual(len(disp), 7, [f.family for f in disp])
        for face in disp:
            TY.verify(face)  # هاش مطابق للـregistry أو بيوقف
            self.assertTrue(face.licence.startswith("SIL Open Font License"))

    def test_every_face_covers_arabic_letters_and_digits(self):
        for face in TY.faces():
            cov = TY.coverage(face)
            for cat in ("letters", "hamza", "arabic_digits", "latin_digits"):
                self.assertEqual(cov[cat]["missing"], [], f"{face.family} ناقص {cat}")

    def test_every_face_joins_letters(self):
        for face in TY.faces():
            self.assertTrue(TY.joining(face)["joined"], face.family)

    def test_real_gaps_are_reported_not_hidden(self):
        """الفجوات الحقيقية في المكتبة معلنة، ومش بتتحل بخط تاني."""
        gaps = {f["family"]: (f.get("missing") or {}) for f in TY.audit()["faces"]}
        self.assertIn("²", gaps["Lalezar"].get("units", []) + gaps["Lalezar"].get("symbols", []))
        self.assertIn("٪", gaps["Blaka"].get("arabic_separators", []))
        self.assertIn("·", gaps["Jomhuria"].get("symbols", []))


class EngineTest(unittest.TestCase):
    """المحرك: أوزان مطبّقة، تغطية مفحوصة، مفيش fallback صامت."""

    def test_variable_weight_is_applied(self):
        e = F.Engine()
        self.assertEqual(e.resolve_weight("headline")["applied"], 900)
        w400 = e.font("detail", 100).getlength("شقة", direction="rtl", language="ar")
        w900 = e.font("headline", 100).getlength("شقة", direction="rtl", language="ar")
        self.assertGreater(w900, w400 + 2, "الوزن مش بيتطبق على المحور")

    def test_static_face_weight_is_declared_not_faked(self):
        e = F.Engine({"brand": {"fonts": {"display": "Rakkas"}}})
        r = e.resolve_weight("headline")
        self.assertEqual(r["requested"], 900)
        self.assertEqual(r["applied"], 400, "خط ثابت ما ينفعش ياخد 900")
        self.assertIn("ثابت الوزن", r["note"])

    def test_missing_glyph_stops_the_draw(self):
        e = F.Engine({"brand": {"fonts": {"display": "Lalezar"}}})
        with self.assertRaises(F.MissingGlyph) as ctx:
            e.check_text("سعر المتر ٢٥٬٠٠٠ ج.م/م²", "headline")
        self.assertIn("²", str(ctx.exception))

    def test_unknown_family_raises(self):
        with self.assertRaises(F.FontError):
            F.Engine({"brand": {"fonts": {"display": "NotAFont"}}}).face("display")

    def test_corrupt_file_is_refused(self):
        """هاش مش مطابق = رفض، مش استعمال صامت لملف تاني."""
        face = F.TY.resolve("Rakkas")
        orig = face.file.read_bytes()
        eng = F.Engine({"brand": {"fonts": {"display": "Rakkas"}}})
        try:
            face.file.write_bytes(orig + b"\x00")
            with self.assertRaises(F.FontError):
                eng.face("display")
        finally:
            face.file.write_bytes(orig)

    def test_per_format_weight_override(self):
        proj = {"brand": {"fonts": {"weights": {"9x16": {"headline": 700}}}}}
        self.assertEqual(F.Engine(proj, fmt="9x16").resolve_weight("headline")["applied"], 700)
        self.assertEqual(F.Engine(proj, fmt="4x5").resolve_weight("headline")["applied"], 900)

    def test_manifest_declares_no_silent_fallback(self):
        m = F.Engine(fmt="9x16").manifest()
        self.assertFalse(m["silent_fallback"])
        self.assertEqual(m["slots"]["display"]["weight_mode"], "variable")
        self.assertEqual(m["weights"]["headline"]["applied"], 900)

    def test_brush_matches_legacy_book(self):
        """الواجهة القديمة زي ما هي: نفس القياس بالظبط لخط Cairo."""
        import stills
        book = stills.Book(ROOT / "engine" / "assets" / "fonts" / "Cairo-VF.ttf")
        brush = F.Brush(F.Engine())
        for size, weight in ((40, 700), (118, 900), (30, 400)):
            self.assertAlmostEqual(brush.w("مقدم ١٠٪ بس", size, weight),
                                   book.w("مقدم ١٠٪ بس", size, weight), places=6)


class DrawPathTest(unittest.TestCase):
    """المحرك بيوصل للإطارات فعلًا، والافتراضي ما بيغيّرش ولا بكسل."""

    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.mkdtemp(prefix="cpm-fonts-")
        cls.path, cls.project = _project(cls.tmp)
        cls.facts = Facts.load(cls.path)

    def test_default_policy_is_pixel_identical_to_legacy(self):
        import stills
        r_new = _renderer(self.project, self.facts)
        r_old = _renderer(self.project, self.facts)
        r_old.st.B = stills.Book(Path(r_old.p["_fonts_dir"]) / r_old.p["font"]["file"])
        n = r_new.frame_count
        for i in range(0, n, 7):
            self.assertEqual(r_new.frame(i).tobytes(), r_old.frame(i).tobytes(),
                             f"إطار {i} اتغير عن المحرك القديم")

    def test_display_face_reaches_the_frames(self):
        proj = json.loads(json.dumps(self.project))
        proj.setdefault("brand", {}).setdefault("fonts", {})["display"] = "Changa"
        a = _renderer(self.project, self.facts).frame(0).tobytes()
        b = _renderer(proj, self.facts).frame(0).tobytes()
        self.assertNotEqual(a, b, "تغيير خط العناوين ما وصلش للرسم")

    def test_all_formats_render_with_display_face(self):
        """الوزن والخط لكل مقاس: كل المقاسات بتترسم بخط الدِسبلاي من غير سقوط."""
        proj = json.loads(json.dumps(self.project))
        proj.setdefault("brand", {}).setdefault("fonts", {})["display"] = "Changa"
        for fid in ("9x16", "4x5", "1x1", "16x9"):
            r = _renderer(proj, self.facts, fid=fid)
            img = r.frame(1)
            self.assertEqual(img.size, (r.W, r.H))
            self.assertGreater(len(set(img.convert("L").getdata())), 8)


class VOTest(unittest.TestCase):
    """مسار VO: قراءة المقاطع، إعادة التوقيت، ورفض عدم التطابق."""

    def _stems(self, durs):
        d = Path(tempfile.mkdtemp(prefix="cpm-vo-"))
        for i, dur in enumerate(durs, start=1):
            n = int(dur * 24000)
            t = np.arange(n) / 24000.0
            sig = (0.3 * np.sin(2 * np.pi * 220 * t)).astype(np.float32)
            AUD._write_wav(d / f"scene-{i}.wav", np.stack([sig, sig], axis=1), sr=24000)
        return d

    def test_scan_finds_stems_and_alternates(self):
        d = self._stems([1.0, 1.5, 2.0])
        AUD._write_wav(d / "scene-2b.wav", np.zeros((24000, 2), dtype=np.float32), sr=24000)
        rep = VO.scan(d)
        self.assertEqual(rep["count"], 3)
        self.assertEqual([s["scene"] for s in rep["stems"]], [1, 2, 3])
        self.assertEqual(len(rep["alternates"]), 1)
        self.assertAlmostEqual(rep["total"], 4.5, places=2)

    def test_retime_extends_short_scenes_only(self):
        d = self._stems([1.0, 3.0])
        rep = VO.scan(d)
        scenes = [{"dur": 2.0}, {"dur": 2.0}]
        rt = VO.retime(scenes, rep, lead=0.15, tail=0.35)
        self.assertAlmostEqual(rt["scenes"][0]["dur"], 2.0, places=3)
        self.assertAlmostEqual(rt["scenes"][1]["dur"], 3.5, places=3)
        self.assertAlmostEqual(rt["total"], 5.5, places=3)

    def test_retime_refuses_mismatch(self):
        d = self._stems([1.0, 1.0])
        with self.assertRaises(VO.VOError):
            VO.retime([{"dur": 1.0}], VO.scan(d))

    def test_placement_lands_on_scene_starts(self):
        d = self._stems([0.5, 0.5])
        rep = VO.scan(d)
        scenes = [{"dur": 2.0}, {"dur": 2.0}]
        track, rows = VO.place(rep, scenes, 4.0)
        self.assertEqual(track.shape[0], 4 * 48000)
        self.assertAlmostEqual(rows[0]["at"], 0.15, places=3)
        self.assertAlmostEqual(rows[1]["at"], 2.15, places=3)
        self.assertGreater(float(np.abs(track).max()), 0.01, "المسار فاضي")


if __name__ == "__main__":
    unittest.main()
