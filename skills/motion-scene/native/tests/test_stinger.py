import unittest

class VideoStingerTests(unittest.TestCase):
    def test_swap_frame_and_alpha(self):
        from native.stinger import VideoStinger
        v=VideoStinger(path="sting.webm", fps=30, duration_ms=1000, swap_frame=15)
        self.assertEqual(v.swap_ms, 500.0)
        self.assertEqual(v.state_at(499)["visible"], "A")
        self.assertEqual(v.state_at(500)["visible"], "B")
        self.assertEqual(v.validate(), [])
    def test_no_alpha_covers_and_invalid_state(self):
        from native.stinger import VideoStinger
        self.assertTrue(VideoStinger(path="x.mp4", has_alpha=False).covers_scene)
        bad=VideoStinger(path="")
        self.assertEqual(bad.status, "No Stinger Video Loaded")
        self.assertIsNone(bad.state_at(100)["overlay"])
