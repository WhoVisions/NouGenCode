import unittest
from native.mobile import MobileProject, LAYERS, ANIMATION_PRINCIPLES
class MobileTests(unittest.TestCase):
    def test_split_trim_delete_flow(self):
        p=MobileProject(); p.import_clip("walk.mp4",15,source_mb=400)
        p.seek(5); left,right=p.split_at_cti()
        self.assertEqual((left.duration,right.duration),(5,10))
        p.delete(1); self.assertEqual(p.duration,5)
    def test_transition_at_join_and_export(self):
        p=MobileProject(); p.import_clip("a",5); p.import_clip("b",5)
        self.assertEqual(p.add_transition(0,"black"),"black")
        with self.assertRaises(ValueError): p.add_transition(1)
        ex=p.export_settings(); self.assertEqual((ex["resolution"],ex["fps"],ex["mode"]),("1080p",30,"manual"))
    def test_layers_and_principles(self):
        self.assertEqual(LAYERS[0],"video_audio"); self.assertEqual(len(ANIMATION_PRINCIPLES),12)
