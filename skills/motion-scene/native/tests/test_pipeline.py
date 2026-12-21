import unittest
from native.pipeline import *
class PipelineTests(unittest.TestCase):
    def test_orchestrator_review_gate(self):
        self.assertTrue(Orchestrator().run("raw.mp4")["exported"])
        stopped=Orchestrator().run("raw.mp4",approve_review=False)
        self.assertEqual(stopped["stopped_at"],"human_review")
    def test_rough_audio_grade(self):
        words=[{"word":"hello"},{"word":"um"},{"word":"world"}]
        self.assertEqual(rough_cut(words)["cut_fillers"],1)
        self.assertEqual(audio_polish(-12)["gain_db"],6.0)
        self.assertTrue(color_grade(has_adjustment_layer=False)["create_adjustment_layer"])
    def test_sfx_preset_bridge_export(self):
        self.assertEqual(len(synth_sfx("click",0.01)),480)
        p=bake_preset({},["center captions","blue theme"])
        self.assertEqual(p["revision_rounds"],1); self.assertEqual(len(p["learned"]),2)
        self.assertTrue(bridge_reconnect([{"via":"restart","connected":True}])["connected"])
        self.assertFalse(export_once({})["reencode"])
        self.assertEqual(Department("video-editor","master").scope,"project")
