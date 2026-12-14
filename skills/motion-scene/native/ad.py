"""Product-ad pipeline, reversed native.

Donor: "How to Edit Videos with ChatGPT + CapCut AI" (YouTube
RAPOrFZmtpU) — planner plans, builder builds, human approves at gates
and hand-fixes the last detail. Invariants: plan before make
(reference sheet -> scenes -> edit); one identity description repeated
verbatim in every scene prompt so a subject generated scene-by-scene
stays the same subject; no text baked into generated video (text is
added in the edit, where it stays editable); the edit spec is written
like a brief to a human editor; caption style fixes get saved as a
reusable skill.

Surfaces (not owned here): the image/video models, the editor app,
upload/account plumbing. This module owns the plan, the specs, the
validation, and the fix math.
"""
from dataclasses import dataclass, field

# ------------------------------------------------------------ plan/gates

AD_STEPS = ("reference-sheet", "scenes", "edit")

# choices the human must approve before anything is made at each step
GATE_CHOICES = {
    "reference-sheet": ("image_model", "resolution", "aspect"),
    "scenes": ("video_model", "resolution", "aspect", "audio",
               "durations"),
    "edit": ("scene_order", "hook_text", "cta_text"),
}


@dataclass
class AdPlan:
    """Plan-before-make: steps in order, each gated on human approval
    of its model/resolution choices. Nothing is made before its gate."""
    product: str
    idea: str
    scenes: list                       # scene briefs, in order
    choices: dict = field(default_factory=dict)   # step -> {k: v}
    approved: set = field(default_factory=set)

    def steps(self):
        return [{"step": s, "gate_choices": list(GATE_CHOICES[s]),
                 "choices": self.choices.get(s, {}),
                 "approved": s in self.approved} for s in AD_STEPS]

    def choose(self, step, **kw):
        if step not in AD_STEPS:
            raise ValueError(f"unknown step {step!r}")
        self.choices.setdefault(step, {}).update(kw)
        return self

    def gate_status(self, step):
        missing = [c for c in GATE_CHOICES[step]
                   if c not in self.choices.get(step, {})]
        return {"step": step, "missing_choices": missing,
                "approved": step in self.approved,
                "ready": not missing and step in self.approved}

    def approve(self, step):
        """Approve a step; refuses while gate choices are unanswered,
        and refuses out of order (sheet before scenes before edit)."""
        if step not in AD_STEPS:
            raise ValueError(f"unknown step {step!r}")
        idx = AD_STEPS.index(step)
        for earlier in AD_STEPS[:idx]:
            if earlier not in self.approved:
                raise ValueError(
                    f"approve {earlier!r} before {step!r}: plan order")
        missing = self.gate_status(step)["missing_choices"]
        if missing:
            raise ValueError(f"{step} gate unanswered: {missing}")
        self.approved.add(step)
        return self

    def can_make(self, step):
        return self.gate_status(step)["ready"]


# ------------------------------------------------------- reference sheet

SHEET_VIEWS = ("front", "side", "high-angle")
SHEET_BACKGROUND = "plain light gray background, soft light"


@dataclass
class ReferenceSheet:
    """Same subject three ways on a plain background, so scenes take
    only the subject from the sheet. `identity` is the detailed
    description (braided rim, looped handles...) repeated verbatim in
    every scene prompt — the consistency anchor. Leave a detail out
    of the identity and that detail is what changes between scenes."""
    subject: str
    identity: str
    source_photos: list = field(default_factory=list)
    views: tuple = SHEET_VIEWS
    background: str = SHEET_BACKGROUND

    def prompt(self):
        views = ", ".join(f"from the {v}" if v != "high-angle"
                          else "from a slightly high angle"
                          for v in self.views)
        return (f"The same {self.subject} three times side by side, "
                f"{views}, on a {self.background}. {self.identity} "
                f"Identical in all three views.")

    def validate(self):
        v = []
        if not self.identity.strip():
            v.append("identity description empty: nothing anchors "
                     "consistency between scenes")
        if len(self.identity.split()) < 6:
            v.append("identity too thin: name the details that must "
                     "not change (rim, handles, material, color)")
        if tuple(self.views) != SHEET_VIEWS:
            v.append(f"views should be {SHEET_VIEWS}")
        if "plain" not in self.background:
            v.append("background must be plain so scenes take only "
                     "the subject from the sheet")
        return {"ok": not v, "violations": v}


def check_identity_anchor(prompts, identity):
    """Every scene prompt must carry the identity verbatim."""
    missing = [i for i, p in enumerate(prompts) if identity not in p]
    return {"ok": not missing, "missing_in_scenes": missing}


# ---------------------------------------------------------- scene prompts

NO_TEXT_RULE = "No text, letters, logos or captions in the video."


@dataclass
class SceneSpec:
    brief: str
    duration_s: float = 10.0
    resolution: str = "1080p"
    aspect: str = "9:16"
    audio: bool = True
    shots: int = 3                 # quick handheld shots per scene
    sound: str = ""                # diegetic sound line
    references: list = field(default_factory=list)  # sheet + extras
    look: str = "real phone footage, handheld"


def scene_prompt(scene, sheet):
    """Mid-action first frame, split into quick handheld shots, sound
    line at the end, identity verbatim, no baked-in text."""
    parts = [
        f"{sheet.identity}",
        f"Scene: {scene.brief}",
        "Starts mid-action on the first frame, already moving.",
        f"Split into {scene.shots} quick handheld shots. {scene.look}.",
        NO_TEXT_RULE,
    ]
    if scene.audio and scene.sound:
        parts.append(f"Sound: {scene.sound}")
    return " ".join(parts)


def build_scene_prompts(scenes, sheet, last_extra_reference=None):
    """All scene prompts in one go. Every scene references the sheet;
    the last (close-up) also gets an extra reference — e.g. the
    listing photo it must match."""
    out = []
    for i, sc in enumerate(scenes):
        refs = ["reference-sheet"]
        if i == len(scenes) - 1 and last_extra_reference:
            refs.append(last_extra_reference)
        out.append({"index": i, "prompt": scene_prompt(sc, sheet),
                    "references": refs, "duration_s": sc.duration_s,
                    "resolution": sc.resolution, "aspect": sc.aspect,
                    "audio": sc.audio})
    check = check_identity_anchor([o["prompt"] for o in out],
                                  sheet.identity)
    return {"scenes": out, "identity_anchor": check,
            "total_duration_s": sum(o["duration_s"] for o in out)}


# --------------------------------------------------------------- edit spec

SIMPLE_TRANSITIONS = ("cut", "fade", "dissolve", "slide", "zoom")


@dataclass
class CaptionStyle:
    words_per_cue: tuple = (2, 4)     # 2-4 words at a time
    position: str = "lower-third"
    font: str = "bold white"
    shadow: str = "soft shadow"
    background_box: bool = False      # donor fix: boxes off
    scale: float = 1.0

    def as_dict(self):
        return {"words_per_cue": list(self.words_per_cue),
                "position": self.position, "font": self.font,
                "shadow": self.shadow,
                "background_box": self.background_box,
                "scale": self.scale}


@dataclass
class EditSpec:
    """The edit brief, written like instructions to a human editor."""
    scene_order: list                  # scene indexes in play order
    scene_durations: list              # seconds, aligned to order
    hook_text: str = ""
    hook_s: float = 2.5                # hook over first 2.5s
    cta_text: str = ""
    cta_s: float = 3.0                 # CTA over last 3s
    vo_from_s: float = 0.0             # VO runs from the first second
    vo_gain_db: float = 0.0
    music_gain_db: float = -18.0       # music under everything
    scene_audio_gain_db: float = -12.0  # scene sound under VO too
    music_fade_out_s: float = 1.5
    transitions: tuple = ("cut",)      # simple social ones only
    captions: CaptionStyle = field(default_factory=CaptionStyle)

    @property
    def total_s(self):
        return sum(self.scene_durations)

    def timeline(self):
        t, cuts = 0.0, []
        for idx, dur in zip(self.scene_order, self.scene_durations):
            cuts.append({"scene": idx, "start_s": t, "end_s": t + dur})
            t += dur
        return {"scenes": cuts, "total_s": t,
                "hook": {"text": self.hook_text, "start_s": 0.0,
                         "end_s": min(self.hook_s, t)},
                "cta": {"text": self.cta_text,
                        "start_s": max(0.0, t - self.cta_s), "end_s": t},
                "vo": {"start_s": self.vo_from_s, "end_s": t,
                       "gain_db": self.vo_gain_db},
                "music": {"start_s": 0.0, "end_s": t,
                          "gain_db": self.music_gain_db,
                          "fade_out_s": self.music_fade_out_s,
                          "fade_start_s": max(
                              0.0, t - self.music_fade_out_s)},
                "scene_audio_gain_db": self.scene_audio_gain_db}

    def validate(self):
        v = []
        if len(self.scene_order) != len(self.scene_durations):
            v.append("scene_order/durations length mismatch")
        if self.vo_from_s != 0.0:
            v.append("VO should run from the first second")
        if self.music_gain_db >= self.vo_gain_db:
            v.append("music must sit under the voiceover")
        if self.scene_audio_gain_db >= self.vo_gain_db:
            v.append("scene audio must sit under the voiceover")
        bad = [t for t in self.transitions
               if t not in SIMPLE_TRANSITIONS]
        if bad:
            v.append(f"flashy transitions distract from the product: "
                     f"{bad}; keep to {SIMPLE_TRANSITIONS}")
        if self.captions.background_box:
            v.append("caption background boxes on: donor fix turns "
                     "them off")
        lo, hi = self.captions.words_per_cue
        if not (1 <= lo <= hi <= 4):
            v.append("captions 2-4 words at a time for phone reading")
        return {"ok": not v, "violations": v}


# ---------------------------------------------------------- caption fixes

def caption_fix(style, cues, scale_up=1.2, flicker_gap_ms=120):
    """The donor's fix pass: background boxes off, captions ~20%
    bigger, flicker gaps between cues merged/extended. Cues are
    dicts {start_ms, end_ms, text}. A gap shorter than
    `flicker_gap_ms` reads as flicker: extend the earlier cue to
    meet the next (or merge when text is identical)."""
    new_style = CaptionStyle(
        words_per_cue=style.words_per_cue, position=style.position,
        font=style.font, shadow=style.shadow, background_box=False,
        scale=round(style.scale * scale_up, 4))
    fixed, merged = [], 0
    for cue in sorted(cues, key=lambda c: c["start_ms"]):
        cue = dict(cue)
        if fixed:
            gap = cue["start_ms"] - fixed[-1]["end_ms"]
            if 0 <= gap < flicker_gap_ms:
                if cue["text"] == fixed[-1]["text"]:
                    fixed[-1]["end_ms"] = cue["end_ms"]
                    merged += 1
                    continue
                fixed[-1]["end_ms"] = cue["start_ms"]  # extend, no gap
                merged += 1
        fixed.append(cue)
    return {"style": new_style, "cues": fixed,
            "gaps_closed": merged}


# ------------------------------------------------------- editable draft

DRAFT_TRACKS = ("scenes", "vo", "music", "captions", "hook", "cta")


@dataclass
class Draft:
    """Everything on its own track, so anything the planner made can
    still be changed by hand. Text lives here, never baked into the
    generated scenes."""
    tracks: dict = field(default_factory=dict)  # track -> [items]

    def add(self, track, item):
        if track not in DRAFT_TRACKS:
            raise ValueError(f"unknown track {track!r}; "
                             f"tracks are {DRAFT_TRACKS}")
        self.tracks.setdefault(track, []).append(item)
        return self

    def validate(self):
        v = [f"track {t!r} empty" for t in DRAFT_TRACKS
             if not self.tracks.get(t)]
        return {"ok": not v, "violations": v,
                "tracks": {t: len(self.tracks.get(t, []))
                           for t in DRAFT_TRACKS}}


def fix_route(change):
    """Hand-fix vs message-fix: a spatial drag (move hook to top
    third) is quicker by hand than described; a style-wide change
    (all captions) goes back through the planner."""
    spatial = ("move", "drag", "position", "nudge", "top third",
               "bottom third", "left", "right", "crop")
    global_ = ("all captions", "every", "style", "font", "bigger",
               "smaller", "color", "boxes", "flicker", "gap")
    c = change.lower()
    if any(g in c for g in global_):
        return {"route": "message",
                "why": "style-wide: planner applies it everywhere"}
    if any(s in c for s in spatial):
        return {"route": "hand",
                "why": "spatial: quicker to drag than to describe"}
    return {"route": "message", "why": "default: describe it"}


# ------------------------------------------------------------ style skill

def save_style_skill(name, style, fixes=()):
    """Save the fixed caption style as a reusable skill record: next
    video asks for it by name and skips re-explaining."""
    return {"skill": name, "kind": "caption-style",
            "style": style.as_dict(), "fixes_applied": list(fixes),
            "invoke": f"use my {name} caption style"}


def load_style_skill(record):
    s = record["style"]
    return CaptionStyle(words_per_cue=tuple(s["words_per_cue"]),
                        position=s["position"], font=s["font"],
                        shadow=s["shadow"],
                        background_box=s["background_box"],
                        scale=s["scale"])
