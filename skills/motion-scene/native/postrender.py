"""Post-production per-edit renderer spec, reversed native.

Donor: Dave, 2026-12-18, "GPT-6.3 Astra & C++ Just Unlocked a New Era
for AI Video (No Higgsfield)" (youtube UYVDOcW9WvE). Donor claims
(video-understanding model writes C++ renderers; model names/pricing)
are donor-reported, UNVERIFIED; the invariant is surface-free:
- A generated clip with a local flaw is NOT regenerated (dice-roll,
  credits, new errors). A custom renderer is written for that one
  edit: track the target in every frame, composite the coded change
  (effect, color-mask swap, text fix, extension past last frame),
  values tunable in code (portal blue -> red = parameter change).
- Self-check is part of the contract: inspect output frames, catch
  spill (mask catching warm window light), fix, re-check.
- Decision rule: pointable local change (word, color, effect) ->
  post renderer. Whole movement/3D wrong -> back to previs
  (previs.py), change there before re-spending.
- Cost logic: regeneration = price x expected rolls; renderer =
  deterministic compute. Compare before choosing.
This module owns the edit spec, routing decision, and cost math.
"""
from dataclasses import dataclass, field

DONOR = "youtube UYVDOcW9WvE via Dave 2026-12-18; model claims unverified"
EDIT_KINDS = ("effect-composite", "color-mask", "text-fix", "extension")
LOCAL_KINDS = EDIT_KINDS  # all pointable; movement/3D is not an edit kind


@dataclass
class PostEdit:
    kind: str                      # one of EDIT_KINDS
    target: str                    # pointable thing: word, color, object
    change: str                    # desired result, plain language
    params: dict = field(default_factory=dict)  # tunable renderer values
    fps: int = 24

    def validate(self):
        e = []
        if self.kind not in EDIT_KINDS:
            e.append(f"kind must be one of {EDIT_KINDS}")
        if not self.target.strip():
            e.append("post edit needs a pointable target")
        if not self.change.strip():
            e.append("post edit needs a desired change")
        return e

    def contract(self, clip_seconds):
        """Track -> composite -> self-check, per frame."""
        frames = int(round(clip_seconds * self.fps))
        return {"kind": self.kind, "target": self.target,
                "change": self.change, "params": dict(self.params),
                "frames": frames,
                "steps": ["track target in every frame",
                          "composite coded change over tracked region",
                          "blend edges/light spill onto surroundings",
                          "self-check output frames for mask spill",
                          "fix spill and re-check before delivery"],
                "tunable": "change params, re-render; never regenerate clip",
                "provenance": DONOR}


def route(change_scope):
    """'local' (pointable) -> post renderer; 'movement'/'3d' -> previs."""
    if change_scope == "local":
        return {"route": "post-renderer",
                "why": "pointable change: track, composite, self-check"}
    if change_scope in ("movement", "3d", "whole-scene"):
        return {"route": "previs",
                "why": "whole movement/3D wrong: fix previs before re-spend"}
    return {"route": "unknown", "why": "label scope local or movement first"}


def cost_compare(clip_seconds, price_per_second, expected_rolls,
                 renderer_cost=0.0):
    """Dice-roll regeneration vs deterministic renderer. Prices are
    caller-supplied; donor pricing claims stay unverified."""
    regen = clip_seconds * price_per_second * max(expected_rolls, 1)
    return {"regeneration_expected": round(regen, 4),
            "renderer": round(renderer_cost, 4),
            "cheaper": "renderer" if renderer_cost < regen else "regeneration",
            "note": "regeneration also risks new errors each roll"}
