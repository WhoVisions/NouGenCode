from native.documentary import *
def test_intake_defaults_and_validation():
    c=intake("empires and wars","en",minutes=2)
    assert c["minutes"]==2 and c["aspect"]=="16:9" and c["tone"]=="dark and mysterious"
    assert intake("space")["minutes"]==1
    try: intake("cooking"); assert False
    except ValueError: pass
def test_topics_script_packaging():
    ts=[Topic("A","hook.","viral",0.4),Topic("Christmas 1914","enemies stopped.","archive",0.95)]
    assert rank_topics(ts)[0].title=="Christmas 1914"
    assert script_budget(2)==300
    p=packaging(ts[1]); assert p["voice_settings"]["voice"] and p["tags"]
def test_beats_sourcing_timing_credits():
    beats=beat_sheet(["Guns stopped.","Men met."],[
      {"on_screen":"no man's land photo","keywords":"christmas truce 1914","source":"Imperial War Museums","license":"public domain"},
      {"on_screen":"trenches illustration","keywords":"trenches christmas trees"}])
    assert source_visual(beats[0],True)=="archive"
    assert source_visual(beats[1],False)=="generated"
    assert len(check_images(beats))==2
    beats[0].checked=beats[1].checked=True; assert check_images(beats)==[]
    t=time_beats(beats,120); assert t[-1]["end"]==120 and t[0]["caption"]=="Guns stopped."
    cr=credits(beats); assert "Imperial War Museums" in cr and "AI generated" in cr
def test_self_check():
    assert self_check([{"start":0,"end":3}],True,True)["pass"]
    assert not self_check([],False,True)["pass"]
