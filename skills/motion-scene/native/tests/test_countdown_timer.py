import os, sys, unittest
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from countdown_timer import (ColorRule, CountdownTimer, TimerBank, TimerConfig,
                             format_time, parse_duration, preset)

def timer(**kw):
    return CountdownTimer(TimerConfig(**kw))

class TestCountdown(unittest.TestCase):
    def test_parse_duration_forms(self):
        self.assertEqual(parse_duration("01:02:03:04"), 93_784_000)
        self.assertEqual(parse_duration("02:03"), 123_000)
        with self.assertRaises(ValueError): parse_duration("99:99")
    def test_period_countdown_timestamp_exact_under_dropped_frames(self):
        t = timer(duration_ms=30_000); t.play(0)
        f = t.tick(17_400)
        self.assertEqual((f["time_left_ms"], f["text"]), (12_600, "00:00:00:13"))
    def test_pause_resume_period(self):
        t = timer(duration_ms=60_000); t.play(0); t.pause(10_000)
        self.assertEqual(t.tick(99_000)["time_left_ms"], 50_000)
        t.play(100_000); self.assertEqual(t.tick(105_000)["time_left_ms"], 45_000)
    def test_reset_after_pause(self):
        t = timer(duration_ms=60_000); t.play(0); t.pause(10_000); t.set_period(seconds=90)
        self.assertEqual((t.state, t.remaining_ms), ("idle", 90_000))
    def test_datetime_countdown_and_resume_recalculates(self):
        t = timer(mode="datetime", target_epoch_ms=100_000)
        t.play(0, epoch_ms=40_000); self.assertEqual(t.tick(1, 55_000)["time_left_ms"], 45_000)
        t.pause(2); t.play(3, epoch_ms=70_000)
        self.assertEqual(t.remaining_ms, 30_000)
    def test_count_up_period(self):
        t = timer(duration_ms=60_000, count_up=True); t.play(0)
        self.assertEqual(t.tick(12_000)["text"], "00:00:00:12")
    def test_count_up_datetime(self):
        t = timer(mode="datetime", target_epoch_ms=60_000, count_up=True)
        t.play(0, epoch_ms=0); self.assertEqual(t.tick(1, 15_000)["text"], "00:00:00:15")
    def test_steady_second_ignores_elapsed(self):
        t = timer(duration_ms=30_000, steady_second=True); t.play(0)
        self.assertEqual(t.tick(9_999)["time_left_ms"], 29_000)
        self.assertEqual(t.tick(9_999)["time_left_ms"], 28_000)
    def test_steady_rejected_for_datetime(self):
        with self.assertRaises(ValueError):
            timer(mode="datetime", target_epoch_ms=1, steady_second=True)
    def test_completion_end_message_and_scene_once(self):
        t = timer(duration_ms=1_000, end_message="Done %time%", end_scene="Live", source="Timer")
        t.play(0); events = t.tick(1_000)["events"]
        self.assertEqual([e["type"] for e in events], ["state_changed", "end_message", "switch_scene"])
        self.assertEqual(t.tick(2_000)["events"], [])
    def test_display_units_fold_and_leading_zero(self):
        self.assertEqual(format_time(3_723_000, ("minutes", "seconds"))[0], "62:03")
        self.assertEqual(format_time(65_000, ("minutes", "seconds"), False)[0], "1:5")
    def test_format_template_codes(self):
        t = timer(duration_ms=93_784_000,
                  format_output="%days% d %hours2%:%minutes2%:%seconds2% (%time%)")
        self.assertEqual(t.text(), "1 d 02:03:04 (01:02:03:04)")
    def test_template_parts_are_remainder_not_totals(self):
        t = timer(duration_ms=90_000, format_output="%hours%h %minutes%m")
        self.assertEqual(t.text(), "0h 1m")
    def test_color_rules_and_main(self):
        t = timer(duration_ms=120_000, main_color="#ffffff",
                  color_rules=[ColorRule(0, 60_000, "#ff0000")])
        self.assertEqual(t.color(), "#ffffff"); t.remaining_ms = 30_000
        self.assertEqual(t.color(), "#ff0000")
    def test_overlapping_color_rules_rejected(self):
        with self.assertRaises(ValueError):
            timer(color_rules=[ColorRule(0, 60_000, "#ff0000"),
                               ColorRule(30_000, 90_000, "#00ff00")])
    def test_add_and_set_time(self):
        t = timer(duration_ms=60_000); t.add_time("00:00:01:01")
        self.assertEqual(t.remaining_ms, 121_000)
        t.set_time("00:02:02:02"); self.assertEqual(t.remaining_ms, 7_322_000)
    def test_add_time_revives_completed_to_paused(self):
        t = timer(duration_ms=1_000); t.play(0); t.tick(1_000); t.add_time(5_000)
        self.assertEqual((t.state, t.remaining_ms), ("paused", 5_000))
    def test_bank_at_least_one_and_duplicate_guard(self):
        bank = TimerBank()
        with self.assertRaises(ValueError): bank.delete("timer-1")
        with self.assertRaises(ValueError): bank.add(TimerConfig("timer-1"))
    def test_bank_reorder_rename_delete(self):
        bank = TimerBank(); bank.add(TimerConfig("b")); bank.add(TimerConfig("c"))
        self.assertEqual(bank.move("c", -2), ["c", "timer-1", "b"])
        bank.rename("b", "break"); bank.delete("break")
        self.assertEqual([t.config.timer_id for t in bank.timers], ["c", "timer-1"])
    def test_play_stop_all(self):
        bank = TimerBank(); bank.add(TimerConfig("b", duration_ms=5_000))
        bank.play_all(0); frames = bank.tick_all(2_000)
        self.assertTrue(all(f["state"] == "running" for f in frames))
        bank.stop_all(2_000)
        self.assertTrue(all(t.state == "paused" for t in bank.timers))
    def test_stream_start_reset_period_only(self):
        bank = TimerBank([timer(duration_ms=60_000, start_on_stream_start=True,
                                reset_on_stream_start=True)])
        bank.timers[0].remaining_ms = 5_000
        bank.stream_started(0)
        self.assertEqual(bank.timers[0].remaining_ms, 60_000)
    def test_vendor_requests_default_first_timer(self):
        bank = TimerBank([timer(duration_ms=60_000)])
        bank.vendor_request("period_play", now_ms=0)
        bank.vendor_request("add_time", timer_id=None, time_to_add="00:00:01:00")
        self.assertEqual(bank.timers[0].remaining_ms, 120_000)
        with self.assertRaises(ValueError): bank.vendor_request("nope")
    def test_hotkeys(self):
        bank = TimerBank(); bank.hotkey("add_new_timer")
        self.assertEqual(len(bank.timers), 2)
        bank.hotkey("start_all_timers", now_ms=0)
        self.assertTrue(all(t.state == "running" for t in bank.timers))
    def test_tick_event_shape(self):
        t = timer(duration_ms=5_000); t.play(0)
        event = t.tick(4_000)["events"][0]
        self.assertEqual((event["type"], event["time_left_ms"]), ("timer_tick", 1_000))
    def test_diagnostics(self):
        t = timer(duration_ms=0, format_output="%bogus%")
        issues = " ".join(t.diagnostics())
        self.assertIn("no text source", issues); self.assertIn("zero-length", issues)
        self.assertIn("unknown format", issues)
    def test_serialization_never_resurrects_running(self):
        t = timer(duration_ms=60_000, source="Timer"); t.play(0)
        restored = CountdownTimer.from_dict(t.to_dict())
        self.assertEqual((restored.state, restored.config.source), ("paused", "Timer"))
    def test_presets(self):
        self.assertEqual(preset("starting_soon").text(), "Starting in 05:00")
        self.assertTrue(preset("subathon").config.steady_second)
        with self.assertRaises(ValueError): preset("nope")
    def test_summary_tooltip(self):
        self.assertIn("period down", timer(source="T").summary())


class TestRunningChanges(unittest.TestCase):
    """Changing a timer while it runs: elapsed time must be counted once."""

    def test_add_time_while_running(self):
        t = timer(duration_ms=300_000); t.play(0); t.tick(60_000)
        t.add_time(60_000)
        self.assertEqual(t.remaining_ms, 300_000)
        self.assertEqual(t.tick(61_000)["time_left_ms"], 299_000)

    def test_add_time_near_the_end_does_not_finish_the_timer(self):
        t = timer(duration_ms=60_000, end_scene="Main"); t.play(0); t.tick(50_000)
        t.add_time(30_000)
        f = t.tick(51_000)
        self.assertEqual((f["state"], f["time_left_ms"]), ("running", 39_000))
        self.assertNotIn("switch_scene", [e["type"] for e in f["events"]])

    def test_add_and_set_time_between_ticks_use_the_given_clock(self):
        t = timer(duration_ms=60_000); t.play(0); t.tick(10_000)
        t.add_time(5_000, now_ms=12_000)
        self.assertEqual(t.remaining_ms, 53_000)
        t.set_time(20_000, now_ms=15_000)
        self.assertEqual(t.tick(16_000)["time_left_ms"], 19_000)

    def test_many_ticks_do_not_drift(self):
        t = timer(duration_ms=60_000); t.play(0)
        for now in range(0, 45_001, 7): t.tick(now)
        self.assertEqual(t.tick(45_000)["time_left_ms"], 15_000)

    def test_play_on_a_running_timer_keeps_elapsed_time(self):
        t = timer(duration_ms=60_000); t.play(0); t.play(10_000)
        self.assertEqual(t.tick(11_000)["time_left_ms"], 49_000)

    def test_add_time_moves_a_datetime_target(self):
        t = timer(mode="datetime", target_epoch_ms=100_000); t.play(0, epoch_ms=40_000)
        t.add_time(30_000)
        self.assertEqual(t.tick(1, 41_000)["time_left_ms"], 89_000)
        with self.assertRaises(ValueError): t.set_time(5_000)

    def test_a_gap_in_units_keeps_the_time(self):
        self.assertEqual(format_time(3_725_000, ("hours", "seconds"))[0], "01:125")
        self.assertEqual(format_time(3_725_000, ("hours", "minutes"))[0], "01:02")

    def test_pause_says_nothing_when_nothing_ran(self):
        t = timer(duration_ms=1_000)
        self.assertEqual((t.pause(5), t.state), ([], "idle"))
        t.play(0); t.tick(2_000)
        self.assertEqual((TimerBank([t]).stop_all(3_000), t.state), ([], "completed"))

    def test_play_all_starts_all_or_none(self):
        a, b = timer(timer_id="a"), timer(timer_id="b", mode="datetime", target_epoch_ms=9)
        with self.assertRaises(ValueError): TimerBank([a, b]).play_all(0)
        self.assertEqual(a.state, "idle")

    def test_a_missing_clock_is_an_error_and_not_zero(self):
        with self.assertRaises(ValueError): TimerBank().hotkey("start_countdown_timer")

    def test_blank_rename_and_bad_saved_state_are_refused(self):
        bank = TimerBank()
        with self.assertRaises(ValueError): bank.rename("timer-1", " ")
        saved = bank.get().to_dict()
        for bad in ({"state": "flying"}, {"remaining_ms": -1}):
            with self.assertRaises(ValueError): CountdownTimer.from_dict({**saved, **bad})


if __name__ == "__main__":
    unittest.main()
