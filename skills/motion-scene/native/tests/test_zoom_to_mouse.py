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
if __name__=="__main__": run()


def test_zoom_to_mouse():
    """pytest entry: the script-style checks above, collected like every other suite."""
    assert run() > 0
