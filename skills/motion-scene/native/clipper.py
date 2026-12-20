"""Native web-clipping pipeline (Dave order 2026-12-19 21:12 EST:
"instead of using generations reverse engineer clipping videos from
the web"). Companion to overlay.py (hero overlay, Dave 21:11 EST;
21:10: pulsating a picture is not motion).

Invariants reversed from reference clips, footage only from
rights-labeled sources: shot per spoken beat matched to the words,
licensed/owned/public-domain footage only (YouTube/Twitch and any
unlicensed web video are reference-only, never reused), cover-crop
9:16, slow-mo stretch or ping-pong loop never freeze/pulse a still,
hard cuts on beats (~3s pattern-interrupt rhythm), hero overlay
compositor on top, frame-diff motion gate, contact-sheet self-watch
before delivery, provenance credit always, ESTIMATED lock on money
claims. Dependency-free, deterministic: validation + gate logic +
ffmpeg filter strings as pure functions (no wall-clock).
"""
from dataclasses import dataclass, field

CANVAS = (1080, 1920); FPS = 30
# rights labels allowed for footage USED; anything else is reference-only
FOOTAGE_RIGHTS = ("licensed", "owned", "public_domain")
REFERENCE_ONLY = ("reference_only", "unlicensed")
FILLS = ("native", "slowmo", "pingpong")   # freeze/still rejected
MAX_STRETCH = 2.0        # slow-mo cap; beyond this, ping-pong or re-cut
MAX_SHOT_S = 13.0        # delivered shots ran 6-12.9s, all moving
PATTERN_INTERRUPT_S = 3.0
# measured 2026-12-19, center-band mean abs frame-diff, 13 samples:
# old pulse heroes avg 22.5/11.5/10.1; real motion 34.3/33.5/27.9,
# every interval >9, shot cuts spike 63-84.
GATE_MIN_AVG = 25.0
GATE_MIN_INTERVAL = 9.0
GATE_MIN_INTERVALS = 12  # 13 samples -> 12 intervals


@dataclass
class Shot:
    beat: str                 # spoken beat this shot covers
    source: str               # local file / clip id
    rights: str = ""          # required: licensed|owned|public_domain
    source_url: str = ""
    credit: str = ""
    duration_s: float = 0.0   # screen time
    take_s: float = 0.0       # source seconds taken (0 = duration_s)
    start_s: float = 0.0
    kind: str = "video"       # video | still (still fails)
    fill: str = "native"      # native | slowmo | pingpong (freeze fails)

    @property
    def stretch(self):
        take = self.take_s or self.duration_s
        return self.duration_s / take if take else 0.0


@dataclass
class ClipPlan:
    script: str
    shots: list = field(default_factory=list)
    credit: str = ""                  # provenance line, always on screen
    sub: str = ""                     # overlay sub (money claims here)
    script_duration_s: float = 0.0    # spoken duration to cover
    estimated_lock: bool = False      # money claim: ESTIMATED required

    def validate(self):
        errs = []
        if not self.script.split():
            errs.append("script required (shot per spoken beat)")
        if not self.shots:
            errs.append("shot list required")
        if not self.credit:
            errs.append("provenance credit required")
        if self.estimated_lock and "ESTIMATED" not in self.sub:
            errs.append("estimated_lock requires ESTIMATED in sub")
        for i, s in enumerate(self.shots):
            tag = f"shot[{i}] {s.source or '?'}"
            if not s.beat.strip():
                errs.append(f"{tag}: beat required (match subject to words)")
            if s.kind != "video":
                errs.append(f"{tag}: still plate fails motion gate "
                            "(Dave 21:10: pulsating a picture is not motion)")
            if s.fill not in FILLS:
                errs.append(f"{tag}: fill {s.fill!r} rejected; "
                            "slow-mo or ping-pong, never freeze")
            if s.rights in REFERENCE_ONLY:
                errs.append(f"{tag}: {s.rights} footage must not be used; "
                            "reference-only (reverse invariants, not footage)")
            elif s.rights not in FOOTAGE_RIGHTS:
                errs.append(f"{tag}: rights label required "
                            f"({'|'.join(FOOTAGE_RIGHTS)}), got {s.rights!r}")
            if s.rights == "licensed" and not s.source_url:
                errs.append(f"{tag}: licensed shot needs source_url provenance")
            if s.duration_s <= 0:
                errs.append(f"{tag}: duration_s must be > 0")
            if s.duration_s > MAX_SHOT_S:
                errs.append(f"{tag}: {s.duration_s}s exceeds {MAX_SHOT_S}s "
                            "shot cap; cut on a beat (~3s pattern interrupt)")
            if s.fill == "slowmo" and s.stretch > MAX_STRETCH:
                errs.append(f"{tag}: slow-mo stretch {s.stretch:.2f}x exceeds "
                            f"{MAX_STRETCH}x; ping-pong or take more source")
            if s.fill == "slowmo" and s.stretch <= 1.0:
                errs.append(f"{tag}: slowmo fill needs take_s < duration_s")
        if self.script_duration_s > 0 and self.shots:
            total = sum(s.duration_s for s in self.shots)
            if abs(total - self.script_duration_s) > 0.5:
                errs.append(f"beat coverage: shots total {total:.1f}s vs "
                            f"script {self.script_duration_s:.1f}s")
        return errs

    def cut_points(self):
        """Deterministic hard-cut times (beat boundaries)."""
        cuts, t = [], 0.0
        for s in self.shots[:-1]:
            t += s.duration_s
            cuts.append(round(t, 3))
        return cuts

    def contact_sheet_times(self):
        """Start/mid/end self-watch frames per clip (vision gate)."""
        total = sum(s.duration_s for s in self.shots)
        if total <= 0:
            return []
        return [round(min(1.0, total / 2), 3), round(total / 2, 3),
                round(max(total - 1.5, total / 2), 3)]


def frame_diff_gate(diffs):
    """Motion gate over center-band mean abs frame-diffs (13 samples).
    Returns (passed, reasons). Separates measured pulse heroes
    (avg <=22.5) from real motion (avg >=27.9, every interval >9)."""
    reasons = []
    if len(diffs) < GATE_MIN_INTERVALS:
        reasons.append(f"need >={GATE_MIN_INTERVALS} intervals "
                       f"(13 samples), got {len(diffs)}")
    if diffs:
        avg = sum(diffs) / len(diffs)
        if avg < GATE_MIN_AVG:
            reasons.append(f"avg frame-diff {avg:.1f} < {GATE_MIN_AVG} "
                           "(still/pulse range: old heroes 22.5/11.5/10.1)")
        low = [round(d, 1) for d in diffs if d <= GATE_MIN_INTERVAL]
        if low:
            reasons.append(f"frozen/pulse-only intervals {low} "
                           f"(every interval must be >{GATE_MIN_INTERVAL})")
    return (not reasons, reasons)


def cover_crop():
    w, h = CANVAS
    return (f"scale={w}:{h}:force_original_aspect_ratio=increase,"
            f"crop={w}:{h},fps={FPS},eq=saturation=1.12:contrast=1.05")


def segment_filter(shot):
    """Deterministic ffmpeg filter_complex for one shot segment."""
    if shot.fill == "pingpong":
        return (f"[0:v]{cover_crop()},split[a][b];[b]reverse[r];"
                f"[a][r]concat=n=2:v=1:a=0,trim=0:{shot.duration_s},"
                "setpts=PTS-STARTPTS[v]")
    take = shot.take_s or shot.duration_s
    return (f"[0:v]trim={shot.start_s}:{shot.start_s + take},"
            f"setpts={shot.stretch:.3f}*(PTS-STARTPTS),{cover_crop()}[v]")
