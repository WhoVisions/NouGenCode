"""Browser Transition invariant: an HTML scene runs as a stinger —
overlay animation plays, scenes swap underneath at the transition
point, overlay clears. Spec + event timeline as data; the browser
surface listens and drives window.__setProgress(t).
"""
from dataclasses import dataclass

from .easing import clamp01

TRACK_MATTE_MODES = ("none", "luma", "alpha")


@dataclass
class Stinger:
    duration_ms: float = 1000.0
    transition_point: float = 0.5   # fraction of duration where scenes swap
    track_matte: str = "none"       # none | luma | alpha
    from_scene: str = "from"
    to_scene: str = "to"

    def __post_init__(self):
        if not 0.0 < self.transition_point < 1.0:
            raise ValueError("transition_point must be in (0, 1)")
        if self.duration_ms <= 0:
            raise ValueError("duration_ms must be positive")
        if self.track_matte not in TRACK_MATTE_MODES:
            raise ValueError(f"track_matte must be one of {TRACK_MATTE_MODES}")

    @property
    def swap_ms(self):
        return self.duration_ms * self.transition_point

    def events(self):
        """Event timeline as data, in firing order."""
        return [
            {"event": "transitionStart", "t": 0.0, "at_ms": 0.0},
            {"event": "sceneSwap", "t": self.transition_point,
             "at_ms": self.swap_ms,
             "from": self.from_scene, "to": self.to_scene},
            {"event": "transitionStop", "t": 1.0,
             "at_ms": float(self.duration_ms)},
        ]

    def visible_scene(self, t):
        """Which scene is underneath the overlay at progress t."""
        return "from" if clamp01(t) < self.transition_point else "to"

    def overlay_progress(self, t):
        """Overlay animation progress at t (identity: the overlay runs
        the full duration; the swap happens underneath it)."""
        return clamp01(t)

    def state_at(self, elapsed_ms):
        t = clamp01(elapsed_ms / self.duration_ms)
        return {"t": t, "visible": self.visible_scene(t),
                "overlay": self.overlay_progress(t),
                "track_matte": self.track_matte,
                "done": elapsed_ms >= self.duration_ms}

    def js_snippet(self):
        """Browser-surface wiring: transitionStart/Stop drive the
        motion-template scene's window.__setProgress(t) across the
        stinger duration."""
        return (
            "<script>\n"
            "(function(){\n"
            "  var DURATION_MS = %r;\n"
            "  var raf = null, start = null;\n"
            "  function frame(now){\n"
            "    if (start === null) start = now;\n"
            "    var t = Math.min(1, (now - start) / DURATION_MS);\n"
            "    if (window.__setProgress) window.__setProgress(t);\n"
            "    if (t < 1) raf = requestAnimationFrame(frame);\n"
            "  }\n"
            "  window.addEventListener('transitionStart', function(){\n"
            "    start = null;\n"
            "    if (raf) cancelAnimationFrame(raf);\n"
            "    raf = requestAnimationFrame(frame);\n"
            "  });\n"
            "  window.addEventListener('transitionStop', function(){\n"
            "    if (raf) cancelAnimationFrame(raf);\n"
            "    raf = null; start = null;\n"
            "    if (window.__setProgress) window.__setProgress(1);\n"
            "  });\n"
            "})();\n"
            "</script>"
        ) % float(self.duration_ms)


# ------------------------------------------------- scene as transition

import math as _math
import string as _string
from dataclasses import dataclass as _dataclass, field as _field

AUDIO_CURVES = ("equal-power", "linear")


@_dataclass
class TransitionItem:
    """One item in a transition scene. Enter/exit are (start,end)
    windows in transition progress t: alpha fades in across enter,
    holds, fades out across exit (exit=None holds to the end).
    Text items carry a template with {field} bindings resolved from
    the fire-time context."""
    name: str
    kind: str = "text"               # text | image | shape
    text: str = ""                   # template, e.g. "{from_scene} -> {to_scene}"
    enter: tuple = (0.0, 0.3)
    exit: tuple = (0.7, 1.0)

    def __post_init__(self):
        for label, window in (("enter", self.enter), ("exit", self.exit)):
            if window is None:
                continue
            start, end = window
            if not 0.0 <= start < end <= 1.0:
                raise ValueError(
                    f"{label} window must satisfy 0 <= start < end <= 1")
        if self.exit is not None and self.enter[1] > self.exit[0]:
            raise ValueError("enter window must end before exit begins")

    def alpha_at(self, t):
        t = clamp01(t)
        start, end = self.enter
        if t < start:
            return 0.0
        if t < end:
            return (t - start) / (end - start)
        if self.exit is None or t < self.exit[0]:
            return 1.0
        start, end = self.exit
        if t >= end:
            return 0.0
        return 1.0 - (t - start) / (end - start)

    def phase_at(self, t):
        t = clamp01(t)
        if t < self.enter[0]:
            return "hidden"
        if t < self.enter[1]:
            return "entering"
        if self.exit is None or t < self.exit[0]:
            return "hold"
        return "exiting" if t < self.exit[1] else "done"

    def resolve_text(self, context):
        """Bind {field} placeholders from context; unknown fields stay
        visible as {field} so a missing binding is seen, not hidden."""
        out = []
        for literal, field, spec, _conv in \
                _string.Formatter().parse(self.text):
            out.append(literal)
            if field is not None:
                if field in context:
                    out.append(format(context[field], spec))
                else:
                    out.append("{" + field + "}")
        return "".join(out)


@_dataclass
class SceneTransition:
    """StreamUP invariant: the transition IS a scene — items animate
    in/out on their own windows over the swap, text binds dynamically
    ({from_scene}/{to_scene}/{custom} from fire-time context), and
    audio crossfades on an equal-power (default) or linear curve."""
    items: list = _field(default_factory=list)
    duration_ms: float = 1000.0
    transition_point: float = 0.5
    audio_curve: str = "equal-power"
    from_scene: str = "from"
    to_scene: str = "to"

    def __post_init__(self):
        if not 0.0 < self.transition_point < 1.0:
            raise ValueError("transition_point must be in (0, 1)")
        if self.duration_ms <= 0:
            raise ValueError("duration_ms must be positive")
        if self.audio_curve not in AUDIO_CURVES:
            raise ValueError(f"audio_curve must be one of {AUDIO_CURVES}")

    def gains_at(self, t):
        """(from_gain, to_gain). Equal-power keeps perceived loudness
        constant: both ~0.707 at the midpoint."""
        t = clamp01(t)
        if t == 0.0:
            return (1.0, 0.0)
        if t == 1.0:
            return (0.0, 1.0)
        if self.audio_curve == "linear":
            return (1.0 - t, t)
        angle = t * _math.pi / 2.0
        return (_math.cos(angle), _math.sin(angle))

    def visible_scene(self, t):
        return "from" if clamp01(t) < self.transition_point else "to"

    def state_at(self, t, context=None):
        """Full transition state at progress t. Context supplies
        dynamic bindings; from_scene/to_scene default to this
        transition's scenes and context overrides them."""
        t = clamp01(t)
        ctx = {"from_scene": self.from_scene, "to_scene": self.to_scene}
        if context:
            ctx.update(context)
        from_gain, to_gain = self.gains_at(t)
        return {
            "t": t,
            "visible": self.visible_scene(t),
            "from_gain": from_gain,
            "to_gain": to_gain,
            "items": [{
                "name": item.name,
                "kind": item.kind,
                "alpha": item.alpha_at(t),
                "phase": item.phase_at(t),
                "text": item.resolve_text(ctx) if item.kind == "text"
                        else None,
            } for item in self.items],
            "done": t >= 1.0,
        }

    def state_at_ms(self, elapsed_ms, context=None):
        return self.state_at(elapsed_ms / self.duration_ms, context)
