import unittest
from native.workflow import *
from native.aiedit import Segment
class WorkflowTests(unittest.TestCase):
    def test_gates_and_beat_rerender(self):
        w=EditWorkflow(); segs=[Segment(i*10,i*10+9,f"line {i}") for i in range(6)]
        beats=w.storyboard(segs); self.assertGreaterEqual(len(beats),3)
        with self.assertRaises(ValueError): w.render_plan()
        w.rough_cut_approved=w.storyboard_approved=True
        plan=w.render_plan(); self.assertEqual(plan["skip_beats"],[])
        w.note(beats[1].start+1,"more motion here")
        applied=w.apply_notes(); self.assertEqual(applied["rerender_beats"],[beats[1].n])
        plan2=w.render_plan(changed=applied["rerender_beats"])
        self.assertEqual(plan2["render_beats"],[beats[1].n])
    def test_rough_cut_and_curation_and_render(self):
        issues=rough_cut_check([Segment(0,2,"hi"),Segment(3,4,"um")])
        self.assertEqual(len(issues),2)
        c=curate_sounds([{"name":f"s{i}","yay":i<20} for i in range(30)],keep=15)
        self.assertEqual(len(c["kept"]),15); self.assertEqual(len(c["overflow"]),5)
        self.assertEqual(render_path({"gpu":"NVIDIA RTX"})["encoder"],"nvenc")
    def test_variants_and_template(self):
        v=variants(hooks=["h1","h2","h3"],recolors=["sky","charcoal"])
        self.assertEqual(len(v["variants"]),5)
        self.assertEqual(EditWorkflow().evolve_template(),"template-1 v2")
