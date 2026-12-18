"""Simple-editing invariants (The Power of SIMPLE Editing donor):
shot sequences as hook, music-first cutting (BPM grid, dips),
three-chapter structure, one-click grade, capture checklist,
sound-design layer. Pure planning math; rendering is a surface."""
from dataclasses import dataclass, field
from .lut import LUT, more_warm, more_vibrant, purple_grade_lut

# ---------- 1. shot sequence ----------
@dataclass
class Clip:
    name: str
    duration: float          # seconds available
    action: str = ""         # one action per sequence
    motion: float = 0.5      # 0..1 motion energy (hook input)
    in_point: float = 0.0    # preferred start

def shot_sequence(clips, target_len=None, anchor="center"):
    """Equal-length cuts of one action, stitched flowing in motion.
    Returns dict: trims [(name,start,end)], cut_len, total, hook inputs.
    Default cut_len = shortest clip (no clip stretched)."""
    if not clips:
        raise ValueError("shot sequence needs clips")
    if anchor not in ("center", "in_point", "head", "tail"):
        raise ValueError("anchor center|in_point|head|tail")
    shortest = min(c.duration for c in clips)
    cut = shortest if target_len is None else min(target_len, shortest)
    if cut <= 0:
        raise ValueError("cut length must be > 0")
    trims = []
    for c in clips:
        slack = c.duration - cut
        if anchor == "center":
            start = slack / 2
        elif anchor == "tail":
            start = slack
        elif anchor == "in_point":
            start = min(max(c.in_point, 0.0), slack)
        else:
            start = 0.0
        trims.append((c.name, round(start, 6), round(start + cut, 6)))
    actions = {c.action for c in clips if c.action}
    return {
        "trims": trims, "cut_len": cut, "total": cut * len(clips),
        "cuts": [round(cut * i, 6) for i in range(1, len(clips))],
        "one_action": len(actions) <= 1,
        "hook": {  # inputs, not a verdict: score is caller's taste
            "clip_count": len(clips),
            "cuts_per_second": 1.0 / cut,
            "mean_motion": sum(c.motion for c in clips) / len(clips),
            "total": cut * len(clips),
        },
    }

# ---------- 2. music-first ----------
def beat_grid(bpm, duration, offset=0.0, subdivision=1):
    """Cut points on beats. Spacing = 60/bpm/subdivision."""
    if bpm <= 0 or duration < 0 or subdivision < 1:
        raise ValueError("bpm>0, duration>=0, subdivision>=1")
    step = 60.0 / bpm / subdivision
    beats, t = [], offset
    while t <= duration + 1e-9:
        if t >= 0:
            beats.append(round(t, 6))
        t += step
    return beats

def find_dips(energy, window=5, threshold=0.5, sample_period=1.0):
    """Natural scene-change points: local minima whose depth below the
    surrounding window mean exceeds threshold (relative 0..1).
    energy: series of levels; returns times (index*sample_period)."""
    if window < 1 or not 0 <= threshold <= 1:
        raise ValueError("window>=1, threshold in [0,1]")
    dips = []
    n = len(energy)
    for i in range(n):
        lo, hi = max(0, i - window), min(n, i + window + 1)
        neigh = [energy[j] for j in range(lo, hi) if j != i]
        if not neigh:
            continue
        mean = sum(neigh) / len(neigh)
        if mean <= 0:
            continue
        is_min = all(energy[i] <= energy[j] for j in range(lo, hi))
        depth = (mean - energy[i]) / mean
        if is_min and depth >= threshold:
            if dips and i - dips[-1] <= window:  # keep deeper of cluster
                if energy[i] < energy[dips[-1]]:
                    dips[-1] = i
                continue
            dips.append(i)
    return [round(i * sample_period, 6) for i in dips]

def snap_cuts(cuts, points, tolerance=0.15):
    """Snap each cut to nearest beat/dip within tolerance; else keep.
    Returns [(original, snapped, moved_bool)]."""
    out = []
    for c in cuts:
        best = min(points, key=lambda p: abs(p - c), default=None)
        if best is not None and abs(best - c) <= tolerance:
            out.append((c, best, best != c))
        else:
            out.append((c, c, False))
    return out

# ---------- 3. three chapters ----------
@dataclass
class Chapter:
    title: str
    songs: list = field(default_factory=list)      # 2-3 per chapter
    sequence: list = field(default_factory=list)   # visual shot names
    weight: float = 1.0                            # runtime share

def chapter_plan(chapters, total_runtime=None):
    """Story in three chapters; each: visual sequence + 2-3 songs.
    Validates structure, allocates runtime by weight."""
    errors = []
    if len(chapters) != 3:
        errors.append(f"need 3 chapters, got {len(chapters)}")
    for ch in chapters:
        if not 2 <= len(ch.songs) <= 3:
            errors.append(f"{ch.title}: {len(ch.songs)} songs, need 2-3")
        if not ch.sequence:
            errors.append(f"{ch.title}: empty visual sequence")
        if ch.weight <= 0:
            errors.append(f"{ch.title}: weight must be > 0")
    plan = {"valid": not errors, "errors": errors, "chapters": []}
    wsum = sum(ch.weight for ch in chapters) or 1.0
    t = 0.0
    for ch in chapters:
        share = ch.weight / wsum
        runtime = None if total_runtime is None else total_runtime * share
        plan["chapters"].append({
            "title": ch.title, "songs": list(ch.songs),
            "sequence": list(ch.sequence), "share": share,
            "runtime": runtime, "start": None if runtime is None else t,
        })
        if runtime is not None:
            t += runtime
    plan["total_runtime"] = total_runtime
    plan["song_count"] = sum(len(ch.songs) for ch in chapters)
    return plan

# ---------- 4. one-click grade ----------
def _compose(*luts, size=17):
    """Bake a chain of LUTs into one cube (one click = one apply)."""
    def fn(r, g, b):
        px = (round(r*255), round(g*255), round(b*255))
        for lut in luts:
            px = lut.apply_pixel(px)
        return tuple(c/255.0 for c in px)
    return LUT.from_function(fn, size)

GRADE_PRESETS = ("cinematic", "nougen-purple", "warm-clean", "none")

def grade_preset(name="cinematic", amount=0.6, size=17):
    """One-click grade as a baked lut.LUT; apply with intensity."""
    if name == "none":
        return LUT.identity(size)
    if name == "cinematic":       # warm + skin-safe punch
        lut = _compose(more_warm(amount, size),
                       more_vibrant(amount, size), size=size)
    elif name == "nougen-purple":  # house purple + warm kiss
        lut = _compose(purple_grade_lut(0.35, size),
                       more_warm(amount * 0.5, size), size=size)
    elif name == "warm-clean":
        lut = more_warm(amount, size)
    else:
        raise ValueError(f"preset in {GRADE_PRESETS}")
    lut.title = f"grade:{name}"
    return lut

# ---------- 5. capture checklist ----------
CAPTURE_ITEMS = {  # flag -> weight; light is information
    "light": 3, "practicals": 2, "color_objects": 2,
    "framing": 2, "music_first": 1,
}
def capture_checklist(flags):
    """Readiness from capture flags -> score 0..1 + what's missing."""
    total = sum(CAPTURE_ITEMS.values())
    got = sum(w for k, w in CAPTURE_ITEMS.items() if flags.get(k))
    missing = [k for k in CAPTURE_ITEMS if not flags.get(k)]
    return {"score": got / total, "ready": not missing,
            "missing": missing,
            "next": missing[0] if missing else None}

# ---------- 6. sound design layer ----------
SOUND_KINDS = ("whoosh", "riser", "impact", "ambience", "foley")
def sound_layer(cuts, total=None, chapter_starts=()):
    """SFX placement: whoosh on each cut, impact at chapter starts,
    riser into each chapter start, ambience bed under all."""
    events = []
    starts = set(round(s, 6) for s in chapter_starts)
    for c in cuts:
        events.append({"kind": "whoosh", "at": c, "lead": 0.12})
    for s in sorted(starts):
        if s > 0:
            events.append({"kind": "riser", "at": s, "lead": 1.5})
        events.append({"kind": "impact", "at": s, "lead": 0.0})
    if total:
        events.append({"kind": "ambience", "at": 0.0, "until": total})
    return sorted(events, key=lambda e: (e["at"] - e.get("lead", 0), e["kind"]))
