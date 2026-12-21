import sys, pathlib, unittest
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))
from stroke_glow_shadow import Effect, Fill, PRESETS, stack_plan, diagnose

class T(unittest.TestCase):
    def test_outer_stroke_band(self):
        e = Effect("stroke","outer",10,offset=5,anti_alias=False)
        self.assertEqual(e.alpha_at(4),0); self.assertEqual(e.alpha_at(5),1)
        self.assertEqual(e.alpha_at(15),1); self.assertEqual(e.alpha_at(16),0)
    def test_inner_stroke_over_source(self):
        e = Effect("stroke","inner",10,offset=0,anti_alias=False)
        self.assertEqual(e.alpha_at(-5),1); self.assertEqual(e.alpha_at(5),0)
        self.assertEqual(e.alpha_at(-11),0)
    def test_antialias_smooths_edge(self):
        e = Effect("stroke","outer",10,offset=0,anti_alias=True)
        self.assertTrue(0 < e.alpha_at(0) < 1)
        self.assertEqual(e.alpha_at(5),1)
    def test_sticker_preset(self):
        e = PRESETS["sticker"]; self.assertEqual((e.offset,e.size),(6,10))
        self.assertEqual(e.padding(),{"left":16,"right":16,"top":16,"bottom":16})
    def test_accurate_offset_double_samples(self):
        fast = Effect("stroke","outer",8,offset=4,offset_quality="fast")
        acc = Effect("stroke","outer",8,offset=4,offset_quality="accurate")
        self.assertEqual(acc.sample_cost()["samples"], 2*fast.sample_cost()["samples"])
        self.assertEqual(acc.sample_cost()["passes"],2)
    def test_no_offset_no_double(self):
        e = Effect("stroke","outer",8,offset=0,offset_quality="accurate")
        self.assertEqual(e.sample_cost()["passes"],1)
    def test_glow_falloff(self):
        e = Effect("glow","outer",20,intensity=1.0)
        self.assertEqual(e.alpha_at(0),1); self.assertEqual(e.alpha_at(20),0)
        self.assertTrue(e.alpha_at(5) > e.alpha_at(15) > 0)
    def test_glow_intensity_brighter_less_feather(self):
        lo = Effect("glow","outer",20,intensity=0.5)
        hi = Effect("glow","outer",20,intensity=2.0)
        self.assertTrue(hi.alpha_at(10) > lo.alpha_at(10))
    def test_inner_glow(self):
        e = Effect("glow","inner",20)
        self.assertTrue(e.alpha_at(-5) > 0); self.assertEqual(e.alpha_at(5),0)
        self.assertEqual(e.padding(),{"left":0,"right":0,"top":0,"bottom":0})
    def test_kawase_more_diffuse_and_cheaper(self):
        tri = Effect("glow","outer",64,blur="triangular")
        kaw = Effect("glow","outer",64,blur="dual_kawase")
        self.assertTrue(kaw.alpha_at(32) < tri.alpha_at(32))  # more spread/feather
        self.assertTrue(kaw.sample_cost()["samples"] < tri.sample_cost()["samples"])
    def test_shadow_offset_vector(self):
        e = Effect("shadow","outer",20,light_angle_deg=0,distance=10)
        self.assertEqual(e.shadow_offset(),(10.0,0.0))
        e2 = Effect("shadow","outer",20,light_angle_deg=90,distance=10)
        self.assertEqual(e2.shadow_offset(),(0.0,10.0))
    def test_shadow_directional_padding(self):
        e = Effect("shadow","outer",20,light_angle_deg=0,distance=10)
        p = e.padding(); self.assertEqual(p["right"],30); self.assertEqual(p["left"],20)
    def test_shadow_intensity_darker(self):
        lo = Effect("shadow","outer",20,intensity=0.5)
        hi = Effect("shadow","outer",20,intensity=2.0)
        self.assertTrue(hi.alpha_at(10) > lo.alpha_at(10))
    def test_fill_color_alpha(self):
        f = Fill("color",(0,0,0,128)); self.assertAlmostEqual(f.alpha,128/255,places=6)
        self.assertEqual(f.resolve()["kind"],"color")
    def test_fill_source(self):
        f = Fill("source",source="Gradient Scene")
        self.assertEqual(f.resolve(),{"kind":"source","source":"Gradient Scene","alpha":1.0})
        with self.assertRaises(ValueError): Fill("source").validate()
    def test_layer_order_filter_outer_inner(self):
        self.assertEqual(Effect("stroke","outer").layer_order(),["stroke_effect","source"])
        self.assertEqual(Effect("glow","inner").layer_order(),["source","glow_effect"])
    def test_layer_order_source_mode_effect_only(self):
        e = Effect("shadow","outer",mode="source")
        self.assertEqual(e.layer_order(),["shadow_effect"])
    def test_infill_source_mode_only_paints_inside(self):
        e = Effect("glow","outer",20,mode="source",infill=True)
        self.assertEqual(e.alpha_at(-5),1)
        f = Effect("glow","outer",20,mode="filter",infill=True)
        self.assertEqual(f.alpha_at(-5),0)
    def test_ignore_source_border_inner(self):
        e = Effect("stroke","inner",10,anti_alias=False,ignore_source_border=True)
        self.assertEqual(e.alpha_at(-5,at_source_border=True),0)
        self.assertEqual(e.alpha_at(-5),1)
    def test_validation(self):
        for bad in [Effect("blur"),Effect("stroke","middle"),Effect("glow",size=-1),
                    Effect("glow",intensity=0),Effect("stroke",offset_quality="ultra"),
                    Effect("glow",blur="gaussian"),Effect("stroke",mode="plugin")]:
            with self.assertRaises(ValueError): bad.validate()
    def test_presets_all_valid(self):
        for name,e in PRESETS.items(): self.assertEqual(e.validate(),e,name)
    def test_stack_inner_outer_glow(self):
        plan = stack_plan([PRESETS["neon_glow"],PRESETS["inner_glow"]],1920,1080)
        self.assertEqual(plan["layer_order"],["glow_effect","source","glow_effect"])
        self.assertEqual(plan["padding"]["left"],32)
        self.assertEqual(plan["expanded_canvas"],[1984,1144])
    def test_stack_stroke_plus_shadow_padding_union(self):
        plan = stack_plan([PRESETS["sticker"],PRESETS["floating"]])
        self.assertTrue(plan["padding"]["right"] >= 16)
        self.assertTrue(plan["total_samples"] > 0)
    def test_uniforms_deterministic(self):
        e = PRESETS["floating"]
        self.assertEqual(e.uniforms(),e.uniforms())
        self.assertIn("offset_xy",e.uniforms()); self.assertIn("blur",e.uniforms())
    def test_diagnose(self):
        self.assertFalse(diagnose([PRESETS["sticker"]],0)["ok"])
        self.assertFalse(diagnose([PRESETS["sticker"]],0.5,
                                  {"left":0,"right":0,"top":0,"bottom":0})["ok"])
        self.assertTrue(diagnose([PRESETS["sticker"]],0.5,
                                 {"left":16,"right":16,"top":16,"bottom":16})["ok"])
    def test_zero_size_noop(self):
        self.assertEqual(Effect("stroke","outer",0).alpha_at(0),0)
        self.assertEqual(Effect("glow","outer",0).alpha_at(0),0)

if __name__ == "__main__": unittest.main()
