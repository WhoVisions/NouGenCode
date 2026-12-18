"""Previsualization / animatic spec, reversed native.

Donor: Dave, 2026-12-18, "GPT-6.3 Astra & C++ Just Unlocked a New Era
for AI Video (No Higgsfield)" (youtube UYVDOcW9WvE). Donor model/product
claims (GPT-6.3 Astra, Seedance 2.5/Happy 1, Kling 4.5, aggregator
pricing) are donor-reported, UNVERIFIED here; no donor surface is a
dependency. Invariants reversed:
- Three-step loop: pre-production previs -> production -> post.
  Most AI-video users only do step two (prompt, dice-roll). The loop
  closes when previs and post exist.
- Previs = code-rendered rough draft (animatic): beats timed to
  seconds, camera moves, subject placement — tunable parameters in
  code, changed BEFORE any generation spend. Color, duration, layout
  edits here cost a parameter change, not credits.
- Production is guided, not prompted blind: previs clip + reference
  stills (frames promoted to film stills) go to the video model;
  beats aligned to exact seconds are followed.
- Decision rule (with postrender.py): pointable local change -> post
  renderer; whole movement/3D wrong -> back to previs, change there.
This module owns the previs spec: timed beats, tunable params,
reference-still plan, and the production handoff packet.
"""
from dataclasses import dataclass, field

DONOR = "youtube UYVDOcW9WvE via Dave 2026-12-18; model claims unverified"
STEPS = ("pre-production", "production", "post-production")


@dataclass
class Beat:
    start_s: float
    end_s: float
    action: str
    camera: str = ""
    subject_at: str = ""          # placement the model must follow

    def validate(self):
        e = []
        if self.end_s <= self.start_s:
            e.append("beat end must exceed start")
        if not self.action.strip():
            e.append("beat needs an action")
        return e


@dataclass
class Previs:
    title: str
    beats: list = field(default_factory=list)
    params: dict = field(default_factory=dict)   # tunable: colors, sizes...
    fps: int = 24

    @property
    def duration_s(self):
        return max((b.end_s for b in self.beats), default=0.0)

    def validate(self):
        e = []
        if not self.beats:
            e.append("previs needs beats: rough draft before spend")
        prev_end = 0.0
        for b in sorted(self.beats, key=lambda x: x.start_s):
            e += b.validate()
            if b.start_s < prev_end:
                e.append(f"beat at {b.start_s}s overlaps previous")
            prev_end = max(prev_end, b.end_s)
        return e

    def tune(self, **changes):
        """Parameter change instead of regeneration. Returns changed keys."""
        changed = [k for k, v in changes.items() if self.params.get(k) != v]
        self.params.update(changes)
        return changed

    def reference_stills(self, per_beat=1):
        """Frames to promote to film stills for the production handoff."""
        stills = []
        for i, b in enumerate(sorted(self.beats, key=lambda x: x.start_s)):
            for j in range(per_beat):
                t = b.start_s + (b.end_s - b.start_s) * (j + 0.5) / per_beat
                stills.append({"beat": i, "at_s": round(t, 3),
                               "frame": int(round(t * self.fps)),
                               "purpose": "reference still for production"})
        return stills

    def production_packet(self):
        """What production receives: previs + stills + timed beats.
        Spend happens only after this validates — change it here free."""
        errors = self.validate()
        return {"title": self.title, "duration_s": self.duration_s,
                "beats": [{"start_s": b.start_s, "end_s": b.end_s,
                           "action": b.action, "camera": b.camera,
                           "subject_at": b.subject_at}
                          for b in sorted(self.beats, key=lambda x: x.start_s)],
                "params": dict(self.params),
                "reference_stills": self.reference_stills(),
                "ready_to_spend": not errors, "errors": errors,
                "provenance": DONOR}
