import unittest
from native.previs import Beat, Previs
from native.postrender import PostEdit, route, cost_compare


class TestPrevis(unittest.TestCase):
    def make(self):
        return Previs("robot dishes", beats=[
            Beat(0, 5, "robot walks to dish", "tracking", "left third"),
            Beat(5, 10, "dishes tilt up", "crane up", "center")],
            params={"robot_color": "grey"})

    def test_duration_and_packet_ready(self):
        p = self.make().production_packet()
        self.assertEqual(p["duration_s"], 10)
        self.assertTrue(p["ready_to_spend"])
        self.assertEqual(len(p["reference_stills"]), 2)

    def test_overlap_blocks_spend(self):
        pv = Previs("x", beats=[Beat(0, 6, "a"), Beat(5, 9, "b")])
        self.assertFalse(pv.production_packet()["ready_to_spend"])

    def test_tune_is_parameter_change(self):
        pv = self.make()
        self.assertEqual(pv.tune(robot_color="orange"), ["robot_color"])
        self.assertEqual(pv.tune(robot_color="orange"), [])


class TestPostRender(unittest.TestCase):
    def test_contract_steps_and_frames(self):
        c = PostEdit("text-fix", "brand word", "correct spelling").contract(15)
        self.assertEqual(c["frames"], 360)
        self.assertTrue(any("self-check" in s for s in c["steps"]))

    def test_route_decision_rule(self):
        self.assertEqual(route("local")["route"], "post-renderer")
        self.assertEqual(route("movement")["route"], "previs")
        self.assertEqual(route("3d")["route"], "previs")

    def test_cost_renderer_beats_dice_roll(self):
        r = cost_compare(15, 0.20, expected_rolls=3, renderer_cost=0.01)
        self.assertEqual(r["cheaper"], "renderer")
        self.assertAlmostEqual(r["regeneration_expected"], 9.0)

    def test_invalid_kind_rejected(self):
        self.assertTrue(PostEdit("regenerate", "all", "redo").validate())


if __name__ == "__main__":
    unittest.main()
