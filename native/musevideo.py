"""Muse Video 2 prompting, reversed native.

Donor: Dave, 2026-12-17, "Meta Muse Video 2 Makes The Most Realistic
AI Video I've Ever Seen" transcript (youtube OdyRCvcYy9g).
Invariants reversed, no dependency on the donor surface:
- The model fills blanks: prompt = plain scene intent ("whisper-flow"),
  not Seedance-style exhaustive specification. Over-specifying fights it.
- Filmmaker vocabulary is the expansion layer, added only when the
  director means it (handheld tracking, anamorphic, destruction physics).
- Hard limits: 30s max generation, 720p fixed, references capped at
  20 images / 5 videos / 5 audio. Plan inside them, never around them.
- Cost is linear and cheap: ~1 credit/second (donor-reported, unverified
  here) vs ~7x for Seedance 2.5 720p; edit-video ~1 credit/second vs
  ~7x Genjutsu. Budget math is deterministic from seconds.
- Edit-video: replace one element, keep everything else exactly the
  same; match source length. Extend-video: continue from last frame,
  but direct what happens next — never let the model decide story.
- Realism/acting/interaction is the strength; faces warp on impact,
  voices can autotune/laugh wrong. QA gates check those first.
This module owns prompt compilation, reference budgeting, cost math,
and batch planning. The model itself is a surface, not owned here.
"""
from dataclasses import dataclass, field

MAX_SECONDS = 30
FIXED_HEIGHT = 720
REF_CAPS = {"images": 20, "videos": 5, "audio": 5}
CREDITS_PER_SECOND = 1          # donor-reported, label unverified
SEEDANCE_MULTIPLE = 7           # donor-reported comparison
GENJUTSU_MULTIPLE = 7           # 119 vs 17 credits on a 17s edit

FILMMAKER_VOCAB = {
    "handheld": "handheld tracking shot, natural operator sway",
    "cinematic": "ultra cinematic, photorealistic, anamorphic lens",
    "kaiju": "kaiju-scale cinematography, realistic destruction physics",
    "selfie": "iPhone selfie vlog framing, arm's-length camera",
    "horror": "dark fantasy horror lighting, practical shadows",
    "reality": "reality-TV coverage, reactive handheld, confessional cut",
}

QA_GATES = ("face-warp-on-impact", "voice-autotune", "laugh-wrong",
            "backward-walk-dynamics", "reference-identity-drift",
            "quality-drop-on-extend")


@dataclass
class Scene:
    intent: str                      # plain-language scene, whisper-flow
    seconds: int = 10
    images: int = 0
    videos: int = 0
    audio: int = 0
    vocab: tuple = ()                # keys into FILMMAKER_VOCAB
    dialogue: str = ""

    def validate(self):
        errors = []
        if not self.intent.strip():
            errors.append("empty intent: model fills blanks, not voids")
        if self.seconds > MAX_SECONDS:
            errors.append(f"{self.seconds}s exceeds {MAX_SECONDS}s cap: split the scene")
        if self.seconds <= 0:
            errors.append("seconds must be positive")
        for kind, cap in REF_CAPS.items():
            if getattr(self, kind) > cap:
                errors.append(f"{kind} {getattr(self, kind)} exceeds cap {cap}")
        for v in self.vocab:
            if v not in FILMMAKER_VOCAB:
                errors.append(f"unknown vocab key {v!r}: mean it or drop it")
        return errors

    def prompt(self):
        """Plain intent first; vocabulary expands, never replaces."""
        parts = [self.intent.strip().rstrip(".") + "."]
        for v in self.vocab:
            parts.append(FILMMAKER_VOCAB[v].capitalize() + ".")
        if self.dialogue:
            parts.append(f'Dialogue: "{self.dialogue}"')
        return " ".join(parts)

    def credits(self):
        return self.seconds * CREDITS_PER_SECOND


def edit_prompt(replace, with_, source_seconds):
    """Edit-video invariant: one element changes, everything else holds,
    length matches source."""
    if source_seconds > MAX_SECONDS:
        raise ValueError("source exceeds 30s cap: trim before edit")
    return {
        "prompt": f"Replace {replace} with {with_}, keep everything "
                  f"else exactly the same.",
        "seconds": source_seconds,
        "credits": source_seconds * CREDITS_PER_SECOND,
        "genjutsu_credits": source_seconds * GENJUTSU_MULTIPLE,
    }


def extend_prompt(next_beat, seconds=30):
    """Extend invariant: director states what happens next; the model
    never decides story. No extra references allowed on extend."""
    if not next_beat.strip():
        raise ValueError("extend needs a directed next beat, not a blank")
    if seconds > MAX_SECONDS:
        raise ValueError("extend exceeds 30s cap")
    return {
        "prompt": f"Extend this video exactly where it left off: {next_beat}",
        "seconds": seconds,
        "credits": seconds * CREDITS_PER_SECOND,
        "references_allowed": False,
        "qa": ["quality-drop-on-extend", "reference-identity-drift"],
    }


def batch_plan(scenes):
    """Deterministic batch: totals, cost, comparison, QA gates."""
    errors = []
    for i, s in enumerate(scenes, 1):
        errors += [f"scene {i}: {e}" for e in s.validate()]
    seconds = sum(s.seconds for s in scenes)
    credits = sum(s.credits() for s in scenes)
    return {
        "scenes": len(scenes),
        "seconds": seconds,
        "minutes": round(seconds / 60, 2),
        "credits": credits,
        "seedance_credits": credits * SEEDANCE_MULTIPLE,
        "height": FIXED_HEIGHT,
        "errors": errors,
        "qa_gates": list(QA_GATES),
        "cost_basis": "donor-reported 1 credit/sec, unverified live",
    }

# --- second donor: real face/voice test (Dave, 2026-12-17, QpdAcudxnKs) ---
# New invariants: character sheet beats one photo; positive direction
# only; write what the person DOES, not how they feel; same reference
# trio every shot for consistency; split long scenes into 10s clips so
# a failure redoes one clip, not the scene; no voice reference means
# the model invents one (accent included).

MIN_SECONDS = 4
REFERENCE_TRIO = ("face-sheet", "set-picture", "voice-sample")
CHARACTER_SHEET = ("front", "side", "back", "laughing", "surprised",
                   "trying-not-to-laugh")
COPY_AUDIO_LINE = "Copy the audio exactly without any changes."
FEELING_WORDS = ("happy", "sad", "angry", "nervous", "excited",
                 "tries not to laugh", "feels", "emotional")

QA_GATES_2 = ("counting-skips", "invented-accent-no-voice-ref",
              "head-scale", "ignored-action", "extra-action",
              "wardrobe-swap", "set-drift-between-clips",
              "action-count-wrong", "hands-on-edit")


def character_sheet(subject):
    """One photo is not a reference; a sheet is."""
    return {"subject": subject, "views": list(CHARACTER_SHEET),
            "rule": "front/side/back plus expressions, every shot"}


def direction_check(prompt):
    """Positive direction, action not feeling. Returns violations."""
    p = prompt.lower()
    bad = [w for w in FEELING_WORDS if w in p]
    if "don't" in p or "do not" in p or "no " in p.split(".")[0]:
        bad.append("negative-direction: say what to see, not what not to")
    return bad


def micro_action(feeling, actions):
    """Replace a feeling note with playable micro-actions."""
    if not actions:
        raise ValueError("a feeling note needs micro-actions to play")
    return ". ".join(a.rstrip(".") for a in actions) + "."


def split_scene(total_seconds, clip_seconds=10):
    """Long scene -> short clips: more usable takes, redo one failure."""
    if clip_seconds < MIN_SECONDS or clip_seconds > MAX_SECONDS:
        raise ValueError("clip length outside 4-30s model range")
    clips, left = [], total_seconds
    while left > 0:
        take = min(clip_seconds, left)
        if take < MIN_SECONDS and clips:
            clips[-1] += take
            break
        clips.append(take)
        left -= take
    return clips


def shot_packet(face_sheet, set_picture, voice_sample):
    """Same three references every shot: consistency is a packet,
    not a hope. Missing voice = invented voice, flagged."""
    packet = {"face-sheet": face_sheet, "set-picture": set_picture,
              "voice-sample": voice_sample}
    warnings = []
    if not voice_sample:
        warnings.append("no voice reference: model invents voice/accent")
    if not face_sheet:
        warnings.append("no face sheet: identity drifts")
    return {"packet": packet, "warnings": warnings,
            "copy_audio_line": COPY_AUDIO_LINE if voice_sample else None}

# --- official Meta page, Dave 2026-12-17 (Dec 16 2026 announcement) ---
# Muse Video 2 $0.08/second input+output video; Muse Image 2
# $0.01/image. References inline as @Image/@Audio; extend can add a
# source image to bring a character back (donor video said no extra
# references on extend — official page supersedes); first/last frame
# control; rough 3D in, finished shot out; storyboard sheet to film.
# Agent skill guide: dev.meta.ai/docs/skills/muse-video-2-guide.md
# (fetch blocked from this VM 2026-12-17, contents unverified).

USD_PER_SECOND = 0.08
USD_PER_IMAGE = 0.01

def usd_cost(seconds, images=0):
    return round(seconds * USD_PER_SECOND + images * USD_PER_IMAGE, 2)

def reference_tag(kind, index):
    if kind not in ("Image", "Audio", "Video"):
        raise ValueError("reference kind must be Image, Audio, or Video")
    return f"@{kind}{index}"

def extend_with_source(next_beat, source_image=None, seconds=30):
    plan = extend_prompt(next_beat, seconds)
    plan["source_image"] = source_image
    plan["references_allowed"] = bool(source_image)
    return plan

# --- third donor: full workflow test (Dave, 2026-12-17, oZsSCkbYPYs) ---
# Sheet discipline: plain outfit, no logos/lettering/jewelry/watch,
# empty hands — every detail is a thing the model must repeat.
# Location plates: lived-in detail, no people/hands in plate.
# Name the camera: friend's phone / documentary / action cam / news
# helicopter decides real-footage vs CGI. Control modes: directed
# plans beats+camera, locked invents nothing. Edit keeps everything
# unmentioned: stays-list first, ONE change, sound swaps with subject.
# Extend returns only new footage; chain from newest extension and
# repeat camera/light/character line to hide seams.

SHEET_RULES = ("plain outfit, no patterns", "no logos or lettering",
               "no jewelry, no watch", "empty hands",
               "max quality: sheet errors copy into every shot")
PLATE_RULES = ("lived-in detail: crumbs, folded towel, scratches",
               "no people, no hands in plate",
               "describe camera: lens, ISO grain for night")
CAMERAS = ("friend's phone handheld", "documentary camera",
           "action camera", "news helicopter", "handheld vlog")
CONTROL_MODES = ("directed", "locked")

def edit_plan(stays, change, at_second=None, sound_swap=None):
    if not stays:
        raise ValueError("edit needs a stays-list: unmentioned is kept")
    if not change.strip():
        raise ValueError("edit needs exactly one change")
    prompt = "Keep " + ", ".join(stays) + f". Change only: {change}."
    if at_second is not None:
        prompt += f" The change happens at {at_second} seconds."
    if sound_swap:
        prompt += f" Sound: {sound_swap}."
    return {"prompt": prompt, "control": "locked"}

def extend_chain(base_seconds, extensions):
    """Chain from newest extension; total unbroken take length."""
    total = base_seconds + sum(extensions)
    return {"total_seconds": total, "clips": 1 + len(extensions),
            "seam_line": "same camera, light, sound, and character "
                         "exactly as before",
            "rule": "extend the extension, never the original again"}

# --- fourth donor: filmmaker breakdown (Dave, 2026-12-18, Fvzu8J3IniE) ---
# Reference plates must carry the cinema look already: too clean /
# too perfect refs produce plastic results ("so bad they're good" —
# grain, imperfect light, lived texture in the plate, not polish).
# Consistency strategy inverts the trio instinct: FEWER references,
# lock the character reference only, carry the rest in the prompt.
# Generic location plate is fine; do not over-specify spatial
# continuity (side-of-room to side-of-room) — quick cinematic pieces.
# Strengths noted: UGC/ASMR (spatial audio, tap left-to-right),
# finger-counting accuracy (count matches fingers shown).
# Prompt structure + reference plates sell the look JOINTLY; neither
# alone. Donor credit claims unverified: 30 credits/30s at 720p,
# ~3000 credits for a 4-5 min film (official list $0.08/s above).

PLATE_LOOK_RULES = ("cinema look in the plate itself: grain, imperfect light",
                    "too clean/perfect plate = plastic result",
                    "generic location plate ok; no spatial-continuity spec")
CAPABILITY_NOTES = ("ugc-asmr-spatial-audio", "finger-count-accuracy",
                    "realism-over-consistency-baby-model")
DONOR_CREDIT_CLAIMS = {"credits_30s_720p": 30,
                       "credits_4_5min_film": 3000,
                       "basis": "donor-reported, unverified; official $0.08/s"}

def reference_strategy(character_ref=None, extra_refs=(), plate_look="cinema"):
    """Fewer refs, character locked, rest in prompt. Warns on the
    two failure modes: clean plates and reference pile-up."""
    warnings = []
    if plate_look in ("clean", "perfect", "studio-polished"):
        warnings.append("clean plate: plastic result risk, add grain/texture")
    if len(extra_refs) > 2:
        warnings.append("reference pile-up: consistency drops, move detail to prompt")
    if not character_ref:
        warnings.append("no character reference locked: identity is prompt-only")
    return {"locked": [character_ref] if character_ref else [],
            "extra_refs": list(extra_refs),
            "carry_in_prompt": ["location", "action", "camera", "light"],
            "warnings": warnings,
            "rule": "plates sell look, prompt sells action, jointly"}

def look_packet(prompt_structure, plates):
    """Look = prompt structure x plates; missing either is flagged."""
    missing = []
    if not prompt_structure.strip():
        missing.append("prompt structure")
    if not plates:
        missing.append("reference plates")
    return {"ready": not missing, "missing": missing,
            "plates": list(plates)}

# --- fifth donor: AI News flood week (Dave, 2026-12-18, shv234jzvXY) ---
# ALL model/product claims donor-unverified: GPT-6.3 Astra, Skydive,
# Gemini Live/Duplex/Helium, GPT Live 1.2, GenSpark Media Studio,
# Claude QuickWrite, Arena ranking. Invariants only:
# Realism tells: lip-sync strongest yet; audio still uncanny (barely-
# audible AI vibe); background figure lips leak the speaker's line.
# Directed flaws sell realism: camera operator late reacting, zoom
# screw-up, subject mid-swallow when line starts — imperfection is
# directed, not accidental. Prompt-guide workflow: feed a proven
# prompt guide to a model, state desired beat, model writes prompt,
# one-generation result (donor-reported). UGC realism = scam surface:
# labeling gate before any product/UGC-style clip ships. Draft-preview
# cost ladder generalized native: cheap low-res draft (~20% claim)
# approves shot before full-price render. Story bible: characters/
# environments/style locked in one doc feeding every generation.
# 3D director stage: position characters, set lighting, draw camera
# path before generation. Duplex contract: interrupt + gesture-stop
# must be explicit, tested live, never assumed from demo.

REALISM_TELLS = ("audio-uncanny-vibe", "background-lip-leak",
                 "lip-sync-strongest-yet")
DIRECTED_FLAWS = ("camera-operator-late", "zoom-screw-up",
                  "subject-mid-swallow", "reactive-reframe")
DONOR_CLAIMS_UNVERIFIED = ("GPT-6.3 Astra", "Skydive", "Gemini Live 1",
    "Gemini Live Duplex 1", "Gemini Helium", "GPT Live 1.2",
    "GenSpark Media Studio", "Claude QuickWrite", "Arena #1 ranking")

def flaw_direction(flaws):
    """Directed imperfection lines for the prompt; unknown flaw rejected."""
    bad = [f for f in flaws if f not in DIRECTED_FLAWS]
    if bad:
        raise ValueError(f"unknown directed flaw {bad}: mean it or drop it")
    lines = {"camera-operator-late": "camera operator reacts a beat late",
             "zoom-screw-up": "zoom overshoots then corrects",
             "subject-mid-swallow": "subject still swallowing as line starts",
             "reactive-reframe": "handheld reframe chases the action"}
    return ". ".join(lines[f] for f in flaws) + ("." if flaws else "")

def prompt_guide_packet(guide, beat):
    """Guide + desired beat -> model writes prompt; one-gen is a
    donor claim, plan a redo budget anyway."""
    if not guide.strip() or not beat.strip():
        raise ValueError("guide and beat both required")
    return {"guide": guide, "beat": beat,
            "instruction": "write the generation prompt from this guide",
            "expected_generations": "1 donor-reported, budget 3"}

def ugc_label_gate(kind, labeled):
    """UGC-realism clips are a scam surface: no label, no ship."""
    if kind in ("ugc", "product", "testimonial") and not labeled:
        return {"ship": False,
                "reason": "unlabeled UGC realism: scam-risk gate"}
    return {"ship": True, "reason": "labeled or non-UGC"}

def draft_ladder(seconds, draft_fraction=0.20):
    """Cheap draft approves shot; full price only for best version.
    Fraction donor-reported (480p preview), generalized native."""
    full = usd_cost(seconds)
    return {"draft_usd": round(full * draft_fraction, 2),
            "full_usd": full, "fraction_basis": "donor-reported, unverified",
            "rule": "approve at draft, render full once"}

def story_bible(characters, environments, style):
    """One locked doc feeds every generation: consistency source."""
    missing = [n for n, v in (("characters", characters),
               ("environments", environments), ("style", style)) if not v]
    return {"ready": not missing, "missing": missing,
            "characters": list(characters),
            "environments": list(environments), "style": style}

def director_stage(characters, lighting, camera_path):
    """3D stage spec before generation: placement, light, drawn path."""
    if not camera_path:
        raise ValueError("director stage needs a drawn camera path")
    return {"characters": list(characters), "lighting": lighting,
            "camera_path": list(camera_path),
            "rule": "stage first, generate second"}

def duplex_contract(interrupt=False, gesture_stop=False, tested_live=False):
    """Interrupt/gesture are contracts to test live, not demo facts."""
    warnings = []
    if (interrupt or gesture_stop) and not tested_live:
        warnings.append("duplex claim untested live: demo != contract")
    return {"interrupt": interrupt, "gesture_stop": gesture_stop,
            "tested_live": tested_live, "warnings": warnings}
