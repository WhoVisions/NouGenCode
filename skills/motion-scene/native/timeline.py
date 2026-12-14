"""Timeline editing invariants, reversed native.

Donor: Etubers Video Editing Full Course (ASR-garbled transcript;
legible structure: intro/basic/elements/transitions/advanced design/
export/final project; fps, aspect ratios, formats, keyframes, speed,
mirror, overlay blend, mask, background remove, subtitles, HSL
grade, voiceover). Subtitles/background-remove live in captions.py /
segment.py; this module owns the timeline core: clips, keyframes,
speed ramps, reframe, blend modes, masks, HSL, export presets.
Pure math / deterministic state; rendering is a surface.
"""
import colorsys
import math
from dataclasses import dataclass, replace

from .easing import ease as _ease_token
from .encode import EncodeProfile

# ---------------------------------------------------------------- clips

@dataclass
class Clip:
    """One clip on a track. Times in seconds.
    start: timeline position. duration: timeline length.
    source_in: in-point in source media. speed: playback rate
    (2.0 = twice as fast, consumes 2x source per timeline second)."""
    name: str = "clip"
    start: float = 0.0
    duration: float = 1.0
    source_in: float = 0.0
    speed: float = 1.0

    def __post_init__(self):
        if self.duration <= 0:
            raise ValueError("clip duration must be positive")
        if self.speed <= 0:
            raise ValueError("clip speed must be positive")
        if self.start < 0 or self.source_in < 0:
            raise ValueError("clip start/source_in must be >= 0")

    @property
    def end(self):
        return self.start + self.duration

    @property
    def source_out(self):
        return self.source_in + self.duration * self.speed

    def source_time_at(self, t):
        """Source-media time shown at timeline time t (None outside)."""
        if t < self.start or t >= self.end:
            return None
        return self.source_in + (t - self.start) * self.speed

    def split(self, t):
        """Split at timeline time t -> (left, right)."""
        if not (self.start < t < self.end):
            raise ValueError("split point must be inside the clip")
        left = replace(self, duration=t - self.start)
        right = replace(self, start=t, duration=self.end - t,
                        source_in=self.source_in + (t - self.start) * self.speed)
        return left, right

    def trim(self, head=0.0, tail=0.0):
        """Trim head/tail seconds (timeline). Head trim advances
        start and source_in; tail trim shortens duration."""
        if head < 0 or tail < 0 or head + tail >= self.duration:
            raise ValueError("trim must leave positive duration")
        return replace(self, start=self.start + head,
                       duration=self.duration - head - tail,
                       source_in=self.source_in + head * self.speed)

    def with_speed(self, speed, keep="duration"):
        """Change speed. keep='duration': same timeline length,
        more/less source consumed. keep='source': same source span,
        timeline duration rescales."""
        if speed <= 0:
            raise ValueError("speed must be positive")
        if keep == "duration":
            return replace(self, speed=speed)
        if keep == "source":
            span = self.duration * self.speed
            return replace(self, speed=speed, duration=span / speed)
        raise ValueError("keep must be 'duration' or 'source'")


class Timeline:
    """Tracks of clips. Track 0 is the base; higher tracks overlay.
    All operations return new clip lists / mutate the track in place
    and return what changed, editor-style."""
    def __init__(self, tracks=None):
        self.tracks = [list(t) for t in (tracks or [[]])]

    def add_track(self):
        self.tracks.append([])
        return len(self.tracks) - 1

    def add(self, clip, track=0):
        self.tracks[track].append(clip)
        self.tracks[track].sort(key=lambda c: c.start)
        return clip

    @property
    def duration(self):
        ends = [c.end for t in self.tracks for c in t]
        return max(ends) if ends else 0.0

    def clip_at(self, t, track=0):
        for c in self.tracks[track]:
            if c.start <= t < c.end:
                return c
        return None

    def overlaps(self, track=0):
        """Pairs of clips overlapping on a track (editor error state)."""
        cs = sorted(self.tracks[track], key=lambda c: c.start)
        return [(a, b) for a, b in zip(cs, cs[1:]) if b.start < a.end]

    def split_at(self, t, track=0):
        """Split whichever clip spans t. Returns (left, right) or None."""
        for i, c in enumerate(self.tracks[track]):
            if c.start < t < c.end:
                left, right = c.split(t)
                self.tracks[track][i:i + 1] = [left, right]
                return left, right
        return None

    def ripple_delete(self, clip, track=0):
        """Remove clip and shift everything after it left by its
        duration, closing the gap. Returns seconds shifted."""
        tr = self.tracks[track]
        if clip not in tr:
            raise ValueError("clip not on track")
        tr.remove(clip)
        for i, c in enumerate(tr):
            if c.start >= clip.end:
                tr[i] = replace(c, start=c.start - clip.duration)
        tr.sort(key=lambda c: c.start)
        return clip.duration

    def gaps(self, track=0):
        """(start, end) empty spans between clips on a track."""
        cs = sorted(self.tracks[track], key=lambda c: c.start)
        return [(a.end, b.start) for a, b in zip(cs, cs[1:])
                if b.start > a.end]

# ------------------------------------------------------------ keyframes

PROPERTIES = ("x", "y", "scale", "opacity", "rotation")
_INTERP = ("linear", "ease-out-expo", "ease-out-cubic", "back-out",
           "spring", "hold")

@dataclass
class Keyframe:
    time: float
    value: float
    interp: str = "linear"   # interpolation INTO the next keyframe

    def __post_init__(self):
        if self.interp not in _INTERP:
            raise ValueError(f"unknown interpolation {self.interp!r}")


class KeyframeTrack:
    """One animated property. value_at(t) interpolates between
    keyframes; outside the range it holds the end values."""
    def __init__(self, property="opacity", keyframes=None):
        if property not in PROPERTIES:
            raise ValueError(f"unknown property {property!r}")
        self.property = property
        self.keyframes = sorted(keyframes or [], key=lambda k: k.time)

    def add(self, time, value, interp="linear"):
        kf = Keyframe(time, value, interp)
        self.keyframes = [k for k in self.keyframes if k.time != time]
        self.keyframes.append(kf)
        self.keyframes.sort(key=lambda k: k.time)
        return kf

    def value_at(self, t):
        ks = self.keyframes
        if not ks:
            raise ValueError("no keyframes")
        if t <= ks[0].time:
            return ks[0].value
        if t >= ks[-1].time:
            return ks[-1].value
        for a, b in zip(ks, ks[1:]):
            if a.time <= t < b.time:
                if a.interp == "hold":
                    return a.value
                u = (t - a.time) / (b.time - a.time)
                if a.interp != "linear":
                    u = _ease_token(a.interp, u)
                return a.value + (b.value - a.value) * u
        return ks[-1].value  # unreachable


class Transform:
    """Animated clip transform: one KeyframeTrack per property,
    defaults x=0 y=0 scale=1 opacity=1 rotation=0."""
    DEFAULTS = {"x": 0.0, "y": 0.0, "scale": 1.0, "opacity": 1.0,
                "rotation": 0.0}

    def __init__(self):
        self.tracks = {}

    def key(self, property, time, value, interp="linear"):
        tr = self.tracks.setdefault(property, KeyframeTrack(property))
        return tr.add(time, value, interp)

    def state_at(self, t):
        return {p: (self.tracks[p].value_at(t) if p in self.tracks
                    else d)
                for p, d in self.DEFAULTS.items()}

# ------------------------------------------------------------ speed ramp

class SpeedRamp:
    """Speed as a function of timeline time, from (time, speed)
    control points, linearly interpolated. source_time_at(t) is the
    integral of speed from 0..t (trapezoid over control segments,
    exact for piecewise-linear speed)."""
    def __init__(self, points):
        if not points:
            raise ValueError("speed ramp needs points")
        pts = sorted(points)
        if any(s <= 0 for _, s in pts):
            raise ValueError("ramp speeds must be positive")
        self.points = pts

    def speed_at(self, t):
        pts = self.points
        if t <= pts[0][0]:
            return pts[0][1]
        if t >= pts[-1][0]:
            return pts[-1][1]
        for (t0, s0), (t1, s1) in zip(pts, pts[1:]):
            if t0 <= t < t1:
                return s0 + (s1 - s0) * (t - t0) / (t1 - t0)
        return pts[-1][1]

    def source_time_at(self, t):
        """Integral of speed 0..t. Before the first point speed is
        held at the first value; after the last, at the last."""
        if t <= 0:
            return 0.0
        cuts = [0.0] + [p[0] for p in self.points if 0 < p[0] < t] + [t]
        total = 0.0
        for a, b in zip(cuts, cuts[1:]):
            total += (self.speed_at(a) + self.speed_at(b)) / 2 * (b - a)
        return total

    def timeline_duration(self, source_span):
        """Timeline seconds needed to play source_span seconds of
        media through this ramp (bisection on the integral)."""
        if source_span <= 0:
            return 0.0
        lo, hi = 0.0, max(1.0, self.points[-1][0])
        while self.source_time_at(hi) < source_span:
            hi *= 2
        for _ in range(60):
            mid = (lo + hi) / 2
            if self.source_time_at(mid) < source_span:
                lo = mid
            else:
                hi = mid
        return (lo + hi) / 2

# --------------------------------------------------------------- reframe

ASPECTS = {"16:9": 16 / 9, "9:16": 9 / 16, "4:3": 4 / 3, "1:1": 1.0,
           "4:5": 4 / 5, "21:9": 21 / 9}

def reframe(width, height, target, focal=(0.5, 0.5)):
    """Crop rect (x, y, w, h) reframing width x height to target
    aspect ('9:16' or a float w/h), centered on focal point
    (fx, fy in 0..1), clamped inside the frame. Largest such crop."""
    ar = ASPECTS[target] if isinstance(target, str) else float(target)
    if ar <= 0 or width <= 0 or height <= 0:
        raise ValueError("bad frame/aspect")
    if width / height > ar:            # too wide: crop width
        w, h = height * ar, float(height)
    else:                              # too tall: crop height
        w, h = float(width), width / ar
    fx, fy = focal
    x = min(max(fx * width - w / 2, 0.0), width - w)
    y = min(max(fy * height - h / 2, 0.0), height - h)
    return (x, y, w, h)

def mirror_point(x, y, width, height, horizontal=True, vertical=False):
    """Mirror invariant: reflect a point in the frame."""
    return (width - x if horizontal else x,
            height - y if vertical else y)

# ------------------------------------------------------------ blend modes

def _blend_channel(mode, base, top):
    b, t = base / 255.0, top / 255.0
    if mode == "normal":
        r = t
    elif mode == "multiply":
        r = b * t
    elif mode == "screen":
        r = 1 - (1 - b) * (1 - t)
    elif mode == "overlay":
        r = 2 * b * t if b < 0.5 else 1 - 2 * (1 - b) * (1 - t)
    elif mode == "soft-light":
        r = ((1 - 2 * t) * b * b + 2 * t * b)
    elif mode == "difference":
        r = abs(b - t)
    else:
        raise ValueError(f"unknown blend mode {mode!r}")
    return max(0, min(255, round(r * 255)))

BLEND_MODES = ("normal", "multiply", "screen", "overlay",
               "soft-light", "difference")

def blend_pixel(mode, base, top, opacity=1.0):
    """Blend top RGBA over base RGBA. Top alpha x opacity weights
    the blended result against base; output alpha is base alpha."""
    a = (top[3] / 255.0) * opacity
    out = []
    for i in range(3):
        blended = _blend_channel(mode, base[i], top[i])
        out.append(round(base[i] * (1 - a) + blended * a))
    return tuple(out) + (base[3],)

def blend_image(mode, base_img, top_img, opacity=1.0):
    return [[blend_pixel(mode, b, t, opacity)
             for b, t in zip(brow, trow)]
            for brow, trow in zip(base_img, top_img)]

# ------------------------------------------------------------------ masks

def mask_alpha(shape, width, height, rect=None, feather=0.0,
               invert=False):
    """Alpha grid (rows of floats 0..1) for a rect or ellipse mask.
    rect=(x,y,w,h) in pixels; default full frame. feather>0 softens
    the edge over that many pixels (signed-distance falloff)."""
    if shape not in ("rect", "ellipse", "circle"):
        raise ValueError(f"unknown mask shape {shape!r}")
    x0, y0, w, h = rect or (0, 0, width, height)
    cx, cy = x0 + w / 2, y0 + h / 2
    grid = []
    for j in range(height):
        row = []
        for i in range(width):
            px, py = i + 0.5, j + 0.5
            if shape == "rect":
                dx = max(x0 - px, px - (x0 + w), 0.0)
                dy = max(y0 - py, py - (y0 + h), 0.0)
                outside = math.hypot(dx, dy)
                inside = min(px - x0, x0 + w - px, py - y0,
                             y0 + h - py) if outside == 0 else 0.0
                dist = inside - outside
            else:
                rx, ry = w / 2, h / 2
                if shape == "circle":
                    rx = ry = min(rx, ry)
                q = math.hypot((px - cx) / rx, (py - cy) / ry)
                dist = (1 - q) * min(rx, ry)
            if feather > 0:
                a = max(0.0, min(1.0, 0.5 + dist / feather))
            else:
                a = 1.0 if dist >= 0 else 0.0
            row.append(1.0 - a if invert else a)
        grid.append(row)
    return grid

# -------------------------------------------------------------------- HSL

def hsl_adjust_pixel(pixel, hue_shift=0.0, saturation=1.0,
                     lightness=0.0):
    """HSL grade one RGBA pixel. hue_shift in degrees, saturation a
    multiplier, lightness an additive -1..1 offset."""
    r, g, b, a = pixel
    h, l, s = colorsys.rgb_to_hls(r / 255, g / 255, b / 255)
    h = (h + hue_shift / 360.0) % 1.0
    s = max(0.0, min(1.0, s * saturation))
    l = max(0.0, min(1.0, l + lightness))
    r2, g2, b2 = colorsys.hls_to_rgb(h, l, s)
    return (round(r2 * 255), round(g2 * 255), round(b2 * 255), a)

def hsl_adjust_image(img, hue_shift=0.0, saturation=1.0, lightness=0.0):
    return [[hsl_adjust_pixel(p, hue_shift, saturation, lightness)
             for p in row] for row in img]

# ---------------------------------------------------------- export presets

EXPORT_PRESETS = {
    "youtube": dict(width=1920, height=1080, fps=30, codec="h264",
                    container="mp4", rate_control="vbr",
                    bitrate_kbps=12000, audio_bitrate_kbps=192),
    "youtube-4k": dict(width=3840, height=2160, fps=30, codec="h264",
                       container="mp4", rate_control="vbr",
                       bitrate_kbps=45000, audio_bitrate_kbps=192),
    "tiktok": dict(width=1080, height=1920, fps=30, codec="h264",
                   container="mp4", rate_control="vbr",
                   bitrate_kbps=10000, audio_bitrate_kbps=128),
    "instagram-reel": dict(width=1080, height=1920, fps=30,
                           codec="h264", container="mp4",
                           rate_control="vbr", bitrate_kbps=8000,
                           audio_bitrate_kbps=128),
    "instagram-feed": dict(width=1080, height=1350, fps=30,
                           codec="h264", container="mp4",
                           rate_control="vbr", bitrate_kbps=8000,
                           audio_bitrate_kbps=128),
}

def export_preset(name, **overrides):
    """Platform export preset as an encode.EncodeProfile (yuv420p
    house pixel format, 2s GOP)."""
    if name not in EXPORT_PRESETS:
        raise ValueError(f"unknown export preset {name!r}")
    kw = dict(EXPORT_PRESETS[name], gop_seconds=2.0,
              pixel_format="yuv420p")
    kw.update(overrides)
    return EncodeProfile(**kw)
