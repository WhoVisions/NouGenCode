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
import math
import re
from dataclasses import dataclass, field
from urllib.parse import urlsplit

from overlay import is_earnings_claim

CANVAS = (1080, 1920); FPS = 30
# rights labels allowed for footage USED; anything else is reference-only
FOOTAGE_RIGHTS = ("licensed", "owned", "public_domain")
REFERENCE_ONLY = ("reference_only", "unlicensed")
# footage from these is reference-only whatever the label says
REFERENCE_HOSTS = ("youtube.com", "youtu.be", "youtube-nocookie.com",
                   "googlevideo.com", "twitch.tv", "ttvnw.net")
FILLS = ("native", "slowmo", "pingpong")   # freeze/still rejected
MAX_STRETCH = 2.0        # slow-mo cap; beyond this, ping-pong or re-cut
MAX_SHOT_S = 13.0        # delivered shots ran 6-12.9s, all moving
MAX_LOOP_FRAMES = 32767  # ffmpeg's own limit for the loop filter's size
PATTERN_INTERRUPT_S = 3.0
# measured 2026-12-19, center-band mean abs frame-diff, 13 samples:
# old pulse heroes avg 22.5/11.5/10.1; real motion 34.3/33.5/27.9,
# every interval >9, shot cuts spike 63-84.
GATE_MIN_AVG = 25.0
GATE_MIN_INTERVAL = 9.0
GATE_MIN_INTERVALS = 12  # 13 samples -> 12 intervals


def source_host(url):
    """Host of a usable http(s) source link, else ""."""
    try:
        parts = urlsplit(url)
        host = (parts.hostname or "").rstrip(".")
    except ValueError:
        return ""
    # Browsers read a backslash as "/" and drop tabs and newlines, so a link holding one
    # can open another host than the one read here.
    ok = (parts.scheme in ("http", "https") and "." in host
          and not re.search(r"[\\\s]", url))
    return host if ok else ""


@dataclass
class Shot:
    beat: str                 # spoken beat this shot covers
    source: str               # local file / clip id
    rights: str = ""          # required: licensed|owned|public_domain
    source_url: str = ""      # http(s); optional only for owned footage
    credit: str = ""          # empty = the plan's credit line covers it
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
        if not self.credit.strip():
            errs.append("provenance credit required")
        if "ESTIMATED" not in self.sub:
            if self.estimated_lock:
                errs.append("estimated_lock requires ESTIMATED in sub")
            elif is_earnings_claim(f"{self.script} {self.sub}"):
                errs.append("earnings claim requires ESTIMATED in sub")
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
            host = source_host(s.source_url)
            if s.source_url and not host:
                errs.append(f"{tag}: source_url must be an http(s) link")
            elif not host and s.rights in ("licensed", "public_domain"):
                errs.append(f"{tag}: {s.rights} shot needs source_url provenance")
            if s.rights != "owned" and any(
                    host == h or host.endswith("." + h) for h in REFERENCE_HOSTS):
                errs.append(f"{tag}: {host} footage is reference-only")
            if not all(map(math.isfinite, (s.duration_s, s.take_s, s.start_s))):
                errs.append(f"{tag}: times must be finite numbers")
                continue
            if s.take_s < 0 or s.start_s < 0:
                errs.append(f"{tag}: take_s and start_s must be >= 0")
                continue
            if s.duration_s <= 0:
                errs.append(f"{tag}: duration_s must be > 0")
            if s.duration_s > MAX_SHOT_S:
                errs.append(f"{tag}: {s.duration_s}s exceeds {MAX_SHOT_S}s "
                            "shot cap; cut on a beat (~3s pattern interrupt)")
            if s.fill == "slowmo" and s.stretch > MAX_STRETCH:
                errs.append(f"{tag}: slow-mo stretch {s.stretch:.2f}x exceeds "
                            f"{MAX_STRETCH}x; ping-pong or take more source")
            if s.fill == "native" and s.stretch > 1.01:
                errs.append(f"{tag}: native fill cannot stretch {s.stretch:.2f}x; "
                            "use slowmo or pingpong")
            if s.fill == "native" and s.stretch < 0.99:
                errs.append(f"{tag}: native fill would speed the source up to fit "
                            f"{s.take_s}s into {s.duration_s}s; take less source")
            if s.fill == "pingpong" and math.ceil(2 * s.take_s * FPS) > MAX_LOOP_FRAMES:
                errs.append(f"{tag}: pingpong take_s {s.take_s}s is longer than "
                            "ffmpeg can loop")
            if s.fill == "pingpong" and not s.take_s:
                errs.append(f"{tag}: pingpong needs take_s, the length to loop")
            if s.fill == "slowmo" and s.stretch <= 1.0:
                errs.append(f"{tag}: slowmo fill needs take_s < duration_s")
        if not math.isfinite(self.script_duration_s) or self.script_duration_s < 0:
            errs.append("script_duration_s must be a number >= 0")
        elif self.script_duration_s > 0 and self.shots:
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
    if not all(map(math.isfinite, diffs)):
        return (False, ["frame-diffs must be finite numbers"])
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
    take = shot.take_s or shot.duration_s
    if shot.fill == "pingpong":
        # there and back once, then looped until the shot is covered
        frames = max(2, math.ceil(2 * take * FPS))
        return (f"[0:v]trim={shot.start_s}:{shot.start_s + take},"
                f"setpts=PTS-STARTPTS,{cover_crop()},split[a][b];[b]reverse[r];"
                f"[a][r]concat=n=2:v=1:a=0,loop=loop=-1:size={frames}:start=0,"
                f"setpts=N/({FPS}*TB),trim=0:{shot.duration_s},"
                "setpts=PTS-STARTPTS[v]")
    return (f"[0:v]trim={shot.start_s}:{shot.start_s + take},"
            f"setpts={shot.stretch:.3f}*(PTS-STARTPTS),{cover_crop()}[v]")
