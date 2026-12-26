"""Regressions found by review after PRs 48 to 60 merged. Each one is a call
order or an input an operator can really produce."""
import math
import os
import sys

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import source_copy as sc  # noqa: E402
from audio_transition import AudioTransition, AudioTransitionEngine  # noqa: E402
from audio_transition import Effect as Audio  # noqa: E402
from clipper import ClipPlan, Shot  # noqa: E402
from countdown_timer import CountdownTimer, TimerBank, TimerConfig, preset  # noqa: E402
from motion_effect import MotionFilter, Transform  # noqa: E402
from scene_switcher import Action, Condition, Engine, Macro  # noqa: E402
from spotify_auth import RedirectReceiver  # noqa: E402
from stroke_glow_shadow import PRESETS, diagnose  # noqa: E402
from tactical_hud import HudSpec, Metric, Panel, render_html  # noqa: E402


# -- scene switcher ----------------------------------------------------------
def test_a_disabled_macro_is_not_active_for_others():
    e = Engine([Macro("a", [Condition("scene", "scene", "eq", "Game")],
                      [Action("screenshot")], priority=2),
                Macro("b", [Condition("macro", "a")],
                      [Action("switch_scene", "Overlay")], priority=1)])
    e.tick({"scene": "Game"}, 0)
    e.set_enabled("a", False)
    assert e.tick({"scene": "Other"}, 1) == []


def test_a_macro_with_no_room_this_tick_runs_on_the_next():
    e = Engine([Macro("spam", [Condition("scene")], [Action("macro", "spam")] * 6),
                Macro("once", [Condition("scene")], [Action("switch_scene", "Live")],
                      priority=1, run_once=True)])
    assert not [i for i in e.tick({"scene": True}, 0) if i["target"] == "Live"]
    assert [i["target"] for i in e.tick({"scene": True}, 1)] == ["Live"]
    assert e.tick({"scene": True}, 2) == []


def test_a_clock_that_is_not_a_number_is_refused_and_keeps_waiting_steps():
    e = Engine([Macro("m", [Condition("scene")],
                      [Action("wait", seconds=5), Action("switch_scene", "BRB")])])
    e.tick({"scene": True}, 0)
    for bad in (math.nan, math.inf):
        with pytest.raises(ValueError):
            e.tick({}, bad)
    assert [i["target"] for i in e.tick({}, 5)] == ["BRB"]


# -- motion effect -----------------------------------------------------------
def _filter():
    return MotionFilter("cam", Transform(0, 0, 100, 100), Transform(400, 0, 100, 100),
                        duration_ms=1000, mode="round_trip",
                        easing_x="linear", easing_y="linear")


def test_a_late_frame_does_not_stretch_a_round_trip():
    f = _filter()
    f.forward(0)
    assert f.sample(1000).x == 400          # the turn itself still shows the far end
    f = _filter()
    f.forward(0)
    assert abs(f.sample(1250).x - 300) < 1e-6
    f = _filter()
    f.forward(0)
    assert f.sample(2500).x == 0 and f.state == "at_start"


def test_a_bad_clock_does_not_brick_the_filter():
    f = _filter()
    with pytest.raises(ValueError):
        f.forward(math.nan)
    f.forward(0)
    assert abs(f.sample(500).x - 200) < 1e-6


# -- countdown timer ---------------------------------------------------------
def test_pausing_a_datetime_timer_takes_the_time_off_once():
    t = CountdownTimer(TimerConfig(mode="datetime", target_epoch_ms=100_000))
    t.play(0, epoch_ms=40_000)
    t.tick(50_000, epoch_ms=90_000)
    t.add_time(30_000, now_ms=50_000)
    t.pause(51_000)
    assert t.remaining_ms == 39_000


def test_a_subathon_timer_can_switch_to_a_datetime():
    t = preset("subathon")
    t.set_datetime(100_000)
    t.play(0, epoch_ms=40_000)
    t.tick(10_000, epoch_ms=50_000)
    assert t.remaining_ms == 50_000
    CountdownTimer.from_dict(t.to_dict())


def test_a_refused_call_changes_no_timer():
    t = CountdownTimer(TimerConfig(duration_ms=60_000))
    t.play(0)
    with pytest.raises(ValueError):
        t.set_time("bad", now_ms=10_000)
    assert t.remaining_ms == 60_000
    a = CountdownTimer(TimerConfig("a", start_on_stream_start=True))
    b = CountdownTimer(TimerConfig("b", mode="datetime", target_epoch_ms=60_000,
                                   start_on_stream_start=True))
    with pytest.raises(ValueError):
        TimerBank([a, b]).stream_started(0)
    assert a.state == b.state == "idle"


def test_a_bank_refuses_two_timers_with_one_id():
    with pytest.raises(ValueError):
        TimerBank([CountdownTimer(), CountdownTimer()])


# -- audio transitions -------------------------------------------------------
def _item(name, volume, action="set"):
    return AudioTransition(name, ("Music",), restore_on_leave=True,
                           on_enter=Audio(action, rest_volume=volume, duration_ms=0))


def test_leaving_restores_the_level_from_before_the_scene():
    e = AudioTransitionEngine({"Music": {"volume": 0.8}})
    a, b = _item("a", 0.5), _item("b", 0.2)
    e.scene_transition([], [a, b], 0)
    e.scene_transition([a, b], [], 100)
    assert e.state["Music"].volume == 0.8


@pytest.mark.parametrize("first,second", [("a", "b"), ("b", "a")])
def test_handing_over_keeps_the_oldest_level(first, second):
    e = AudioTransitionEngine({"Music": {"volume": 0.8}})
    items = {"a": _item("a", 0.2, "fade"), "b": _item("b", 0.4, "fade")}
    e.scene_transition([], [items["a"], items["b"]], 0)
    e.scene_transition([items[first]], [items[second]], 100)
    e.scene_transition([items[second]], [], 200)
    assert e.state["Music"].volume == 0.8


def test_muting_an_unknown_source_does_not_invent_its_volume():
    e = AudioTransitionEngine()
    out = e.apply_effect("t", ("Mic",), Audio("mute"), 0, "enter")
    assert out == [{"source": "Mic", "muted": True, "reason": "mute:enter"}]
    out = e.apply_effect("t", ("Mic",), Audio("fade", rest_volume=0.5, duration_ms=100),
                         10, "enter")
    assert out[0]["reason"] == "fade:unregistered" and e.tick(60) == []


def test_an_instant_fade_moves_only_its_own_source():
    e = AudioTransitionEngine({"Music": {"volume": 1.0}, "SFX": {"volume": 0.0}})
    e.apply_effect("out", ("Music",), Audio("fade", rest_volume=0.0, duration_ms=1000),
                   0, "enter")
    out = e.apply_effect("snap", ("SFX",), Audio("fade", rest_volume=0.5, duration_ms=0),
                         1000, "enter")
    assert [i["source"] for i in out] == ["SFX"] and "Music" in e.active_fades()


def test_a_volume_that_is_not_a_number_is_refused_at_the_start():
    with pytest.raises(ValueError):
        AudioTransitionEngine({"Music": {"volume": math.nan}})


# -- source copy -------------------------------------------------------------
def _filter_env(settings=None):
    row = {"name": "LUT", "settings": settings or {}}
    return sc.copy_filter({"sources": {"Cam": {"filters": [row]}}}, "Cam", "LUT")


def test_a_filter_lands_on_an_empty_source():
    target = {"sources": {"Cam": {}}, "scenes": {}}
    out = sc.apply_plan(target, sc.plan_paste(_filter_env(), target, target_owner="Cam"))
    assert [f["name"] for f in out["sources"]["Cam"]["filters"]] == ["LUT"]


def test_a_pasted_filter_gets_its_path_repaired():
    plan = sc.plan_paste(_filter_env({"path": r"C:\old\lut.png"}),
                         {"sources": {"Cam": {}}, "scenes": {}}, target_owner="Cam",
                         load_dir=r"C:\new", exists={"C:/new/lut.png"})
    assert plan["attach_filter"]["filter"]["settings"]["path"] == "C:/new/lut.png"
    assert any("path repaired" in w for w in plan["warnings"])


def test_a_preset_saved_with_a_bom_loads(tmp_path):
    p = tmp_path / "preset.json"
    p.write_bytes(b"\xef\xbb\xbf" + sc.to_clipboard_text(_filter_env()).encode("utf-8"))
    assert sc.load_json(p)["name"] == "LUT"


def test_bad_secrets_list_is_a_source_copy_error():
    env = {**_filter_env(), "secrets_omitted": None}
    with pytest.raises(sc.SourceCopyError):
        sc.validate_envelope(env)


def test_diagnostics_survives_filters_without_a_name():
    rows = [{}, {}, {"name": "Blur"}, {"name": "Blur"}]
    out = sc.diagnostics({"scenes": {}, "sources": {"Cam": {"filters": rows}}})
    assert "duplicate filter 'Blur'" in str(out)


# -- clipper, overlay checks, auth -------------------------------------------
def _plan(url="https://www.pexels.com/video/1/", script_s=0.0, **kw):
    shot = Shot("beat", "c.mp4", "licensed", url, duration_s=5.0, **kw)
    return ClipPlan(script="beat", credit="credit", script_duration_s=script_s,
                    shots=[shot]).validate()


def test_clip_plan_refuses_what_ffmpeg_or_a_browser_reads_differently():
    assert _plan() == [] and _plan(take_s=5.0) == []
    assert _plan("https://youtube.com\\watch?v=1")
    assert _plan("https://youtube.com\t/watch?v=1")
    assert "speed the source up" in _plan(take_s=8.0)[0]
    assert _plan(take_s=3.0, fill="pingpong") == []
    assert _plan(take_s=600.0, fill="pingpong")
    assert _plan(script_s=math.nan) and _plan(script_s=-1.0)


def test_no_padding_is_not_the_same_as_not_told():
    assert not diagnose([PRESETS["sticker"]], 0.5, canvas_padding={})["ok"]
    assert diagnose([PRESETS["sticker"]], 0.5)["ok"]


def test_estimated_must_be_a_word_the_viewer_sees():
    panel = Panel("COST", "EST", metrics=[Metric("IMATED TOTAL", "$10", estimated=True)])
    with pytest.raises(ValueError):
        render_html(HudSpec(panels=[panel]))


def test_redirect_rules_ignore_the_case_of_the_scheme():
    with pytest.raises(ValueError):
        RedirectReceiver("HTTP", "evil.example")
    with pytest.raises(ValueError):
        RedirectReceiver("HTTPS", "app.example", auto_verify=False)
    assert RedirectReceiver("HTTP", "127.0.0.1").scheme == "http"
