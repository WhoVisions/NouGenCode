import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", ".."))
from native.musevideo import Scene, edit_prompt, extend_prompt, batch_plan

def test_plain_intent_first():
    s = Scene("a raccoon agent checks a crate marked EMPTY and it whinnies",
              vocab=("cinematic", "handheld"))
    p = s.prompt()
    assert p.startswith("a raccoon agent")
    assert "anamorphic" in p and "Handheld tracking" in p

def test_caps_enforced():
    assert Scene("x", seconds=31).validate()
    assert Scene("x", images=21).validate()
    assert Scene("x", videos=6).validate()
    assert Scene("x", audio=6).validate()
    assert Scene("x", seconds=30, images=20, videos=5, audio=5).validate() == []

def test_edit_keeps_everything_else():
    e = edit_prompt("the pigeon man in video 1", "the red man in image 1", 17)
    assert e["credits"] == 17 and e["genjutsu_credits"] == 119
    assert "keep everything else exactly the same" in e["prompt"]

def test_extend_needs_direction():
    try:
        extend_prompt("")
        assert False
    except ValueError:
        pass
    e = extend_prompt("John steps off the ski without his jacket")
    assert e["references_allowed"] is False

def test_mri_batch_math():
    scenes = [Scene(f"scene {i}", seconds=10) for i in range(132)]
    plan = batch_plan(scenes)
    assert plan["seconds"] == 1320 and plan["minutes"] == 22.0
    assert plan["credits"] == 1320
    assert plan["seedance_credits"] == 9240
    assert plan["errors"] == []
