import unittest
from native.designloop import *
class DesignLoopTests(unittest.TestCase):
    def test_critics_argue_until_agree(self):
        panel=CriticPanel()
        out=panel.loop([{"spacing":0.9,"type":0.6},{"spacing":0.9,"type":0.85}])
        self.assertTrue(out["agree"]); self.assertEqual(out["rounds"],2)
        self.assertEqual(panel.review({"motion":0.5})["fix_first"],"motion")
    def test_hacks_gate_sample_draft(self):
        self.assertEqual(len(HACKS),5)
        g=approval_gate(["a","b"],["a"]); self.assertEqual(g["hold"],["b"])
        self.assertTrue(sample_first(600)["commit_after_sample"])
        d=cheap_draft(30); self.assertEqual(d["storyboard_photos"],6)
    def test_delegate_library_route(self):
        plan=delegate([{"name":"cuts"},{"name":"design","hard":True}])
        self.assertEqual(plan[0]["model"],"opus"); self.assertEqual(plan[1]["model"],"fable")
        lib=AnimationLibrary(); lib.save("vox",{}); lib.save("lego",{})
        self.assertEqual(lib.savings(10)["avoided_rebuild_cost"],10)
        prices={"cheap":{"price":1,"quality":0.6},"best":{"price":5,"quality":0.95}}
        self.assertEqual(model_route("menial",prices),"cheap")
        self.assertEqual(model_route("design",prices),"best")
