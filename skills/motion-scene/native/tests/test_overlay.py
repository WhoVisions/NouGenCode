import os
import sys,os; sys.path.insert(0,os.path.join(os.path.dirname(__file__),".."))
from overlay import OverlaySpec,template_packet,GEOMETRY
def ok(**kw): return OverlaySpec(headline="YOUR AI\nFORGETS YOU",sub="Shards are memory.",
  script="Shards are memory connect them all",credit="Generated B-roll · not posted",**kw)
def test_clean_video_passes(): assert ok().validate()==[]
def test_still_pulse_fails(): assert any("moving video" in e for e in ok(background_kind="still").validate())
def test_headline_law(): s=ok(); s.headline="ONE TWO THREE FOUR FIVE"; assert s.validate()
def test_estimated_lock(): assert ok(estimated_lock=True).validate()
def test_estimated_ok(): s=ok(estimated_lock=True); s.sub="84.8% ESTIMATED"; assert s.validate()==[]
def test_credit_required(): s=ok(); s.credit=""; assert s.validate()
def test_frame_plan_karaoke():
  f=ok().frame_plan(5,10); assert f["karaoke"]["current_word"]; assert 0<f["telemetry_lit"]<=28
def test_headline_shrinks_after_3s():
  assert ok().frame_plan(1,10)["headline_size"]==150 and ok().frame_plan(4,10)["headline_size"]==104
def test_geometry_locked():
  assert GEOMETRY["masthead"]["text"]=="NOU GEN NEWS" and GEOMETRY["karaoke"]["y"]==1460
def test_packet_ready(): assert template_packet(ok())["ready"] is True


def test_headline_lines_and_earnings_claims():
    from overlay import OverlaySpec
    def errs(headline="REAL MOTION", sub="s", script="one two", **kw):
        return OverlaySpec(headline, sub, script, "credit", **kw).validate()
    assert errs() == [] and errs("REAL\nMOTION") == []
    assert any("2 lines" in e for e in errs("A\nB\nC"))
    for text in ("$5,000/day guaranteed", "make 300 dollars a week", "Guaranteed €50"):
        assert any("ESTIMATED" in e for e in errs(script=text)), text
        assert errs(script=text, sub="ESTIMATED") == []
    for text in ("fined $5 billion", "a day in Miami", "monthly report"):
        assert errs(script=text) == [], text
    assert OverlaySpec("A", "s", "x", " ").validate()

def test_web_overlay_splits_words_like_python():
    src = open(os.path.join(os.path.dirname(__file__), "..", "..", "react", "HeroOverlay.tsx"), encoding="utf-8").read()
    assert "script.trim().split(" in src
