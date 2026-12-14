import unittest
from native.aiedit import *
class AiEditTests(unittest.TestCase):
    def test_classes_and_sources(self):
        self.assertEqual(classify(True,True),"face_long")
        self.assertEqual(classify(False,False),"faceless_short")
        self.assertEqual(len(sources_needed(True)),3); self.assertEqual(len(sources_needed(False)),2)
    def test_vad_and_mistake_filter(self):
        energy=[0.2]*100+[0.0]*50+[0.2]*100+[0.0]*50+[0.2]*100
        segs=vad_segments(energy,texts=["hi I'm Nick","in this video I'll show you","in this video I'll show you"])
        self.assertEqual(len(segs),3)
        kept=filter_mistakes(segs); self.assertEqual(len(kept),2)
        bad=[Segment(0,1,"ah I screwed up let's restart"),Segment(1,2,"go")]
        self.assertEqual(len(filter_mistakes(bad)),1)
    def test_library_match_expand_arrange(self):
        lib=MotionLibrary([GraphicTemplate("funnel","data",("leads","funnel")),
                           GraphicTemplate("tree","structure",("delegation","team"))])
        self.assertEqual(lib.match("our funnel of leads").name,"funnel")
        self.assertEqual(lib.expand_plan(50,5),[10]*5)
        plan=arrange([Segment(0,2,"leads funnel")],lib)
        self.assertIn("hook_footage",plan[0]["layers"])
        self.assertIn("motion_graphics:funnel",plan[0]["layers"])
    def test_style_variants_and_loop_and_compute(self):
        a=StyleAnchor(); self.assertEqual(len(a.variants([("serif","sans"),("chakra","chakra")],["paper","ember"])),4)
        loop=AutomateLoop(); loop.advance("fix"); loop.advance("skill"); loop.advance("optimize",seconds=120)
        self.assertEqual(loop.benchmark(60)["speedup"],2.0)
        self.assertEqual(compute_route(2,1)["route"],"neocloud")
        self.assertEqual(compute_route(2,5)["route"],"dedicated_vps")
