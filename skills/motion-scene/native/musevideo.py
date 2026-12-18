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
