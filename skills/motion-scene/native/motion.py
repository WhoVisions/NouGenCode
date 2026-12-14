"""Motion invariants: shared-element scene transition + motion filter.

Reversed from CatxFish motion-effect. Pure functions / deterministic
state; surfaces consume item states.
"""
from dataclasses import dataclass

from .easing import clamp01, ease


@dataclass
class LayoutItem:
    name: str
    x: float
    y: float
    w: float
    h: float
    opacity: float = 1.0

    @property
    def center(self):
        return (self.x + self.w / 2.0, self.y + self.h / 2.0)


@dataclass
class ItemState:
    name: str
    x: float
    y: float
    w: float
    h: float
    opacity: float
    scale: float
    mode: str  # "shared" | "exit" | "enter" | "track"


def _resolve_easing(e):
    return e if callable(e) else (lambda t: ease(e, t))


def _lerp(a, b, t):
    return a + (b - a) * t


def _zoom(item, scale, opacity, mode):
    cx, cy = item.center
    w, h = item.w * scale, item.h * scale
    return ItemState(item.name, cx - w / 2.0, cy - h / 2.0, w, h,
                     opacity, scale, mode)


def shared_element_transition(prev_items, next_items, t,
                              easing_x="ease-out-expo", easing_y=None):
    """Interpolate two scene layouts at progress t in [0,1].

    Item in both scenes (same name): transform interpolates between
    layouts, x-axis eased by easing_x, y-axis by easing_y — different
    easings per axis bend the path into a curve. Item only in prev:
    zooms out about its center while fading. Item only in next: zooms
    in about its center while fading in. Easings are token names or
    callables. Order: prev order (shared+exit), then enters in next
    order.
    """
    t = clamp01(t)
    ex = _resolve_easing(easing_x)
    ey = _resolve_easing(easing_x if easing_y is None else easing_y)
    px, py = ex(t), ey(t)
    nxt = {i.name: i for i in next_items}
    prev_names = {i.name for i in prev_items}
    states = []
    for a in prev_items:
        b = nxt.get(a.name)
        if b is None:
            states.append(_zoom(a, 1.0 - px, a.opacity * (1.0 - px), "exit"))
        else:
            w = _lerp(a.w, b.w, px)
            states.append(ItemState(
                a.name, _lerp(a.x, b.x, px), _lerp(a.y, b.y, py),
                w, _lerp(a.h, b.h, py), _lerp(a.opacity, b.opacity, px),
                w / a.w if a.w else 1.0, "shared"))
    for b in next_items:
        if b.name not in prev_names:
            states.append(_zoom(b, px, b.opacity * px, "enter"))
    return states


def bezier_path(p0, p1, p2, p3, t):
    """Cubic Bezier point at t. Points are (x, y)."""
    t = clamp01(t)
    u = 1.0 - t
    a, b, c, d = u ** 3, 3.0 * u * u * t, 3.0 * u * t * t, t ** 3
    return (a * p0[0] + b * p1[0] + c * p2[0] + d * p3[0],
            a * p0[1] + b * p1[1] + c * p2[1] + d * p3[1])


class MotionTrack:
    """Motion filter: animate one item from start layout to dest layout.

    Position follows a cubic Bezier through control_points (two (x,y)
    points; default straight). Size/opacity interpolate with the same
    eased progress. mode "one-way" ends at dest; "round-trip" returns
    to start over a second duration. trigger() arms playback (e.g. on
    scene switch) in either direction and returns events as data.
    """

    def __init__(self, start, dest, control_points=None, duration=1.0,
                 mode="one-way", easing="ease-out-expo"):
        if mode not in ("one-way", "round-trip"):
            raise ValueError(f"unknown mode: {mode!r}")
        if duration <= 0:
            raise ValueError("duration must be positive")
        self.start, self.dest = start, dest
        self.duration = float(duration)
        self.mode = mode
        self._ease = _resolve_easing(easing)
        sc, dc = start.center, dest.center
        if control_points is None:
            control_points = ((_lerp(sc[0], dc[0], 1 / 3),
                               _lerp(sc[1], dc[1], 1 / 3)),
                              (_lerp(sc[0], dc[0], 2 / 3),
                               _lerp(sc[1], dc[1], 2 / 3)))
        self.control_points = tuple(control_points)
        self._anchor = 0.0
        self._direction = "forward"

    def trigger(self, event="scene-switch", now=0.0, direction="forward"):
        """Arm playback at time `now`. Returns trigger events as data."""
        if direction not in ("forward", "backward"):
            raise ValueError(f"unknown direction: {direction!r}")
        self._anchor = float(now)
        self._direction = direction
        return [{"event": "motion-started", "trigger": event,
                 "direction": direction, "at": float(now),
                 "item": self.start.name, "mode": self.mode}]

    def _phase(self, elapsed):
        """(raw phase in [0,1] along start->dest, finished)."""
        span = self.duration * (2.0 if self.mode == "round-trip" else 1.0)
        e = min(max(elapsed, 0.0), span)
        finished = elapsed >= span
        if self.mode == "round-trip" and e > self.duration:
            p = 1.0 - (e - self.duration) / self.duration
        else:
            p = e / self.duration
        if self._direction == "backward":
            p = 1.0 - p
        return clamp01(p), finished

    def state_at(self, elapsed):
        """Item state `elapsed` seconds after the trigger anchor."""
        phase, finished = self._phase(float(elapsed) - self._anchor
                                       if self._anchor else float(elapsed))
        p = self._ease(phase)
        cx, cy = bezier_path(self.start.center, self.control_points[0],
                             self.control_points[1], self.dest.center, p)
        w = _lerp(self.start.w, self.dest.w, p)
        h = _lerp(self.start.h, self.dest.h, p)
        return {"name": self.start.name, "x": cx - w / 2.0,
                "y": cy - h / 2.0, "w": w, "h": h,
                "opacity": _lerp(self.start.opacity, self.dest.opacity, p),
                "scale": w / self.start.w if self.start.w else 1.0,
                "mode": "track", "progress": phase, "finished": finished}
