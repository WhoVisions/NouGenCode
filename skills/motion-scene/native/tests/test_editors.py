import unittest
from native.editors import EDITORS, BONUS, pick, compare
class EditorTests(unittest.TestCase):
    def test_qualification(self):
        self.assertTrue(all(e.qualifies for e in EDITORS))
        clip=[e for e in BONUS if e.name=="Clipchamp"][0]
        self.assertFalse(clip.qualifies); self.assertIn("branded watermark",clip.disqualifiers())
    def test_pick_by_skill_platform_need(self):
        self.assertEqual(pick("linux","beginner").name,"OpenShot")
        self.assertEqual(pick("windows","pro").name,"DaVinci Resolve")
        self.assertEqual(pick("windows","pro",needs=("motion_tracking",)).name,"VSDC")
        self.assertIsNone(pick("ios","pro"))
    def test_compare_shape(self):
        rows=compare(["Shotcut","Clipchamp"]); self.assertEqual(len(rows),2)
        self.assertTrue(rows[0]["qualifies"])
