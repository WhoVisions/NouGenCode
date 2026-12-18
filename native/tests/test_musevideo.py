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

from native.musevideo import (character_sheet, direction_check, micro_action,
                              split_scene, shot_packet, COPY_AUDIO_LINE)

def test_character_sheet_not_one_photo():
    sheet = character_sheet("John Rouse")
    assert sheet["views"][:3] == ["front", "side", "back"]
    assert "trying-not-to-laugh" in sheet["views"]

def test_action_not_feeling():
    assert direction_check("He tries not to laugh.")
    assert direction_check("Press lips together. Breathe through nose.") == []
    note = micro_action("tries not to laugh",
                        ["Press your lips together",
                         "Let one corner of your mouth escape",
                         "Recover before they notice"])
    assert "corner" in note

def test_split_30_into_3x10():
    assert split_scene(30) == [10, 10, 10]
    assert split_scene(22 * 60) == [10] * 132

def test_shot_packet_voice_warning():
    assert shot_packet("sheet", "dock", None)["warnings"]
    ok = shot_packet("sheet", "dock", "chyron-voice.wav")
    assert ok["warnings"] == [] and ok["copy_audio_line"] == COPY_AUDIO_LINE

from native.musevideo import usd_cost, reference_tag, extend_with_source
def test_official_pricing_mri():
    assert usd_cost(1320) == 105.60      # full 22-min pilot
    assert usd_cost(240) == 19.20        # prologue
    assert usd_cost(10, images=4) == 0.84
def test_reference_tags_and_extend_source():
    assert reference_tag("Image", 1) == "@Image1"
    assert reference_tag("Audio", 2) == "@Audio2"
    assert extend_with_source("John walks off", "john-sheet.webp")["references_allowed"]

from native.musevideo import edit_plan, extend_chain
def test_edit_stays_first_one_change():
    e = edit_plan(["the walk", "the vendor", "the handover"],
                  "snowy Christmas evening, breath fogs", sound_swap="fairy-light ambience")
    assert e["prompt"].startswith("Keep the walk")
    assert "Change only" in e["prompt"]
def test_extend_chain_35s():
    c = extend_chain(15, [10, 10])
    assert c["total_seconds"] == 35 and c["clips"] == 3

from native.musevideo import reference_strategy, look_packet, DONOR_CREDIT_CLAIMS
def test_fewer_refs_character_locked():
    r = reference_strategy("john-sheet.webp", extra_refs=["dock-plate"])
    assert r["locked"] == ["john-sheet.webp"] and r["warnings"] == []
    assert "location" in r["carry_in_prompt"]
def test_clean_plate_and_pileup_warn():
    r = reference_strategy("sheet", extra_refs=["a", "b", "c"], plate_look="clean")
    assert len(r["warnings"]) == 2
    assert reference_strategy(None)["warnings"]
def test_look_needs_both_halves():
    assert look_packet("handheld tracking, anamorphic", ["plate1"])["ready"]
    assert look_packet("", [])["missing"] == ["prompt structure", "reference plates"]
    assert "unverified" in DONOR_CREDIT_CLAIMS["basis"]

from native.musevideo import (flaw_direction, prompt_guide_packet,
    ugc_label_gate, draft_ladder, story_bible, director_stage,
    duplex_contract, DONOR_CLAIMS_UNVERIFIED)
def test_directed_flaws_sell_realism():
    s = flaw_direction(["camera-operator-late", "subject-mid-swallow"])
    assert "beat late" in s and "swallowing" in s
    try:
        flaw_direction(["random-glitch"]); assert False
    except ValueError: pass
def test_ugc_label_gate_blocks_unlabeled():
    assert not ugc_label_gate("ugc", labeled=False)["ship"]
    assert ugc_label_gate("ugc", labeled=True)["ship"]
    assert ugc_label_gate("documentary", labeled=False)["ship"]
def test_draft_ladder_and_bible_and_stage():
    d = draft_ladder(30)
    assert d["full_usd"] == 2.40 and d["draft_usd"] == 0.48
    assert "unverified" in d["fraction_basis"]
    assert story_bible(["John"], ["dock"], "purple grade")["ready"]
    assert story_bible([], [], "")["missing"]
    assert director_stage(["John"], "golden hour", ["push-in"])["camera_path"]
def test_duplex_and_guide_and_claims_labeled():
    assert duplex_contract(interrupt=True)["warnings"]
    assert not duplex_contract(interrupt=True, tested_live=True)["warnings"]
    assert "budget 3" in prompt_guide_packet("guide", "dog reveal")["expected_generations"]
    assert "GPT-6.3 Astra" in DONOR_CLAIMS_UNVERIFIED
