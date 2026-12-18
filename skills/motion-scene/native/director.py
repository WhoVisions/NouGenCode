"""Director invariants (Learn Claude Video Editing donor, XdKJxgvN-yI):
the editing room, stop-and-wait phase gates, measured style notes,
storyboard rules, note-fix targeting, music-drop alignment, QA
checklist, cast consistency, offers table. Pure data / state machines;
transcription, rendering, image generation are surfaces."""
from dataclasses import dataclass, field
import statistics

# ---------- 1. edit room ----------
ROOM_FOLDERS = ("input", "reference", "assets", "output")

@dataclass
class EditRoom:
    """Folder contract: input (raw + reference look), reference,
    assets, output (starts empty; finished video lands there)."""
    root: str = "edit-room"
    folders: tuple = ROOM_FOLDERS
    contents: dict = field(default_factory=dict)  # folder -> [names]

    def paths(self):
        return {f: f"{self.root}/{f}" for f in self.folders}

    def validate(self):
        """Violations as data. Output non-empty at start is a warning
        (stale render risk), missing input/reference is a violation."""
        v, w = [], []
        for f in ROOM_FOLDERS:
            if f not in self.folders:
                v.append(f"missing folder: {f}")
        if not self.contents.get("input"):
            v.append("input empty: no raw recording")
        if not self.contents.get("reference"):
            v.append("reference empty: no look to match")
        if self.contents.get("output"):
            w.append("output not empty at start: stale render risk")
        return {"ok": not v, "violations": v, "warnings": w,
                "paths": self.paths()}

# ---------- 2. phase workflow with stop-and-wait gates ----------
PHASES = ("transcript", "style-measure", "looks", "storyboard",
          "notes", "approved", "build", "qa", "deliver", "skill-save")
# gates: phase -> questions the director answers before advancing
GATE_QUESTIONS = {
    "transcript": ["transcript heard right?"],
    "looks": ["which of the 3 looks?"],
    "storyboard": ["captions on?", "frame rate?", "music source?"],
    "notes": ["storyboard approved?"],
    "build": ["which music track?"],
    "qa": ["ship it?"],
}

class Director:
    """Stop-and-wait state machine. Build is refused until the
    storyboard is approved; nothing ships before QA passes."""
    def __init__(self):
        self.phase = PHASES[0]
        self.history = [self.phase]
        self.answers = {}
        self.storyboard_approved = False
        self.qa_passed = False

    def questions(self):
        return list(GATE_QUESTIONS.get(self.phase, []))

    def answer(self, question, value):
        self.answers[question] = value
        if question == "storyboard approved?" and value:
            self.storyboard_approved = True
        return self

    def advance(self, to=None):
        i = PHASES.index(self.phase)
        nxt = to or (PHASES[i + 1] if i + 1 < len(PHASES) else None)
        if nxt is None:
            raise ValueError("already at final phase")
        if nxt not in PHASES:
            raise ValueError(f"unknown phase {nxt}")
        if PHASES.index(nxt) != i + 1:
            raise ValueError(f"no skipping: {self.phase} -> {nxt}")
        if nxt == "approved" and not self.storyboard_approved:
            raise ValueError("gate: storyboard not approved")
        if nxt == "build" and not self.storyboard_approved:
            raise ValueError("gate: build refused before storyboard approved")
        if nxt == "deliver" and not self.qa_passed:
            raise ValueError("gate: deliver refused before QA passes")
        self.phase = nxt
        self.history.append(nxt)
        return self.phase

    def approve_storyboard(self):
        self.storyboard_approved = True
        return self

    def pass_qa(self):
        self.qa_passed = True
        return self

# ---------- 3. style notes: measure, don't vibe ----------
@dataclass
class StyleNotes:
    cuts: int = 0
    duration: float = 0.0
    cuts_per_min: float = 0.0
    mean_shot: float = 0.0
    median_shot: float = 0.0
    whip_transitions: int = 0
    palette: tuple = ()          # exact color codes read off reference
    font: str = ""
    caption_style: str = ""

def measure_style(shot_durations, transition_frames=(), fps=25,
                  palette=(), font="", caption_style=""):
    """Count every cut, time every shot. Whip = 3-6 frame transition."""
    if not shot_durations:
        raise ValueError("no shots to measure")
    if any(d <= 0 for d in shot_durations):
        raise ValueError("shot durations must be > 0")
    total = sum(shot_durations)
    whips = sum(1 for f in transition_frames if 3 <= f <= 6)
    return StyleNotes(
        cuts=len(shot_durations) - 1, duration=total,
        cuts_per_min=(len(shot_durations) - 1) / total * 60 if total else 0.0,
        mean_shot=statistics.mean(shot_durations),
        median_shot=statistics.median(shot_durations),
        whip_transitions=whips, palette=tuple(palette), font=font,
        caption_style=caption_style)

def style_check(notes, shot_durations, tolerance=0.5):
    """Frame checked against the rule book: pace within tolerance."""
    if not shot_durations:
        return {"ok": False, "violations": ["no shots"]}
    mean = statistics.mean(shot_durations)
    v = []
    if notes.mean_shot and abs(mean - notes.mean_shot) / notes.mean_shot > tolerance:
        v.append(f"pace drift: mean shot {mean:.2f}s vs style {notes.mean_shot:.2f}s")
    return {"ok": not v, "violations": v, "mean_shot": mean}

# ---------- 4. storyboard ----------
@dataclass
class Shot:
    id: str
    start: float                 # seconds
    duration: float
    visual: str = ""
    words: str = ""              # words that pop up
    transition: str = ""         # how it moves into the next
    sound: str = ""              # sound on the cut
    motion: float = 0.5          # 0..1 movement energy
    kind: str = "shot"           # shot | logo | big-hit

    @property
    def end(self):
        return self.start + self.duration

def validate_storyboard(shots, big_hit_window=(15.0, 25.0)):
    """Opening rules: first 2s must move, no logo intro, one big hit
    in picture+sound at 15-25s, every shot fully specified."""
    v = []
    if not shots:
        return {"ok": False, "violations": ["empty storyboard"]}
    ordered = sorted(shots, key=lambda s: s.start)
    opening = [s for s in ordered if s.start < 2.0]
    if not opening or max(s.motion for s in opening) < 0.3:
        v.append("first 2 seconds must move")
    if ordered[0].kind == "logo":
        v.append("no logo intro")
    lo, hi = big_hit_window
    if not any(s.kind == "big-hit" and lo <= s.start <= hi for s in ordered):
        v.append(f"no big hit between {lo:.0f}-{hi:.0f}s")
    for s in ordered:
        for f in ("visual", "words", "transition", "sound"):
            if not getattr(s, f):
                v.append(f"shot {s.id}: missing {f}")
    return {"ok": not v, "violations": v, "shots": len(ordered)}

# ---------- 5. note-fix targeting ----------
def apply_note(shots, shot_id, note, changes):
    """Fix only the named shot; others untouched. Returns
    (new_shots, reply record) — the reply lands under the note."""
    out, found = [], False
    for s in shots:
        if s.id == shot_id:
            found = True
            kw = {k: getattr(s, k) for k in
                  ("id", "start", "duration", "visual", "words",
                   "transition", "sound", "motion", "kind")}
            kw.update(changes)
            out.append(Shot(**kw))
        else:
            out.append(s)
    if not found:
        raise ValueError(f"no shot {shot_id}")
    reply = {"shot": shot_id, "note": note,
             "changed": sorted(changes), "others_untouched": len(shots) - 1}
    return out, reply

# ---------- 6. music drop alignment + ducking ----------
def align_drop(track_drop_at, big_moment_at):
    """Slide the track so the drop lands on the big moment.
    Returns start offset (negative = start track early / trim head)."""
    return {"offset": big_moment_at - track_drop_at,
            "drop_lands_at": big_moment_at}

def duck_gain(voice_db=-12.0, under_db=14.0):
    """Music well under voice: gain dB to apply to the track."""
    return {"music_db": voice_db - under_db, "duck_db": -abs(under_db)}

# ---------- 7. QA checklist ----------
def qa_check(cut_frames_checked=0, cuts=0, integrated_lufs=None,
             target_lufs=-14.0, loudness_tol=1.0, text_boxes=(),
             frame_w=1920, frame_h=1080, safe_margin=0.05,
             black_frames=0, voice_words=(), final_words=()):
    """Self-check before delivery: frame on every cut, loudness,
    safe margins (phone crop), black frames, re-transcript word diff."""
    v = []
    if cuts and cut_frames_checked < cuts:
        v.append(f"cut frames unchecked: {cut_frames_checked}/{cuts}")
    if integrated_lufs is not None and \
            abs(integrated_lufs - target_lufs) > loudness_tol:
        v.append(f"loudness {integrated_lufs:.1f} LUFS vs target {target_lufs}")
    mx, my = frame_w * safe_margin, frame_h * safe_margin
    for i, (x, y, w, h) in enumerate(text_boxes):
        if x < mx or y < my or x + w > frame_w - mx or y + h > frame_h - my:
            v.append(f"text box {i} inside safe margin")
    if black_frames:
        v.append(f"{black_frames} black frame(s)")
    missing = []
    pool = list(final_words)
    for w in voice_words:
        lw = w.lower().strip(".,!?")
        hit = next((p for p in pool if p.lower().strip(".,!?") == lw), None)
        if hit is None:
            missing.append(w)
        else:
            pool.remove(hit)
    if missing:
        v.append(f"missing words in final: {missing}")
    return {"ok": not v, "violations": v, "missing_words": missing}

# ---------- 8. character consistency ----------
@dataclass
class CastMember:
    name: str
    description: str             # prompt that made the reference sheet
    reference: str = ""          # reference sheet id/path
    style: str = ""

class Cast:
    """Reference sheets are the secret: every scene drawn from them,
    characters never change. Remake touches one scene only."""
    def __init__(self, members=(), set_reference="", style=""):
        self.members = {m.name: m for m in members}
        self.set_reference = set_reference
        self.style = style
        self.scenes = {}         # scene_id -> prompt

    def add(self, member):
        self.members[member.name] = member
        return self

    def scene_prompt(self, scene_id, action, cast_names=None):
        names = cast_names or list(self.members)
        parts = [self.style] if self.style else []
        for n in names:
            m = self.members[n]
            parts.append(f"{m.name} ({m.description}) ref:{m.reference}")
        if self.set_reference:
            parts.append(f"set ref:{self.set_reference}")
        parts.append(action)
        prompt = "; ".join(p for p in parts if p)
        self.scenes[scene_id] = prompt
        return prompt

    def remake_scene(self, scene_id, action, cast_names=None):
        if scene_id not in self.scenes:
            raise ValueError(f"no scene {scene_id}")
        before = dict(self.scenes)
        prompt = self.scene_prompt(scene_id, action, cast_names)
        untouched = [k for k in before if k != scene_id
                     and before[k] == self.scenes[k]]
        return {"scene": scene_id, "prompt": prompt,
                "untouched": untouched}

# ---------- 9. offers / pricing (donor figures, labeled) ----------
OFFERS_SOURCE = "Learn Claude Video Editing donor video figures (2026), unverified"
OFFERS = {
    "short-form-edit": {"low": 60, "high": 120, "unit": "per video"},
    "brand-ad": {"low": 470, "high": 470, "unit": "per ad"},
    "animated-short": {"low": 200, "high": 200, "unit": "per short"},
    "skill-build": {"low": 350, "high": 350, "unit": "per skill"},
}
HOURLY_LADDER = {"beginner": 30, "mid": 40, "senior": 100}  # USD/hr, donor

def quote(offer, count=1):
    if offer not in OFFERS:
        raise ValueError(f"unknown offer {offer}")
    o = OFFERS[offer]
    return {"offer": offer, "count": count,
            "low": o["low"] * count, "high": o["high"] * count,
            "unit": o["unit"], "source": OFFERS_SOURCE}
