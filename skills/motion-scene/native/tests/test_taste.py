import unittest
from native.taste import *
class TasteTests(unittest.TestCase):
    def test_take_not_always_last(self):
        takes=[Take(1),Take(2,conviction=0.95,emphasis=0.9,context_fit=0.9),
               Take(3,complete=False),Take(5,conviction=0.6,emphasis=0.6,context_fit=0.6)]
        self.assertEqual(pick_take(takes).n,2)
    def test_split_and_flashy(self):
        s=task_split(["silence_removal","pacing","music_choice"])
        self.assertEqual(s["automate"],["silence_removal"]); self.assertEqual(len(s["taste"]),2)
        self.assertFalse(flashy_audit([{"name":"whip"}])["ok"])
        self.assertTrue(flashy_audit([{"name":"whip","why":"beat drop"}])["ok"])
    def test_eye_friction_tier(self):
        eye=EditorsEye(); eye.watch("v",pacing="fast",music="low",eye_path="face",felt="tense")
        self.assertEqual(len(eye.apply_next_project()),1)
        tools=friction_to_tool([{"pain":"keyframe line","per_week":5},{"pain":"export","per_week":1}])
        self.assertEqual(tools[0]["action"],"build fix")
        self.assertIn("replaced_first",editor_tier(0.1,0.1))
        self.assertIn("compounds",editor_tier(0.8,0.8))
