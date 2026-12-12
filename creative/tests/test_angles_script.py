# -*- coding: utf-8 -*-
import json
import unittest
from pathlib import Path

from creative import angles as A
from creative import script as S
from creative import storyboard as SB
from creative.facts import Facts, numbers_in

ROOT = Path(__file__).resolve().parents[2]


def _facts(**over):
    data = json.loads((ROOT / "projects" / "example" / "project.json").read_text("utf-8"))
    for path, value in over.items():
        node = data
        keys = path.split(".")
        for k in keys[:-1]:
            node = node[k]
        node[keys[-1]] = value
    return Facts.from_project(data)


class AnglesTest(unittest.TestCase):
    def test_generates_between_5_and_10(self):
        res = A.generate(_facts())
        self.assertGreaterEqual(res["count"], 5)
        self.assertLessEqual(res["count"], 10)

    def test_every_angle_has_required_fields(self):
        res = A.generate(_facts())
        for a in res["angles"]:
            for key in ("id", "name", "audience", "objection", "hook", "headline",
                        "primary_text", "description", "cta", "hero_fact"):
                self.assertTrue(a.get(key), f"{a['id']} ناقص {key}")

    def test_no_invented_numbers(self):
        f = _facts()
        res = A.generate(f)
        allowed = f.allowed_numbers()
        for a in res["angles"]:
            for key in ("hook", "headline", "primary_text", "description"):
                for n in numbers_in(a[key]):
                    self.assertIn(n, allowed, f"{a['id']}.{key}: رقم مخترع {n}")

    def test_no_banned_claims(self):
        res = A.generate(_facts())
        for a in res["angles"]:
            blob = " ".join(a[k] for k in ("hook", "headline", "primary_text", "description"))
            for bad in A.BANNED:
                self.assertNotIn(bad, blob)

    def test_missing_facts_reduce_angles_not_invent(self):
        f = _facts(**{"content.price": "<السعر>", "content.installment": "<القسط>",
                      "content.offer": "<المقدم>"})
        res = A.generate(f)
        ids = {a["id"] for a in res["angles"]}
        self.assertNotIn("price_entry", ids)
        self.assertNotIn("installment", ids)
        self.assertNotIn("value_compare", ids)
        for a in res["angles"]:
            for need in a["facts_used"]:
                self.assertTrue(f.has(need))

    def test_too_little_data_keeps_only_brand_and_warns(self):
        f = _facts(**{"content.price": "<السعر>", "content.installment": "<القسط>",
                      "content.offer": "<المقدم>", "project.areas": "<المساحة>",
                      "project.location": "", "project.developer": "",
                      "content.delivery": "<التسليم>", "project.units": ""})
        res = A.generate(f)
        self.assertGreaterEqual(res["count"], 1)
        self.assertLess(res["count"], 5)
        self.assertEqual([a["id"] for a in res["angles"]], ["brand"])
        self.assertTrue(res["warnings"], "لازم تحذير إن البيانات ناقصة")

    def test_no_facts_at_all_refuses(self):
        f = _facts(**{"project.name": "", "brand.name": "", "content.price": "<السعر>",
                      "content.installment": "<القسط>", "content.offer": "<المقدم>",
                      "project.areas": "<المساحة>", "project.location": "",
                      "project.developer": "", "content.delivery": "<التسليم>",
                      "project.units": ""})
        with self.assertRaises(SystemExit):
            A.generate(f)

    def test_ready_stage_only_angle(self):
        f = _facts(**{"project.stage": "ready"})
        res = A.generate(f)
        self.assertIn("ready_now", {a["id"] for a in res["angles"]})


class ScriptTest(unittest.TestCase):
    def setUp(self):
        self.f = _facts()
        self.angle = A.generate(self.f)["angles"][0]
        self.script = S.build_script(self.angle, self.f)

    def test_scene_count_and_duration(self):
        self.assertGreaterEqual(len(self.script["scenes"]), 3)
        total = round(sum(s["dur"] for s in self.script["scenes"]), 2)
        self.assertAlmostEqual(total, self.script["total_duration"], places=2)

    def test_vo_matches_scenes(self):
        self.assertEqual(len(self.script["vo_lines"]), len(self.script["scenes"]))
        for v in self.script["vo_lines"]:
            self.assertLessEqual(len(v["text"].split()) / v["dur"], S.MAX_WORDS_PER_SEC + 0.5)

    def test_scenes_have_known_comps(self):
        allowed = {"band-up", "band-low", "hero-card", "side-block", "inset-frame",
                   "stat-row", "split-stack"}
        for s in self.script["scenes"]:
            self.assertIn(s["comp"], allowed)

    def test_storyboard_validation_clean(self):
        story = SB.enrich(self.script)
        self.assertEqual(SB.validate(story), [])
        self.assertTrue(SB.markdown(story).startswith("# ستوري بورد"))


if __name__ == "__main__":
    unittest.main()


class VoiceOverTest(unittest.TestCase):
    """الـVO لازم يطلع كلام منطوق: مفيش أرقام مكتوبة، ومفيش ادعاءات."""

    def test_vo_has_no_digits(self):
        from creative.facts import AR_DIGITS
        f = _facts()
        for angle in A.generate(f)["angles"]:
            sc = S.build_script(angle, f)
            for line in sc["vo_lines"]:
                for ch in line["text"]:
                    self.assertNotIn(ch, "0123456789" + AR_DIGITS,
                                     f"{angle['id']}/{line['scene']}: رقم في الـVO")

    def test_spoken_numbers(self):
        from creative.facts import spoken_number
        self.assertEqual(spoken_number(10), "عشرة")
        self.assertEqual(spoken_number(8000), "تمانية آلاف")
        self.assertEqual(spoken_number(2027), "ألفين وسبعة وعشرين")
        self.assertEqual(spoken_number(2400000), "مليونين وربعمية آلاف")
        self.assertEqual(spoken_number(27), "سبعة وعشرين")
