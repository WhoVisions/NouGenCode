import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from clipper import (Shot, ClipPlan, frame_diff_gate, segment_filter,
                     cover_crop)

def good_plan():
    # delivered 2026-12-19 motion1 shape: neural -> cracking glass -> brain
    return ClipPlan(
        script="Shards are memory. Drop the crystal ball, it shatters.",
        script_duration_s=21.7,
        credit="Licensed motion B-roll (Pexels) - Dave's words, revoiced",
        shots=[
            Shot("Shards are memory", "neural17144481.mp4", "licensed",
                 "https://www.pexels.com/video/17144481/", duration_s=6.5),
            Shot("Drop it, it shatters", "crack12442139.mp4", "licensed",
                 "https://www.pexels.com/search/videos/cracking%20glass/",
                 duration_s=6.0, start_s=20),
            Shot("Connect the shards", "brain18333010.mp4", "licensed",
                 "https://www.pexels.com/video/18333010/",
                 duration_s=9.2, start_s=5),
        ])

def test_good_plan_passes():
    assert good_plan().validate() == []

def test_missing_rights_label_rejected():
    p = good_plan(); p.shots[0].rights = ""
    assert any("rights label required" in e for e in p.validate())

def test_reference_only_footage_rejected():
    p = good_plan(); p.shots[0].rights = "reference_only"
    assert any("reference-only" in e for e in p.validate())

def test_unlicensed_footage_rejected():
    p = good_plan(); p.shots[1].rights = "unlicensed"
    assert any("must not be used" in e for e in p.validate())

def test_licensed_needs_source_url():
    p = good_plan(); p.shots[0].source_url = ""
    assert any("source_url" in e for e in p.validate())

def test_still_plate_rejected():
    p = good_plan(); p.shots[0].kind = "still"
    assert any("still plate" in e for e in p.validate())

def test_freeze_fill_rejected():
    p = good_plan(); p.shots[0].fill = "freeze"
    assert any("never freeze" in e for e in p.validate())

def test_beat_required():
    p = good_plan(); p.shots[2].beat = " "
    assert any("beat required" in e for e in p.validate())

def test_beat_coverage_mismatch():
    p = good_plan(); p.script_duration_s = 30.0
    assert any("beat coverage" in e for e in p.validate())

def test_credit_required():
    p = good_plan(); p.credit = ""
    assert any("provenance credit" in e for e in p.validate())

def test_estimated_lock():
    p = good_plan(); p.estimated_lock = True; p.sub = "84.8% reduction"
    assert any("ESTIMATED" in e for e in p.validate())
    p.sub = "84.8% ESTIMATED"
    assert p.validate() == []

def test_slowmo_stretch_cap():
    p = good_plan()
    p.shots[0].fill = "slowmo"; p.shots[0].take_s = 2.0  # 3.25x
    assert any("stretch" in e for e in p.validate())
    p.shots[0].take_s = 5.5  # coins-style 1.18x.. under cap
    assert p.validate() == []

def test_shot_cap():
    p = good_plan(); p.shots[2].duration_s = 20.0; p.script_duration_s = 32.5
    assert any("shot cap" in e for e in p.validate())

def test_cut_points_and_contact_sheet():
    p = good_plan()
    assert p.cut_points() == [6.5, 12.5]
    assert p.contact_sheet_times() == [1.0, 10.85, 20.2]

def test_gate_real_motion_passes():
    # avg 34.3 shape: every interval >9, cuts spike
    diffs = [30.0, 28.0, 84.0, 25.0, 22.0, 20.0, 63.0, 18.0, 15.0,
             14.0, 12.0, 11.0]
    ok, reasons = frame_diff_gate(diffs)
    assert ok and reasons == []

def test_gate_pulse_hero_fails_avg():
    diffs = [22.5] * 12  # best old pulse hero avg
    ok, reasons = frame_diff_gate(diffs)
    assert not ok and any("avg frame-diff" in r for r in reasons)

def test_gate_frozen_interval_fails():
    diffs = [40.0] * 11 + [2.0]
    ok, reasons = frame_diff_gate(diffs)
    assert not ok and any("frozen" in r for r in reasons)

def test_gate_needs_13_samples():
    ok, reasons = frame_diff_gate([40.0] * 5)
    assert not ok and any("13 samples" in r for r in reasons)

def test_filters_deterministic():
    s = Shot("beat", "coins5305003.mp4", "licensed", "https://www.pexels.com/video/1/",
             duration_s=8.5, take_s=5.5, fill="slowmo")
    f = segment_filter(s)
    assert "setpts=1.545*(PTS-STARTPTS)" in f
    assert "crop=1080:1920" in f and f == segment_filter(s)
    pp = Shot("beat", "mixer7586157.mp4", "licensed", "https://www.pexels.com/video/1/",
              duration_s=12.9, fill="pingpong")
    assert "reverse" in segment_filter(pp)
    assert cover_crop().startswith("scale=1080:1920")


def _errors(**kw):
    p = good_plan()
    for k, v in kw.items(): setattr(p.shots[0], k, v)
    return p.validate()

def test_rights_gate_checks_the_link_itself():
    for bad in (" ", "u", "javascript:alert(1)", "file:///etc/hosts", "https://", " https://www.pexels.com/x"):
        assert _errors(source_url=bad), bad
    for rights in ("licensed", "public_domain"):
        assert _errors(rights=rights, source_url="")
        for host in ("www.youtube.com/watch?v=1", "youtu.be/1", "clips.twitch.tv/x", "M.YouTube.com/x", "youtube.com./x"):
            assert any("reference-only" in e for e in _errors(rights=rights, source_url="https://" + host)), host
        assert _errors(rights=rights, source_url="https://notyoutube.com/v") == []
    assert _errors(rights="owned", source_url="") == []
    assert _errors(rights="owned", source_url="https://youtube.com/our-own") == []
    assert _errors(rights="owned", source_url="nonsense")

def test_gate_refuses_numbers_that_are_not_numbers():
    for bad in (float("nan"), float("inf")):
        assert frame_diff_gate([bad] * 12)[0] is False
        assert frame_diff_gate([40.0] * 11 + [bad])[0] is False

def test_bad_times_and_hidden_stretch_are_refused():
    nan = float("nan")
    for kw in ({"take_s": -1.0}, {"start_s": -1.0}, {"duration_s": nan}, {"take_s": nan}, {"start_s": nan},
               {"take_s": 1.0}, {"fill": "pingpong"}):
        assert _errors(**kw), kw
    assert _errors(take_s=6.5) == []
    assert _errors(fill="pingpong", take_s=2.0) == []

def test_earnings_claims_need_estimated_without_being_asked():
    p = good_plan(); p.script = "$5,000/day guaranteed."
    assert any("ESTIMATED" in e for e in p.validate())
    p.sub = "ESTIMATED"; assert p.validate() == []
    p.sub = ""; p.script = "The company was fined $5 billion."; assert p.validate() == []

def test_real_renders_have_the_planned_length(tmp_path):
    import shutil, subprocess
    import pytest
    if not (shutil.which("ffmpeg") and shutil.which("ffprobe")): pytest.skip("needs ffmpeg")
    src = tmp_path / "src.mp4"
    subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i", "testsrc=s=90x160:r=30:d=4", str(src)], check=True)
    for i, (kw, want) in enumerate((({"fill": "pingpong", "take_s": 1.0, "start_s": 1.0}, 5.0),
                                    ({"fill": "pingpong", "take_s": 2.0}, 3.0),
                                    ({"fill": "slowmo", "take_s": 1.0, "start_s": 1.0}, 2.0),
                                    ({}, 3.0))):
        out = tmp_path / f"{i}.mp4"
        f = segment_filter(Shot("b", "s", duration_s=want, **kw)).replace("1080:1920", "54:96")
        subprocess.run(["ffmpeg", "-v", "error", "-i", str(src), "-filter_complex", f, "-map", "[v]", str(out)], check=True)
        got = float(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0",
                                    str(out)], check=True, capture_output=True, text=True).stdout)
        assert abs(got - want) < 0.1, (kw, got)
