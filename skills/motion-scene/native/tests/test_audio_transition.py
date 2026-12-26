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
        self.assertTrue(preset("mic_only_scene").restore_on_leave)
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


class TestScenesPutThingsBack(unittest.TestCase):
    def test_mic_only_scene_gives_desktop_audio_back(self):
        e = AudioTransitionEngine({"Desktop Audio": {"volume": 0.7}})
        p = preset("mic_only_scene")
        e.scene_transition([], [p], 0)
        self.assertTrue(e.state["Desktop Audio"].muted)
        e.scene_transition([p], [], 5000)
        self.assertEqual((e.state["Desktop Audio"].muted, e.state["Desktop Audio"].volume), (False, 0.7))

    def test_brb_leaves_an_already_muted_mic_muted(self):
        for muted in (True, False):
            e = AudioTransitionEngine({"Mic": {"muted": muted}, "Music": {}})
            items = preset("brb")
            e.scene_transition([], items, 0); self.assertTrue(e.state["Mic"].muted)
            e.scene_transition(items, [], 9000)
            self.assertEqual(e.state["Mic"].muted, muted)

    def test_perceptual_fade_out_moves_in_even_db_steps(self):
        e = AudioTransitionEngine({"Music": {}})
        e.apply_effect("t", ("Music",), Effect("fade", rest_volume=0.0, duration_ms=1000), 0, "leave")
        for ms, db in ((250, -15), (500, -30), (750, -45)):
            self.assertAlmostEqual(linear_to_db(e.tick(ms)[0]["volume"]), db, places=6)
        self.assertEqual(e.tick(1000)[0]["volume"], 0.0)

    def test_perceptual_duck_between_two_audible_levels(self):
        e = AudioTransitionEngine({"Music": {}})
        e.apply_effect("t", ("Music",), Effect("fade", rest_volume=db_to_linear(-18), duration_ms=600), 0, "enter")
        self.assertAlmostEqual(linear_to_db(e.tick(300)[0]["volume"]), -9, places=6)

    def test_unregistered_source_is_never_driven_on_a_guess(self):
        e = AudioTransitionEngine()
        for action in ("fade", "ramp", "set", "unmute", "save", "restore"):
            out = e.apply_effect("t", ("Mic",), Effect(action, rest_volume=0.5), 0, "enter")
            self.assertEqual([sorted(i) for i in out], [["diagnostic", "reason", "source"]], action)
        self.assertEqual((e.state, e.faders), ({}, {}))
        self.assertEqual(e.apply_effect("t", ("Mic",), Effect("mute"), 0, "enter")[0]["muted"], True)

    def test_nan_volume_is_refused(self):
        nan = float("nan")
        for call in (lambda: AudioTransitionEngine().register("M", nan), lambda: db_to_linear(nan)):
            with self.assertRaises(ValueError): call()

    def test_ramp_is_silent_before_it_unmutes(self):
        e = AudioTransitionEngine({"Sting": {"muted": True}})
        out = e.apply_effect("t", ("Sting",), Effect("ramp", rest_volume=0.9), 0, "enter")
        self.assertEqual([i["reason"] for i in out], ["ramp:silence", "ramp:unmute"])

    def test_two_ducked_scenes_in_a_row_do_not_pump(self):
        def duck(name):
            return item(name, enter=Effect("fade", rest_volume=0.2, duration_ms=500), restore=True)
        e = AudioTransitionEngine({"Music": {"volume": 0.8}})
        a, b = duck("a"), duck("b")
        e.scene_transition([], [a], 0); e.tick(500)
        out = e.scene_transition([a], [b], 1000) + e.tick(1200) + e.tick(1500)
        self.assertLessEqual(max(i.get("volume", 0) for i in out), 0.2 + 1e-9)
        e.scene_transition([b], [], 3000)
        self.assertEqual(e.state["Music"].volume, 0.8)

    def test_entering_twice_keeps_the_first_saved_level(self):
        a = item("a", enter=Effect("set", rest_volume=0.2), restore=True)
        e = AudioTransitionEngine({"Music": {"volume": 0.8}})
        e.scene_transition([], [a], 0); e.scene_transition([], [a], 10)
        e.scene_transition([a], [], 20)
        self.assertEqual(e.state["Music"].volume, 0.8)


if __name__ == "__main__":
    unittest.main()
