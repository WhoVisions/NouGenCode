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
