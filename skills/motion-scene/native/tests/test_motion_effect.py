import os, sys, unittest
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from motion_effect import (Transform, SceneItem, MotionSpec, MotionFilter,
    plan_transition, sample_transition, diagnose_transition,
    diagnose_filter, ease, cubic_bezier, PRESETS)

T = Transform

class TestEaseBezier(unittest.TestCase):
    def test_endpoints_all_easings(self):
        for name in ("linear","ease_in","ease_out","ease_in_out","smoothstep"):
            self.assertEqual(ease(name,0),0); self.assertEqual(ease(name,1),1)
    def test_clamp(self):
        self.assertEqual(ease("linear",-2),0); self.assertEqual(ease("linear",5),1)
    def test_unknown_easing(self):
        with self.assertRaises(ValueError): ease("bounce",.5)
    def test_acceleration_warps(self):
        self.assertLess(ease("linear",.5,2.0),.5)
        self.assertEqual(ease("linear",1,3.0),1)
    def test_bad_acceleration(self):
        with self.assertRaises(ValueError): ease("linear",.5,0)
    def test_bezier_endpoints_and_mid(self):
        p=cubic_bezier((0,0),(0,100),(100,100),(100,0),0); self.assertEqual(p,(0,0))
        p=cubic_bezier((0,0),(0,100),(100,100),(100,0),1); self.assertEqual(p,(100,0))
        x,y=cubic_bezier((0,0),(0,100),(100,100),(100,0),.5)
        self.assertAlmostEqual(x,50); self.assertAlmostEqual(y,75)

class TestTransform(unittest.TestCase):
    def test_negative_position_allowed(self):
        self.assertEqual(T(x=-50,y=-20,w=10,h=10).x,-50)
    def test_negative_size_rejected(self):
        with self.assertRaises(ValueError): T(w=-1)
    def test_scaled_about_center(self):
        s=T(x=0,y=0,w=100,h=50).scaled_about_center(0)
        self.assertEqual((s.x,s.y,s.w,s.h),(50,25,0,0))

class TestTransition(unittest.TestCase):
    def setUp(self):
        self.prev=[SceneItem("cam",T(0,0,100,100)),SceneItem("old",T(200,0,50,50))]
        self.nxt=[SceneItem("cam",T(300,100,200,200)),SceneItem("new",T(0,300,80,80))]
    def test_kinds(self):
        kinds={s.source:s.kind for s in plan_transition(self.prev,self.nxt)}
        self.assertEqual(kinds,{"cam":"move","old":"zoom_out","new":"zoom_in"})
    def test_move_midpoint_linear(self):
        m=sample_transition(plan_transition(self.prev,self.nxt),.5)["cam"]
        self.assertEqual((m.x,m.y,m.w,m.h),(150,50,150,150))
    def test_zoom_out_ends_invisible_centered(self):
        m=sample_transition(plan_transition(self.prev,self.nxt),1)["old"]
        self.assertEqual((m.w,m.h,m.opacity),(0,0,0)); self.assertEqual(m.center,(225,25))
    def test_zoom_in_starts_invisible(self):
        m=sample_transition(plan_transition(self.prev,self.nxt),0)["new"]
        self.assertEqual((m.w,m.opacity),(0,0))
        m=sample_transition(plan_transition(self.prev,self.nxt),1)["new"]
        self.assertEqual((m.x,m.y,m.w),(0,300,80))
    def test_per_axis_acceleration_curves_path(self):
        specs=plan_transition([SceneItem("a",T(0,0,10,10))],
                              [SceneItem("a",T(100,100,10,10))],
                              easing_x="ease_in",easing_y="ease_out")
        m=specs[0].sample(.5); self.assertLess(m.x,m.y)  # x lags, y leads: arc
    def test_diagnose_duplicate_and_bounds(self):
        bad=[SceneItem("a",T(0,0,1,1)),SceneItem("a",T(0,0,1,1),bounds="stretch")]
        problems=diagnose_transition(bad,[])
        self.assertEqual(len(problems),2)
    def test_strict_raises(self):
        with self.assertRaises(ValueError):
            plan_transition([SceneItem("a",T(0,0,1,1),bounds="x")],[],strict=True)
    def test_empty_scenes(self):
        self.assertEqual(plan_transition([],[]),[])
    def test_deterministic(self):
        a=sample_transition(plan_transition(self.prev,self.nxt),.37)
        b=sample_transition(plan_transition(self.prev,self.nxt),.37)
        self.assertEqual(a,b)

class TestFilter(unittest.TestCase):
    def make(self,**kw):
        kw.setdefault("duration_ms",1000)
        return MotionFilter("cam",T(0,0,100,100),T(400,200,200,200),**kw)
    def test_forward_to_dest(self):
        f=self.make(); f.forward(0)
        self.assertEqual(f.sample(500).x,200)  # ease_in_out midpoint
        f.sample(1000); self.assertEqual(f.state,"at_dest")
        self.assertEqual(f.sample(2000),f.dest)
    def test_backward_returns(self):
        f=self.make(); f.forward(0); f.sample(1000); f.backward(1000)
        f.sample(2000); self.assertEqual(f.state,"at_start")
    def test_hotkey_toggles(self):
        f=self.make(); self.assertEqual(f.hotkey(0),"forward")
        f.sample(1000); self.assertEqual(f.hotkey(1000),"backward")
    def test_round_trip_auto_returns(self):
        f=self.make(mode="round_trip"); f.forward(0); f.sample(1000)
        self.assertEqual(f.state,"backward"); f.sample(2000)
        self.assertEqual(f.state,"at_start")
    def test_scene_switch_trigger_only(self):
        f=self.make(trigger="hotkey"); self.assertIsNone(f.scene_switch(0))
        g=self.make(trigger="scene_switch"); self.assertEqual(g.scene_switch(0),"forward")
    def test_preview_pure(self):
        f=self.make(); self.assertEqual(f.preview(1),f.dest)
        self.assertEqual(f.state,"at_start")
    def test_bezier_path(self):
        f=self.make(control1=(0,400),control2=(400,400))
        self.assertGreater(f.preview(.5).y,100)  # bows past straight midpoint y=100
    def test_bezier_needs_both_points(self):
        with self.assertRaises(ValueError): self.make(control1=(0,0))
    def test_bad_mode_trigger_duration(self):
        for kw in (dict(mode="x"),dict(trigger="x"),dict(duration_ms=0)):
            with self.assertRaises(ValueError): self.make(**kw)
    def test_diagnose_filter(self):
        p=diagnose_filter(["other"],"cam",T(0,0,1,1),T(0,0,1,1),0)
        self.assertEqual(len(p),3)
    def test_presets_valid(self):
        for kw in PRESETS.values():
            MotionSpec("a",T(0,0,1,1),T(9,9,1,1),**kw)

if __name__=="__main__": unittest.main()
