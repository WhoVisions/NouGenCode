import pathlib, sys
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))
from scene_switcher import (ACTION_TYPES, CONDITION_TYPES, Action,
                            Condition, Engine, Macro,
                            switch_on_silence)


def scene_macro(**kw):
    return Macro(name="m", conditions=[Condition("scene", "scene",
                                                 "eq", "Game")],
                 actions=[Action("switch_scene", "BRB")], **kw)


def test_catalogs_cover_donor_types():
    assert len(CONDITION_TYPES) == 39 and len(ACTION_TYPES) == 38
    for t in ("audio", "idle", "timer", "variable", "queue",
              "websocket", "folder_watch"):
        assert t in CONDITION_TYPES
    for t in ("switch_scene", "sequence", "random", "wait",
               "screenshot", "tray_notification"):
        assert t in ACTION_TYPES


def test_edge_trigger_fires_once():
    e = Engine([scene_macro()])
    assert len(e.tick({"scene": "Game"}, 0)) == 1
    assert e.tick({"scene": "Game"}, 1) == []
    assert e.tick({"scene": "Other"}, 2) == []
    assert len(e.tick({"scene": "Game"}, 3)) == 1


def test_level_trigger_fires_every_tick():
    e = Engine([scene_macro(trigger="level")])
    assert len(e.tick({"scene": "Game"}, 0)) == 1
    assert len(e.tick({"scene": "Game"}, 1)) == 1


def test_all_vs_any_logic():
    conds = [Condition("streaming", "streaming"),
             Condition("recording", "recording")]
    all_e = Engine([Macro("a", conds, [Action("screenshot")])])
    any_e = Engine([Macro("a", conds, [Action("screenshot")],
                          logic="any")])
    snap = {"streaming": True, "recording": False}
    assert all_e.tick(snap, 0) == []
    assert len(any_e.tick(snap, 0)) == 1


def test_unknown_field_never_guessed():
    e = Engine([scene_macro()])
    assert e.tick({}, 0) == []          # missing scene != match
    m = Macro("n", [Condition("audio", "mic_db", "lt", -50)],
              [Action("screenshot")])
    assert Engine([m]).tick({}, 0) == []


def test_operators():
    cases = [("gt", 5, 3, True), ("gte", 5, 5, True),
             ("lt", 5, 9, True), ("lt", 9, 5, False),
             ("between", 5, [1, 10], True),
             ("contains", "hello world", "world", True),
             ("in", "a", ["a", "b"], True), ("ne", 1, 2, True)]
    for op, actual, value, want in cases:
        m = Macro("x", [Condition("variable", "v", op, value)],
                  [Action("screenshot")])
        e = Engine([m]); e.variables["v"] = actual
        assert bool(e.tick({}, 0)) is want, op


def test_negate():
    m = Macro("x", [Condition("streaming", "streaming",
                              negate=True)],
              [Action("switch_scene", "Offline")])
    assert len(Engine([m]).tick({"streaming": False}, 0)) == 1


def test_cooldown_blocks_refire():
    e = Engine([scene_macro(cooldown_s=10)])
    assert len(e.tick({"scene": "Game"}, 0)) == 1
    e.tick({"scene": "Other"}, 1)
    assert e.tick({"scene": "Game"}, 2) == []       # cooling down
    e.tick({"scene": "Other"}, 3)
    assert len(e.tick({"scene": "Game"}, 11)) == 1


def test_hold_time():
    e = Engine([scene_macro(hold_s=5)])
    assert e.tick({"scene": "Game"}, 0) == []
    assert e.tick({"scene": "Game"}, 4) == []
    assert len(e.tick({"scene": "Game"}, 5)) == 1
    assert e.tick({"scene": "Game"}, 6) == []       # edge, held


def test_else_actions_on_falling_edge():
    e = Engine([switch_on_silence("Main", "BRB", hold_s=0)])
    out = e.tick({"mic_db": -60}, 0)
    assert out[0]["target"] == "BRB"
    out = e.tick({"mic_db": -10}, 1)
    assert out[0]["target"] == "Main"


def test_gated_actions_refused_without_allow():
    m = Macro("x", [Condition("hotkey", "hotkey")],
              [Action("run", "anything")])
    try:
        Engine([m]); raise AssertionError()
    except ValueError as exc:
        assert "gated" in str(exc)
    m.allow = ("run",)
    out = Engine([m]).tick({"hotkey": True}, 0)
    assert out[0]["action"] == "run"     # intent only, never executed


def test_gated_nested_in_sequence_refused():
    m = Macro("x", [Condition("hotkey", "hotkey")],
              [Action("sequence", steps=[Action("http", "u")])])
    try:
        Engine([m]); raise AssertionError()
    except ValueError:
        pass


def test_wait_schedules_rest_of_list():
    m = Macro("x", [Condition("hotkey", "hotkey")],
              [Action("screenshot"), Action("wait", seconds=3),
               Action("switch_scene", "BRB")])
    e = Engine([m])
    out = e.tick({"hotkey": True}, 0)
    assert [i["action"] for i in out] == ["screenshot"]
    assert e.tick({}, 2) == []
    out = e.tick({}, 3)
    assert [i["action"] for i in out] == ["switch_scene"]


def test_variable_set_increment_and_condition():
    setter = Macro("set", [Condition("hotkey", "hotkey")],
                   [Action("variable", "count", "+=1")],
                   trigger="level")
    watcher = Macro("watch",
                    [Condition("variable", "count", "gte", 3)],
                    [Action("switch_scene", "Milestone")])
    e = Engine([setter, watcher])
    e.tick({"hotkey": True}, 0); e.tick({"hotkey": True}, 1)
    out = e.tick({"hotkey": True}, 2)
    assert e.variables["count"] == 3.0
    assert any(i["target"] == "Milestone" for i in out)


def test_timer_action_and_condition():
    starter = Macro("s", [Condition("hotkey", "hotkey")],
                    [Action("timer", "brb", seconds=60)])
    watcher = Macro("w", [Condition("timer", "brb", "lte", 0)],
                    [Action("switch_scene", "Main")])
    e = Engine([starter, watcher])
    e.tick({"hotkey": True}, 0)
    assert e.timer_remaining("brb") == 60
    assert e.tick({}, 59) == []
    out = e.tick({}, 60)
    assert out[0]["target"] == "Main"


def test_queue_drains_one_per_tick():
    m = Macro("x", [Condition("hotkey", "hotkey")],
              [Action("queue", "alerts",
                      steps=[Action("tray_notification", "a"),
                             Action("tray_notification", "b")])])
    e = Engine([m])
    e.tick({"hotkey": True}, 0)
    assert e.tick({}, 1)[0]["target"] == "a"
    assert e.tick({}, 2)[0]["target"] == "b"
    assert e.tick({}, 3) == []


def test_random_is_seeded_deterministic():
    def run():
        m = Macro("x", [Condition("hotkey", "hotkey")],
                  [Action("random", steps=[
                      Action("switch_scene", "A"),
                      Action("switch_scene", "B"),
                      Action("switch_scene", "C")])],
                  trigger="level")
        e = Engine([m], seed=42)
        return [e.tick({"hotkey": True}, t)[0]["target"]
                for t in range(6)]
    assert run() == run() and len(set(run())) > 1


def test_macro_action_and_recursion_cap():
    inner = Macro("inner", [Condition("hotkey", "never")],
                  [Action("screenshot")])
    outer = Macro("outer", [Condition("hotkey", "hotkey")],
                  [Action("macro", "inner")])
    out = Engine([inner, outer]).tick({"hotkey": True}, 0)
    assert out[0]["action"] == "screenshot"
    loop = Macro("loop", [Condition("hotkey", "hotkey")],
                 [Action("macro", "loop")])
    out = Engine([loop]).tick({"hotkey": True}, 0)
    assert out[0]["value"] == "depth-cap"


def test_priority_order_and_disable():
    late = Macro("late", [Condition("hotkey", "hotkey")],
                 [Action("screenshot", "late")], priority=2)
    early = Macro("early", [Condition("hotkey", "hotkey")],
                  [Action("screenshot", "early")], priority=1)
    e = Engine([late, early])
    out = e.tick({"hotkey": True}, 0)
    assert [i["target"] for i in out] == ["early", "late"]
    e.set_enabled("early", False)
    e.tick({"hotkey": False}, 1)
    out = e.tick({"hotkey": True}, 2)
    assert [i["target"] for i in out] == ["late"]


def test_run_once_and_validation():
    e = Engine([scene_macro(run_once=True)])
    assert len(e.tick({"scene": "Game"}, 0)) == 1
    e.tick({"scene": "Other"}, 1)
    assert e.tick({"scene": "Game"}, 2) == []
    bad = Macro("b", [Condition("nope")], [Action("screenshot")])
    try:
        Engine([bad]); raise AssertionError()
    except ValueError:
        pass
    dup = [scene_macro(), scene_macro()]
    try:
        Engine(dup); raise AssertionError()
    except ValueError:
        pass


def test_deterministic_replay():
    def run():
        e = Engine([switch_on_silence("Main", "BRB", hold_s=2)],
                   seed=7)
        log = []
        for t, db in enumerate([-10, -60, -60, -60, -60, -5, -60]):
            log += e.tick({"mic_db": db}, float(t))
        return log
    assert run() == run()
    assert [i["target"] for i in run()] == ["BRB", "Main"]
