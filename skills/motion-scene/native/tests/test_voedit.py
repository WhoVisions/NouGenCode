import unittest
from native.voedit import *
from native.aiedit import Segment
class VoEditTests(unittest.TestCase):
    def test_yaml_fix_keeps_words(self):
        fixed=fix_yaml_description("description: edits video: fast")
        self.assertIn('"edits video: fast"',fixed)
    def test_cutlist_captions_pauses(self):
        segs=[Segment(0,2,"strong open"),Segment(2,3,"strong open"),Segment(3,5,"sort of weak")]
        kinds=[m["kind"] for m in cut_list(segs)]
        self.assertIn("repetition",kinds); self.assertIn("weak",kinds)
        self.assertTrue(all(len(c.split())<=8 for c in caption_chunks(" ".join(["w"]*20))))
        self.assertEqual(tighten_pauses([{"start":1,"end":3}])[0]["new_len"],0.3)
    def test_sound_frames_mistakes(self):
        self.assertEqual(sound_rules()["sfx_limit"],4)
        self.assertEqual(frame_check(52)[-1],52.0)
        self.assertEqual(len(mistakes_log()["mistakes"]),3)
