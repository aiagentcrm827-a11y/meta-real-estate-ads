# -*- coding: utf-8 -*-
"""اختبارات محرك الفيديو: MP4 حقيقي + حتمية + حركة + صوت."""
import json
import subprocess
import tempfile
import unittest
from pathlib import Path

from creative import assets as AST
from creative import audio as AUD
from creative import layout as LAY
from creative import video as VID
from creative.facts import Facts

ROOT = Path(__file__).resolve().parents[2]
SCENES = [
    {"id": "s1", "dur": 1.0, "comp": "band-up", "shot": "hero", "motion": "push",
     "kicker": "مشروع تجريبي", "headline": "مقدم ١٠٪", "transition": "fade",
     "vo": "سطر أول"},
    {"id": "s2", "dur": 1.0, "comp": "hero-card", "shot": "facade", "motion": "pull",
     "price": {"value": "١٠٪", "unit": "مقدم"}, "cta": True, "transition": "cut",
     "vo": "سطر تاني"},
]


class VideoTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        data = json.loads((ROOT / "projects" / "example" / "project.json").read_text("utf-8"))
        cls.facts = Facts.from_project(data)
        shots, photo_dir = AST.shots_map(data)
        cls.params = LAY.format_params(data, cls.facts, "1x1", shots, photo_dir)
        cls.tmp = Path(tempfile.mkdtemp(prefix="creative-video-"))

    def _renderer(self, fmt="1x1"):
        params = self.params if fmt == "1x1" else LAY.format_params(
            json.loads((ROOT / "projects" / "example" / "project.json").read_text("utf-8")),
            self.facts, fmt, *AST.shots_map(json.loads(
                (ROOT / "projects" / "example" / "project.json").read_text("utf-8"))))
        return VID.FrameRenderer(params, SCENES, fps=30)

    def test_frames_drawn(self):
        r = self._renderer()
        f0 = r.frame(3)
        self.assertEqual(f0.size, (1080, 1080))
        self.assertGreater(len(set(f0.convert("L").getdata())), 4, "الإطار فاضي")

    def test_mp4_is_real_and_decodable(self):
        r = self._renderer()
        out = self.tmp / "test-1x1.mp4"
        info = r.render(out, crf=28, preset="ultrafast")
        self.assertTrue(out.exists())
        probe = subprocess.run(["ffprobe", "-v", "error", "-show_entries",
                                "stream=codec_name,width,height", "-of", "json", str(out)],
                               capture_output=True, text=True)
        data = json.loads(probe.stdout)
        v = [s for s in data["streams"] if s["codec_name"] == "h264"]
        self.assertTrue(v, "مفيش مسار h264")
        self.assertEqual((v[0]["width"], v[0]["height"]), (1080, 1080))
        dec = subprocess.run(["ffmpeg", "-v", "error", "-i", str(out), "-f", "null", "-"],
                             capture_output=True, text=True)
        self.assertEqual(dec.returncode, 0, dec.stderr[-300:])
        self.assertGreater(info["size_bytes"], 5000)

    def test_render_is_deterministic(self):
        r = self._renderer()
        a = r.render(self.tmp / "det-a.mp4", crf=30, preset="ultrafast")
        r2 = self._renderer()
        b = r2.render(self.tmp / "det-b.mp4", crf=30, preset="ultrafast")
        self.assertEqual(a["sha256"], b["sha256"], "الملف مش حتمي")

    def test_motion_between_scenes(self):
        r = self._renderer()
        a = r.frame(5).tobytes()
        b = r.frame(40).tobytes()
        self.assertNotEqual(a, b)

    def test_audio_track_builds_and_mixes(self):
        script = {"total_duration": 2.0, "scenes": SCENES,
                  "vo_lines": [{"scene": "s1", "start": 0.1, "dur": 1.0, "text": "سطر أول"},
                               {"scene": "s2", "start": 1.1, "dur": 1.0, "text": "سطر تاني"}]}
        info = AUD.build(script, self.tmp / "audio")
        self.assertTrue(Path(info["path"]).exists())
        self.assertIn(info["vo_status"], ("guide", "real"))
        self.assertGreater(info["measured"].get("rms_db", -99), -40)

    def test_video_with_audio_has_two_streams(self):
        r = self._renderer()
        script = {"total_duration": 2.0, "scenes": SCENES,
                  "vo_lines": [{"scene": "s1", "start": 0.1, "dur": 1.0, "text": "سطر أول"}]}
        info = AUD.build(script, self.tmp / "audio2")
        out = self.tmp / "with-audio.mp4"
        r.render(out, audio=info["path"], crf=30, preset="ultrafast")
        probe = subprocess.run(["ffprobe", "-v", "error", "-show_entries",
                                "stream=codec_type", "-of", "json", str(out)],
                               capture_output=True, text=True)
        kinds = [s["codec_type"] for s in json.loads(probe.stdout)["streams"]]
        self.assertIn("video", kinds)
        self.assertIn("audio", kinds)


if __name__ == "__main__":
    unittest.main()
