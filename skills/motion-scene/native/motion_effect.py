"""Motion Effect — native NouGen reversal.

Provenance: OBS Forum resource ``motion-effect.668`` (CatxFish; motion
transition + motion filter). Reversed from the public feature description
only — donor not downloaded, installed, or copied.

Invariants reproduced:
- Motion transition: animate every source across a scene switch.
  In both scenes -> transform animation; only in previous -> zoom out;
  only in next -> zoom in. Curve path via different X/Y acceleration.
  Donor restrictions surfaced as diagnostics: bounding box must be
  "no-bound", same source may not appear twice in one scene.
- Motion filter: animate ONE source inside a scene. The filter lives on
  the scene (item position is held by the scene, not the source), picks a
  source, and tweens it to a destination position + scale. Forward /
  Backward preview + hotkey trigger; one-way and round-trip modes merged
  in one filter; scene-switch trigger; acceleration option; Bezier
  control points for a curved path; negative start positions allowed.

Native shape: pure, deterministic, host-applied. No wall clock — callers
pass normalized ``t`` or elapsed ms. The engine emits transforms/intents;
OBS/NouGenStream applies them. Opacity/rotation interpolation and
diagnostics are native extensions, labeled as such.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field, replace
from typing import Dict, Iterable, List, Optional, Sequence, Tuple

__all__ = [
    "Transform", "SceneItem", "MotionSpec", "MotionFilter",
    "plan_transition", "sample_transition", "diagnose_transition",
    "diagnose_filter", "ease", "cubic_bezier", "EASINGS", "PRESETS",
]

EASINGS = ("linear", "ease_in", "ease_out", "ease_in_out", "smoothstep")


def _clamp01(t: float) -> float:
    if not math.isfinite(t):
        raise ValueError("t must be finite")
    return min(1.0, max(0.0, float(t)))


def ease(name: str, t: float, acceleration: float = 1.0) -> float:
    """Easing with donor-style acceleration exponent.

    acceleration > 1 starts slower / ends faster on ease_in family;
    applied as a power on the eased value's distance. 1.0 = plain easing.
    """
    if name not in EASINGS:
        raise ValueError(f"unknown easing {name!r}; expected one of {EASINGS}")
    if not math.isfinite(acceleration) or acceleration <= 0:
        raise ValueError("acceleration must be a positive finite number")
    t = _clamp01(t)
    if name == "linear":
        v = t
    elif name == "ease_in":
        v = t * t
    elif name == "ease_out":
        v = 1.0 - (1.0 - t) ** 2
    elif name == "ease_in_out":
        v = 2 * t * t if t < 0.5 else 1.0 - ((-2 * t + 2) ** 2) / 2
    else:  # smoothstep
        v = t * t * (3 - 2 * t)
    if acceleration != 1.0:
        # Power-warp preserving endpoints 0 and 1 exactly.
        v = v ** acceleration if v > 0 else 0.0
    return min(1.0, max(0.0, v))


def cubic_bezier(p0, p1, p2, p3, t: float) -> Tuple[float, float]:
    """Cubic Bezier point; p* are (x, y). Donor motion-filter curve path."""
    t = _clamp01(t)
    u = 1.0 - t
    x = u**3 * p0[0] + 3 * u * u * t * p1[0] + 3 * u * t * t * p2[0] + t**3 * p3[0]
    y = u**3 * p0[1] + 3 * u * u * t * p1[1] + 3 * u * t * t * p2[1] + t**3 * p3[1]
    return (x, y)


@dataclass(frozen=True)
class Transform:
    """Scene-item transform. Negative x/y allowed (donor 1.0.3 fix)."""
    x: float = 0.0
    y: float = 0.0
    w: float = 0.0
    h: float = 0.0
    opacity: float = 1.0   # native extension
    rotation: float = 0.0  # native extension, degrees

    def __post_init__(self):
        for name in ("x", "y", "w", "h", "opacity", "rotation"):
            if not math.isfinite(getattr(self, name)):
                raise ValueError(f"{name} must be finite")
        if self.w < 0 or self.h < 0:
            raise ValueError("w/h must be >= 0")
        if not 0.0 <= self.opacity <= 1.0:
            raise ValueError("opacity must be in [0, 1]")

    @property
    def center(self) -> Tuple[float, float]:
        return (self.x + self.w / 2, self.y + self.h / 2)

    def scaled_about_center(self, factor: float) -> "Transform":
        if factor < 0 or not math.isfinite(factor):
            raise ValueError("factor must be >= 0")
        cx, cy = self.center
        w, h = self.w * factor, self.h * factor
        return replace(self, x=cx - w / 2, y=cy - h / 2, w=w, h=h)

    def to_dict(self) -> dict:
        return {"x": self.x, "y": self.y, "w": self.w, "h": self.h,
                "opacity": self.opacity, "rotation": self.rotation}


@dataclass(frozen=True)
class SceneItem:
    source: str
    transform: Transform
    bounds: str = "no-bound"  # donor restriction: must stay "no-bound"

    def __post_init__(self):
        if not self.source:
            raise ValueError("source name required")


@dataclass(frozen=True)
class MotionSpec:
    """One source's animation: start -> dest, per-axis easing/acceleration,
    optional Bezier control points for the position path."""
    source: str
    start: Transform
    dest: Transform
    kind: str = "move"  # move | zoom_in | zoom_out
    easing_x: str = "linear"
    easing_y: str = "linear"
    accel_x: float = 1.0
    accel_y: float = 1.0
    control1: Optional[Tuple[float, float]] = None
    control2: Optional[Tuple[float, float]] = None

    def __post_init__(self):
        if self.kind not in ("move", "zoom_in", "zoom_out"):
            raise ValueError(f"unknown kind {self.kind!r}")
        if (self.control1 is None) != (self.control2 is None):
            raise ValueError("Bezier needs both control points or neither")
        ease(self.easing_x, 0.5, self.accel_x)  # raises on a bad name or acceleration
        ease(self.easing_y, 0.5, self.accel_y)
        for point in (self.control1, self.control2):
            if point is not None and (len(point) != 2 or not all(map(math.isfinite, point))):
                raise ValueError("control points must be two finite numbers")

    def sample(self, t: float) -> Transform:
        t = _clamp01(t)
        tx = ease(self.easing_x, t, self.accel_x)
        ty = ease(self.easing_y, t, self.accel_y)
        s, d = self.start, self.dest
        if self.control1 is not None:
            # Path parameter eased on X axis; position rides the curve.
            px, py = cubic_bezier((s.x, s.y), self.control1, self.control2,
                                  (d.x, d.y), tx)
            x, y = px, py
        else:
            # Different acceleration per axis = donor curve-path trick.
            x = s.x + (d.x - s.x) * tx
            y = s.y + (d.y - s.y) * ty
        # Size/opacity/rotation ride the mean progress (deterministic).
        ts = (tx + ty) / 2
        return Transform(
            x=x, y=y,
            w=s.w + (d.w - s.w) * ts,
            h=s.h + (d.h - s.h) * ts,
            opacity=s.opacity + (d.opacity - s.opacity) * ts,
            rotation=s.rotation + (d.rotation - s.rotation) * ts,
        )


def diagnose_transition(prev: Sequence[SceneItem],
                        nxt: Sequence[SceneItem]) -> List[str]:
    """Donor restrictions as a fix list; never mutates, never raises."""
    problems: List[str] = []
    for label, scene in (("previous", prev), ("next", nxt)):
        seen = set()
        for item in scene:
            if item.source in seen:
                problems.append(
                    f"{label}: source {item.source!r} appears twice in one "
                    "scene (donor restriction: one instance per scene)")
            seen.add(item.source)
            if item.bounds != "no-bound":
                problems.append(
                    f"{label}: source {item.source!r} bounds={item.bounds!r}; "
                    'motion transition requires "no-bound"')
    return problems


def plan_transition(prev: Sequence[SceneItem], nxt: Sequence[SceneItem],
                    *, easing_x: str = "linear", easing_y: str = "linear",
                    accel_x: float = 1.0, accel_y: float = 1.0,
                    strict: bool = False) -> List[MotionSpec]:
    """Motion transition plan between two scenes.

    Both scenes -> move; prev-only -> zoom_out (shrink to center, fade);
    next-only -> zoom_in (grow from center, fade in). Order: shared and
    leaving sources in prev order, then entering in next order.
    strict=True raises on donor-restriction violations instead of planning.
    """
    problems = diagnose_transition(prev, nxt)
    if strict and problems:
        raise ValueError("; ".join(problems))
    prev_by = {i.source: i for i in prev}
    next_by = {i.source: i for i in nxt}
    specs: List[MotionSpec] = []
    kw = dict(easing_x=easing_x, easing_y=easing_y,
              accel_x=accel_x, accel_y=accel_y)
    for item in prev:
        if item.source in next_by:
            specs.append(MotionSpec(item.source, item.transform,
                                    next_by[item.source].transform,
                                    kind="move", **kw))
        else:
            dest = replace(item.transform.scaled_about_center(0.0), opacity=0.0)
            specs.append(MotionSpec(item.source, item.transform, dest,
                                    kind="zoom_out", **kw))
    for item in nxt:
        if item.source not in prev_by:
            start = replace(item.transform.scaled_about_center(0.0), opacity=0.0)
            specs.append(MotionSpec(item.source, start, item.transform,
                                    kind="zoom_in", **kw))
    return specs


def sample_transition(specs: Iterable[MotionSpec], t: float) -> Dict[str, Transform]:
    """All source transforms at normalized t. Duplicate source: last wins
    (diagnose_transition is the guard; sampling stays total)."""
    return {spec.source: spec.sample(t) for spec in specs}


def diagnose_filter(scene_sources: Sequence[str], source: str,
                    start: Transform, dest: Transform,
                    duration_ms: float) -> List[str]:
    problems: List[str] = []
    if source not in scene_sources:
        problems.append(f"source {source!r} not in scene; motion filter "
                        "lives on the scene and picks a scene source")
    if duration_ms <= 0 or not math.isfinite(duration_ms):
        problems.append("duration_ms must be positive")
    if start == dest:
        problems.append("start == dest: motion would be a no-op")
    if dest.w == 0 or dest.h == 0:
        problems.append("dest w/h is 0: source ends invisible (zoom-out end?)")
    return problems


_ENDS = {"forward": "at_dest", "backward": "at_start"}


@dataclass
class MotionFilter:
    """Motion filter: one source, scene-held, Forward/Backward + hotkey.

    mode: "one_way" (forward ends at dest, backward returns) or
    "round_trip" (forward auto-returns). trigger: "hotkey" | "scene_switch"
    | "manual". State machine is host-clocked: pass elapsed ms to sample().
    """
    source: str
    start: Transform
    dest: Transform
    duration_ms: float = 1000.0
    mode: str = "one_way"
    trigger: str = "hotkey"
    easing_x: str = "ease_in_out"
    easing_y: str = "ease_in_out"
    accel_x: float = 1.0
    accel_y: float = 1.0
    control1: Optional[Tuple[float, float]] = None
    control2: Optional[Tuple[float, float]] = None
    state: str = field(default="at_start", init=False)  # at_start|forward|at_dest|backward
    _leg_start_ms: float = field(default=0.0, init=False, repr=False)
    _now_ms: float = field(default=0.0, init=False, repr=False)
    # A leg that turned round part way: where it started, and the share of the
    # full path it had covered (0 = start, 1 = dest).
    _leg_from: Optional[Transform] = field(default=None, init=False, repr=False)
    _leg_share: float = field(default=0.0, init=False, repr=False)

    def __post_init__(self):
        if self.mode not in ("one_way", "round_trip"):
            raise ValueError("mode must be one_way or round_trip")
        if self.trigger not in ("hotkey", "scene_switch", "manual"):
            raise ValueError("trigger must be hotkey, scene_switch, or manual")
        if self.duration_ms <= 0 or not math.isfinite(self.duration_ms):
            raise ValueError("duration_ms must be positive")
        self._spec()  # validates easing/bezier early

    def _spec(self, reverse: bool = False) -> MotionSpec:
        a, b = (self.dest, self.start) if reverse else (self.start, self.dest)
        c1, c2 = (self.control2, self.control1) if reverse else \
            (self.control1, self.control2)
        return MotionSpec(self.source, a, b, easing_x=self.easing_x,
                          easing_y=self.easing_y, accel_x=self.accel_x,
                          accel_y=self.accel_y, control1=c1, control2=c2)

    # -- triggers ------------------------------------------------------
    # ``now_ms`` is required: a trigger without the host's clock would finish
    # its leg on the first frame.
    def _turn(self, state: str, now_ms: float) -> str:
        """Start a leg from what is on screen now, so turning round never jumps.
        Part of a path goes straight back and takes the matching part of the time."""
        here = self.sample(now_ms)
        moving = self.state in ("forward", "backward")
        if self.state == state or (not moving and self.state == _ENDS[state]):
            return self.state
        share = self._share(now_ms) if moving else None
        self._leg_from = here if moving else None
        self._leg_share = share if moving else (0.0 if state == "forward" else 1.0)
        self.state, self._leg_start_ms, self._now_ms = state, now_ms, now_ms
        return self.state

    def _leg_ms(self) -> float:
        left = 1.0 - self._leg_share if self.state == "forward" else self._leg_share
        return self.duration_ms * left

    def _progress(self, now_ms: float) -> float:
        length = self._leg_ms()
        return 1.0 if length <= 0 else _clamp01((now_ms - self._leg_start_ms) / length)

    def _share(self, now_ms: float) -> float:
        end = 1.0 if self.state == "forward" else 0.0
        return self._leg_share + (end - self._leg_share) * self._progress(now_ms)

    def forward(self, now_ms: float) -> str:
        return self._turn("forward", now_ms)

    def backward(self, now_ms: float) -> str:
        return self._turn("backward", now_ms)

    def hotkey(self, now_ms: float) -> str:
        """Toggle: at_start/backward -> forward, else backward."""
        self.sample(now_ms)  # a leg that has just ended counts as ended
        return self.forward(now_ms) if self.state in ("at_start", "backward") \
            else self.backward(now_ms)

    def scene_switch(self, now_ms: float) -> Optional[str]:
        """Scene-switch trigger (donor 1.1.2); no-op for other triggers."""
        if self.trigger != "scene_switch":
            return None
        return self.hotkey(now_ms)

    # -- sampling ------------------------------------------------------
    def sample(self, now_ms: float) -> Transform:
        if not math.isfinite(now_ms):
            raise ValueError("now_ms must be finite")
        self._now_ms = now_ms
        if self.state == "at_start":
            return self.start
        if self.state == "at_dest":
            return self.dest
        reverse = self.state == "backward"
        t = self._progress(now_ms)
        spec = self._spec(reverse=reverse)
        if self._leg_from is not None:
            spec = replace(spec, start=self._leg_from, control1=None, control2=None)
        out = spec.sample(t)
        if t >= 1.0:
            if self.state == "forward" and self.mode == "round_trip":
                # The way back starts when the way out ended, not at this frame,
                # so a slow or dropped frame never makes the trip longer.
                ended = self._leg_start_ms + self._leg_ms()
                self.state, self._leg_start_ms = "backward", ended
                self._leg_from, self._leg_share = None, 1.0
                if now_ms > ended:
                    return self.sample(now_ms)
            elif self.state == "forward":
                self.state = "at_dest"
            else:
                self.state = "at_start"
        return out

    def preview(self, t: float) -> Transform:
        """Forward/Backward property-page preview: pure, no state change."""
        return self._spec().sample(t)


PRESETS = {
    # name -> kwargs for plan_transition / MotionFilter (native presets)
    "linear": dict(easing_x="linear", easing_y="linear"),
    "curve_arc": dict(easing_x="ease_in", easing_y="ease_out",
                      accel_x=1.0, accel_y=1.0),  # donor per-axis curve
    "smooth": dict(easing_x="ease_in_out", easing_y="ease_in_out"),
    "snap": dict(easing_x="ease_out", easing_y="ease_out"),
}
