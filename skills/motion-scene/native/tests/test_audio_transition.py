import math
import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from audio_transition import (  # noqa: E402
    AudioTransition, AudioTransitionEngine, Effect, db_to_linear, diagnostics,
    ease, linear_to_db, preset)


def item(name="t", targets=("Music",), enter=None, leave=None, restore=False):
    return AudioTransition(name, targets, on_enter=enter or Effect(),
                           on_leave=leave or Effect(), restore_on_leave=restore)


class TestHelpers(unittest.TestCase):
    def test_db_roundtrip(self):
        self.assertAlmostEqual(db_to_linear(-6.02), 0.5, places=2)
        self.assertAlmostEqual(linear_to_db(0.5), -6.02, places=2)
        self.assertEqual(db_to_linear(float("-inf")), 0.0)
        self.assertEqual(linear_to_db(0), float("-inf"))

    def test_ease_endpoints_exact(self):
        for curve in ("linear", "smooth", "perceptual"):
            self.assertEqual(ease(curve, 0), 0.0)
            self.assertEqual(ease(curve, 1), 1.0)

    def test_perceptual_midpoint_is_quiet(self):
        self.assertLess(ease("perceptual", 0.5), 0.1)  # -30 dB at halfway

    def test_bad_effect_rejected(self):
        with self.assertRaises(ValueError):
            Effect("explode")
        with self.assertRaises(ValueError):
            Effect("fade", rest_volume=2.0)
        with self.assertRaises(ValueError):
            Effect("fade", duration_ms=-1)

    def test_item_needs_targets(self):
        with self.assertRaises(ValueError):
            AudioTransition("x", ())
        with self.assertRaises(ValueError):
            AudioTransition("x", ("A", "A"))


class TestEffects(unittest.TestCase):
    def setUp(self):
        self.eng = AudioTransitionEngine({"Music": {"volume": 0.8},
                                          "Mic": {"volume": 1.0, "muted": True}})

    def test_mute_unmute_instant_preserve_volume(self):
        out = self.eng.scene_transition([], [item(enter=Effect("mute"))], 0)
        self.assertEqual(out[0]["muted"], True)
        self.assertEqual(self.eng.state["Music"].volume, 0.8)
        self.eng.scene_transition([], [item(enter=Effect("unmute"))], 10)
        self.assertFalse(self.eng.state["Music"].muted)

    def test_set_instant_and_unmutes(self):
        out = self.eng.scene_transition(
            [], [item(targets=("Mic",), enter=Effect("set", rest_volume=0.4))], 0)
        self.assertEqual(self.eng.state["Mic"].volume, 0.4)
        self.assertFalse(self.eng.state["Mic"].muted)
        self.assertEqual(out[0]["muted"], False)

    def test_set_can_keep_mute(self):
        self.eng.scene_transition(
            [], [item(targets=("Mic",),
                      enter=Effect("set", rest_volume=0.4, unmute=False))], 0)
        self.assertTrue(self.eng.state["Mic"].muted)

    def test_fade_gradual_steps_unmutes(self):
        self.eng.register("Music", volume=0.0, muted=True)
        out = self.eng.scene_transition(
            [], [item(enter=Effect("fade", rest_volume=1.0, duration_ms=1000,
                                   curve="linear"))], 0)
        self.assertEqual(out[0]["muted"], False)
        mid = self.eng.tick(500)
        self.assertAlmostEqual(mid[0]["volume"], 0.5)
        end = self.eng.tick(1000)
        self.assertEqual(end[0]["volume"], 1.0)
        self.assertIn("done", end[0]["reason"])
        self.assertEqual(self.eng.tick(2000), [])

    def test_fade_down(self):
        self.eng.scene_transition(
            [], [item(enter=Effect("fade", rest_volume=0.2, duration_ms=1000,
                                   curve="linear"))], 0)
        self.assertAlmostEqual(self.eng.tick(500)[0]["volume"], 0.5)

    def test_ramp_silences_first_then_up(self):
        out = self.eng.scene_transition(
            [], [item(enter=Effect("ramp", rest_volume=0.9, duration_ms=1000,
                                   curve="linear"))], 0)
        self.assertEqual(out[0]["volume"], 0.0)
        self.assertEqual(out[0]["reason"], "ramp:silence")
        self.assertAlmostEqual(self.eng.tick(500)[0]["volume"], 0.45)
        self.assertEqual(self.eng.tick(1000)[0]["volume"], 0.9)

    def test_zero_duration_fade_is_instant(self):
        self.eng.scene_transition(
            [], [item(enter=Effect("fade", rest_volume=0.3, duration_ms=0))], 0)
        self.assertEqual(self.eng.state["Music"].volume, 0.3)
        self.assertEqual(self.eng.active_fades(), {})

    def test_save_and_restore_most_recent(self):
        self.eng.scene_transition([], [item(enter=Effect("save"))], 0)
        self.eng.scene_transition([], [item(enter=Effect("set", rest_volume=0.1))], 10)
        self.eng.scene_transition([], [item(enter=Effect("save"))], 20)
        self.eng.scene_transition([], [item(enter=Effect("mute"))], 30)
        self.eng.scene_transition([], [item(enter=Effect("restore"))], 40)
        self.assertEqual(self.eng.state["Music"].volume, 0.1)  # latest save
        self.assertFalse(self.eng.state["Music"].muted)

    def test_restore_without_save_is_diagnostic_noop(self):
        out = self.eng.scene_transition([], [item(enter=Effect("restore"))], 0)
        self.assertIn("diagnostic", out[0])
        self.assertEqual(self.eng.state["Music"].volume, 0.8)

    def test_restore_on_leave_roundtrip(self):
        duck = item(enter=Effect("fade", rest_volume=0.1, duration_ms=0),
                    restore=True)
        self.eng.scene_transition([], [duck], 0)
        self.assertEqual(self.eng.state["Music"].volume, 0.1)
        self.eng.scene_transition([duck], [], 100)
        self.assertEqual(self.eng.state["Music"].volume, 0.8)

    def test_multi_target(self):
        both = item(targets=("Music", "Mic"), enter=Effect("mute"))
        out = self.eng.scene_transition([], [both], 0)
        self.assertEqual([o["source"] for o in out], ["Music", "Mic"])


class TestOrdering(unittest.TestCase):
    def setUp(self):
        self.eng = AudioTransitionEngine({"Music": {"volume": 1.0}})

    def test_leaving_processed_before_entering(self):
        leaving = item("old", leave=Effect("set", rest_volume=0.2))
        entering = item("new", enter=Effect("set", rest_volume=0.6))
        out = self.eng.scene_transition([leaving], [entering], 0)
        self.assertEqual([o["volume"] for o in out], [0.2, 0.6])
        self.assertEqual(self.eng.state["Music"].volume, 0.6)

    def test_bottom_to_top_last_wins(self):
        bottom = item("bottom", enter=Effect("set", rest_volume=0.2))
        top = item("top", enter=Effect("set", rest_volume=0.7))
        self.eng.scene_transition([], [bottom, top], 0)
        self.assertEqual(self.eng.state["Music"].volume, 0.7)

    def test_concurrent_fade_replaced_last_wins(self):
        self.eng.scene_transition(
            [], [item("a", enter=Effect("fade", rest_volume=0.0,
                                        duration_ms=1000, curve="linear"))], 0)
        self.assertAlmostEqual(self.eng.tick(500)[0]["volume"], 0.5)
        # second fader retargets from reached volume, first is gone
        self.eng.scene_transition(
            [], [item("b", enter=Effect("fade", rest_volume=1.0,
                                        duration_ms=1000, curve="linear"))], 500)
        self.assertEqual(self.eng.active_fades(), {"Music": "b"})
        self.assertAlmostEqual(self.eng.tick(1000)[0]["volume"], 0.75)
        self.assertEqual(self.eng.tick(1500)[0]["volume"], 1.0)

    def test_mute_cancels_fader(self):
        self.eng.scene_transition(
            [], [item(enter=Effect("fade", rest_volume=0.0, duration_ms=1000))], 0)
        self.eng.scene_transition([], [item(enter=Effect("mute"))], 100)
        self.assertEqual(self.eng.active_fades(), {})
        self.assertEqual(self.eng.tick(2000), [])

    def test_deterministic_replay(self):
        def run():
            eng = AudioTransitionEngine({"Music": {"volume": 0.8}})
            seq = [item(enter=Effect("fade", rest_volume=0.2, duration_ms=800))]
            eng.scene_transition([], seq, 0)
            return [eng.tick(t) for t in (200, 400, 800)]
        self.assertEqual(run(), run())


class TestDiagnosticsPresets(unittest.TestCase):
    def test_diagnostics_flags(self):
        items = [item("a", enter=Effect("fade", rest_volume=0.0, duration_ms=0)),
                 item("b", targets=("Nope",), enter=Effect("ramp", rest_volume=0.0)),
                 item("c", enter=Effect("mute"))]
        problems = diagnostics(items, known_sources={"Music"})
        text = "\n".join(problems)
        self.assertIn("instant set", text)
        self.assertIn("fade to silence", text)
        self.assertIn("unknown audio source", text)
        self.assertIn("last in scene order wins", text)

    def test_clean_scene_no_diagnostics(self):
        items = [item("a", enter=Effect("fade", rest_volume=0.5, duration_ms=500))]
        self.assertEqual(diagnostics(items, {"Music"}), [])

    def test_presets(self):
        duck = preset("duck_music_under_voice")
        self.assertTrue(duck.restore_on_leave)
        self.assertLess(duck.on_enter.rest_volume, 0.2)
        brb = preset("brb")
        self.assertEqual(len(brb), 2)
        self.assertEqual(preset("intro_sting").on_enter.action, "ramp")
        self.assertEqual(preset("mic_only_scene").on_leave.action, "restore")
        with self.assertRaises(ValueError):
            preset("nope")

    def test_brb_preset_end_to_end(self):
        eng = AudioTransitionEngine({"Mic": {"volume": 1.0},
                                     "Music": {"volume": 0.3}})
        brb = preset("brb")
        eng.scene_transition([], brb, 0)
        self.assertTrue(eng.state["Mic"].muted)
        eng.tick(1500)
        self.assertEqual(eng.state["Music"].volume, 0.8)
        eng.scene_transition(brb, [], 2000)
        self.assertFalse(eng.state["Mic"].muted)
        self.assertEqual(eng.state["Music"].volume, 0.3)  # restored


if __name__ == "__main__":
    unittest.main()
