from native import editloop
from native.editloop import (simple_stack, template_from_past,
    self_watch_gate, chunk_recording, media_access, style_blend,
    render_plan, model_council, DONOR_CLAIMS_UNVERIFIED)

def test_simple_stack_and_template():
    assert simple_stack(["editor"])["ready"]
    assert simple_stack(["a", "b", "c"])["warnings"]
    t = template_from_past("intro-v3.mp4", ["new topic"])
    assert "thousand prompts" in t["rule"]
    try:
        template_from_past("", []); assert False
    except ValueError: pass

def test_self_watch_gate_loops_and_shows_work():
    g = self_watch_gate(4, 72, labeled_frames=["0:42 waveform"])
    assert not g["passed"] and "V5" in g["next"]
    assert self_watch_gate(5, 91)["passed"]
    assert self_watch_gate(5, 91)["warnings"]  # no labeled frames
    try:
        self_watch_gate(1, 50, threshold=70); assert False
    except ValueError: pass

def test_chunks_and_media_and_style():
    c = chunk_recording(["a", "b", "c"], restart_index=1)
    assert c["kept"] == ["a", "c"]
    assert media_access(["human-audio", "human-content",
                         "generative"])["ready"]
    assert media_access(["generative"])["missing"]
    assert not style_blend(["creator-a"])["ready"]
    assert style_blend(["creator-a", "creator-b"],
                       "purple grade")["ready"]

def test_render_and_council_and_claims():
    r = render_plan(240, local_hours=20, rented_hours=2)
    assert r["speedup"] == 10.0 and r["cost_usd"] is None
    assert "unverified" in r["cost_basis"]
    assert render_plan(240, 20, 2, hourly_usd=0.89)["cost_usd"] == 1.78
    m = model_council({"visual-understanding": "model-a",
                       "overlays": "model-b", "cuts": "model-c"})
    assert m["ready"] and "unverified" in m["claims_basis"]
    assert "GPT-6.3 Astra visual understanding" in DONOR_CLAIMS_UNVERIFIED

def test_loop_budget_ship():
    assert "ship" in editloop.loop_budget([70, 88])["verdict"]
def test_loop_budget_plateau():
    r = editloop.loop_budget([70, 71, 70])
    assert r["plateau"] and "plateau" in r["verdict"]
def test_loop_budget_regression_and_cap():
    assert editloop.loop_budget([80, 72])["regressed"]
    assert "budget spent" in editloop.loop_budget([60,65,70,75,80])["verdict"]
def test_edit_packet_ready():
    r = editloop.edit_packet("ref.mp4", ["new topic"], ["editor"],
        ["human-audio","human-content","generative"],
        {"visual-understanding":"a","cuts":"b"}, own_direction="purple grade")
    assert r["ready"], r["blockers"]
def test_edit_packet_blockers_named():
    r = editloop.edit_packet("ref.mp4", [], [], ["generative"], {})
    assert not r["ready"] and len(r["blockers"]) >= 4
