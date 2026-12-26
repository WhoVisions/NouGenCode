import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from zoom_to_mouse import *

def run():
    n=0
    def ck(c):
        nonlocal n; assert c; n+=1
    s=ZoomState(); ck(s.zoom==1.0 and not s.active)
    s.toggle(); ck(s.zoom==1.5)
    s.set_level(2); ck(s.zoom==3.0)
    try: s.set_level(3); ck(False)
    except ValueError: ck(True)
    s2=ZoomState(); seq=[]
    for _ in range(5): s2.cycle(); seq.append(s2.zoom)
    ck(seq==[1.5,2.0,3.0,1.0,1.5])
    # freeze locks position, keeps zoom
    s.freeze(True); c=s.center; s.follow((0.9,0.9)); ck(s.center==c and s.zoom==3.0)
    s.freeze(False); s.follow((0.9,0.9)); ck(s.center!=c)
    # deadzone / margin: cursor inside margin -> no move
    s3=ZoomState(); s3.set_level(0); c=s3.center; s3.follow((0.51,0.5)); ck(s3.center==c)
    # edge clamp: center never leaves source
    s4=ZoomState(); s4.set_level(2)
    for _ in range(50): s4.follow((1.0,1.0))
    t=s4.transform(1920,1080); ck(t["crop_x"]+t["crop_w"]<=1920.01 and t["crop_y"]+t["crop_h"]<=1080.01)
    ck(t["crop_w"]==640.0 and t["scale"]==3.0)
    # per-scene memory
    s5=ZoomState(); s5.set_level(1); s5.switch_scene("game"); ck(s5.zoom==1.0)
    s5.set_level(2); s5.switch_scene("default"); ck(s5.zoom==2.0)
    s5.switch_scene("game"); ck(s5.zoom==3.0)
    # presets
    s5.load_preset("gaming"); ck(s5.preset.levels==(1.5,2.5,4.0))
    try: s5.load_preset("nope"); ck(False)
    except ValueError: ck(True)
    try: Preset("x", levels=(0.5,)).validate(); ck(False)
    except ValueError: ck(True)
    # ease endpoints + midpoint
    ck(ease(0)==0 and ease(1)==1 and abs(ease(0.5)-0.5)<1e-9)
    ck(interpolate((0,0),(1,1),1)==(1,1))
    # diagnostics
    d=diagnose([{"name":"a","has_display_capture":True,"transform_fitted":True},
                {"name":"b","has_display_capture":False},
                {"name":"c","has_display_capture":True,"transform_fitted":False}])
    ck(not d["ok"] and len(d["fixes"])==2)
    ck(diagnose([{"name":"a","has_display_capture":True,"transform_fitted":True}])["ok"])
    # hotkeys
    s6=ZoomState(); apply_hotkey(s6,"level_2"); ck(s6.zoom==2.0)
    apply_hotkey(s6,"freeze"); ck(s6.frozen)
    apply_hotkey(s6,"toggle"); ck(s6.zoom==1.0)
    try: apply_hotkey(s6,"bogus"); ck(False)
    except ValueError: ck(True)
    print(f"{n}/{n} passed"); return n


def _raises(call):
    try: call()
    except ValueError: return True
    return False

def test_scene_memory_survives_a_smaller_preset():
    s = ZoomState(); s.set_level(2); s.switch_scene("b"); s.load_preset("presentation")
    s.switch_scene("default")
    assert s.zoom == 2.0 and s.transform(1920, 1080)["crop_w"] == 960.0
    s.follow((0.9, 0.9))

def test_deadzone_holds_jitter_at_the_margin_edge():
    def edge(px, deadzone=6.0):
        s = ZoomState(preset=Preset("t", (2.0,), deadzone_px=deadzone)); s.set_level(0)
        inner = 0.5 + 0.25 - 0.12 * 0.5
        return s.follow((inner + px / 1920, 0.5)) != (0.5, 0.5)
    assert [edge(5), edge(8), edge(8, 20.0), edge(1, 0.0)] == [False, True, False, True]
    s = ZoomState(preset=Preset("t", (2.0,))); s.set_level(0)
    # Vertical distance is measured in the source's own height.
    y = 0.5 + 0.25 - 0.06 + 5 / 1080
    assert s.follow((0.5, y), (1920, 1080)) == (0.5, 0.5)
    assert s.follow((0.5, y), (3840, 2160)) != (0.5, 0.5)

def test_zoom_eases_and_retargets_without_a_jump():
    s = ZoomState(); s.set_level(2)
    seq = [s.zoom_at(ms) for ms in range(0, 351, 10)]
    assert seq[0] == 1.0 and seq[-1] == 3.0 and seq == sorted(seq)
    assert max(b - a for a, b in zip(seq, seq[1:])) < 0.1
    s = ZoomState(); s.set_level(2); mid = s.zoom_at(175); s.set_level(0)
    assert abs(mid - 2.0) < 1e-9 and s.zoom_at(0) == mid and s.zoom_at(350) == 1.5
    assert s.transform(1920, 1080, ms=0)["scale"] < 3.0 and s.transform(1920, 1080)["scale"] == 1.5

def test_bad_presets_and_hotkeys_are_refused():
    assert _raises(lambda: ZoomState(preset=Preset("t", (0.5,))))
    for key in ("level_13", "level_x3", "level_"):
        assert _raises(lambda: apply_hotkey(ZoomState(), key)), key
    assert apply_hotkey(ZoomState(), "level_3").zoom == 3.0


if __name__=="__main__": run()


def test_a_smaller_preset_caps_the_level_instead_of_raising():
    # coding has 3 levels, presentation has 2. This call order raised IndexError.
    s = ZoomState(); s.set_level(2); s.load_preset("presentation")
    assert s.preset.name == "presentation" and s.level_index == 1 and s.zoom == 2.0
    assert s.zoom_at(0) == 1.0                             # 3.0x was never drawn
    s = ZoomState(); s.set_level(2); s.zoom_at(s.preset.ease_ms)   # 3.0x on screen
    s.load_preset("presentation")
    assert s.level_index == 1 and s.zoom_from == 3.0 and s.zoom_at(0) == 3.0   # eases down from it
    assert s.zoom_at(s.preset.ease_ms) == 2.0
    off = ZoomState(); off.load_preset("presentation")
    assert off.level_index == -1 and off.zoom == 1.0


def test_two_retargets_before_a_frame_ease_from_what_was_shown():
    s = ZoomState(); s.cycle(); s.cycle()                  # 1.5x was never drawn
    assert s.zoom == 2.0 and s.zoom_at(0) == 1.0
    s.zoom_at(s.preset.ease_ms); s.cycle()                 # 2.0x was drawn, then re-target
    assert s.zoom_at(0) == 2.0


def test_follow_starts_from_the_center_on_screen_after_a_zoom_out():
    s = ZoomState(); s.set_level(2)
    for _ in range(50): s.follow((1.0, 0.5))
    assert abs(s.center[0] - (1 - 0.5/3.0)) < 1e-9
    s.set_level(0)                                          # 1.5x: the center can be 1/3 .. 2/3
    shown = s.transform(1920, 1080)["crop_x"]
    s.follow((0.45, 0.5))                                   # inside the safe box
    assert abs(s.center[0] - 2/3) < 1e-9 and s.transform(1920, 1080)["crop_x"] == shown
    s.follow((0.0, 0.5))                                    # far left: the picture moves this tick
    assert s.transform(1920, 1080)["crop_x"] < shown


def test_nan_is_not_a_valid_preset_number():
    nan = float("nan")
    for bad in (Preset("x", levels=(nan,)), Preset("x", deadzone_px=nan), Preset("x", follow_speed=nan),
                Preset("x", margin=nan)):
        try: bad.validate(); raise AssertionError("NaN accepted")
        except ValueError: pass


def test_zoom_to_mouse():
    """pytest entry: the script-style checks above, collected like every other suite."""
    assert run() > 0
