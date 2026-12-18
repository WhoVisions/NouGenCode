import unittest
from native.zoom import ZoomFollow
class ZoomTests(unittest.TestCase):
    def test_clamped_at_corner_fully_covered(self):
        z=ZoomFollow(zoom=2.0,target_zoom=2.0,deadzone=0,smoothing=1.0)
        r=z.update(0,0)
        self.assertEqual((r["x"],r["y"]),(0.0,0.0)); self.assertTrue(r["fully_covered"])
        r=z.update(1920,1080)
        self.assertEqual((r["x"]+r["w"],r["y"]+r["h"]),(1920.0,1080.0))
    def test_smooth_not_jump_and_deadzone(self):
        z=ZoomFollow(zoom=2.0,target_zoom=2.0)
        before=z.center; z.update(before[0]+10,before[1]+10)
        self.assertEqual(z.center,before)  # inside deadzone
        z.update(1500,800); self.assertLess(z.center[0],1500)  # eased, not snapped
    def test_toggle_zoom_eases(self):
        z=ZoomFollow(); self.assertEqual(z.toggle_zoom(2.5),2.5)
        for _ in range(200): z.update(960,540)
        self.assertAlmostEqual(z.zoom,2.5,places=3)
        self.assertEqual(z.toggle_zoom(),1.0)
