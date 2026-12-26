"""Native Zoom-to-Mouse invariants. Provenance: OBS Forum resource
zoom-to-mouse-pro.2646 (realTimexo, based on BlankSourceCode classic).
Reversed from public feature description only; no donor code downloaded,
copied, or depended on. Pure deterministic state + geometry; host (OBS
script / NouGenStream) supplies cursor + source size and applies transform.
"""
from __future__ import annotations
from dataclasses import dataclass, field
import math

DEFAULT_LEVELS = (1.5, 2.0, 3.0)

def _clamp(v, lo, hi): return max(lo, min(hi, v))

@dataclass(frozen=True)
class Preset:
    name: str
    levels: tuple = DEFAULT_LEVELS
    follow_speed: float = 0.18      # fraction toward target per tick
    margin: float = 0.12            # outer margin fraction before follow
    deadzone_px: float = 6.0        # source px past the margin before following
    ease_ms: int = 350
    def validate(self):
        if not self.name: raise ValueError("preset name required")
        # "not (a < l <= b)" also refuses NaN, which every plain comparison lets through.
        if not self.levels or any(not (1.0 < l <= 8.0) for l in self.levels):
            raise ValueError("levels must be in (1, 8]")
        if list(self.levels) != sorted(self.levels): raise ValueError("levels ascending")
        if not 0 < self.follow_speed <= 1: raise ValueError("follow_speed (0,1]")
        if not 0 <= self.margin < 0.5: raise ValueError("margin [0,0.5)")
        if not self.deadzone_px >= 0 or not self.ease_ms >= 0: raise ValueError("negative")
        return self

PRESETS = {
    "coding": Preset("coding", (1.5, 2.0, 3.0), 0.18, 0.12, 6.0, 350),
    "gaming": Preset("gaming", (1.5, 2.5, 4.0), 0.35, 0.08, 3.0, 180),
    "presentation": Preset("presentation", (1.5, 2.0), 0.12, 0.18, 10.0, 500),
}

@dataclass
class ZoomState:
    preset: Preset = field(default_factory=lambda: PRESETS["coding"])
    level_index: int = -1           # -1 = off (1.0x)
    frozen: bool = False
    center: tuple = (0.5, 0.5)      # normalized source coords
    scene_memory: dict = field(default_factory=dict)
    scene: str = "default"
    zoom_from: float = 1.0          # scale the current ease starts from
    _shown: float | None = field(default=None, repr=False)
    def __post_init__(self): self.preset.validate()
    @property
    def zoom(self): return 1.0 if self.level_index < 0 else self.preset.levels[self.level_index]
    @property
    def active(self): return self.level_index >= 0
    def _remember(self): self.scene_memory[self.scene] = self.level_index
    def _on_screen(self):
        """The scale the viewer sees now: the last eased frame, else the level in force."""
        return self.zoom if self._shown is None else self._shown
    def _go(self, i):
        """Re-target the zoom. The ease starts from what is on screen now.
        Until a frame is drawn that is still the start of the ease, so a second
        re-target before any frame does not start from a level nobody saw."""
        self.zoom_from = self._shown = self._on_screen()
        self.level_index = min(i, len(self.preset.levels) - 1); return self
    def zoom_at(self, ms):
        """Eased scale ``ms`` after the last zoom change (smoothstep over ease_ms)."""
        t = 1.0 if self.preset.ease_ms <= 0 else ms / self.preset.ease_ms
        self._shown = self.zoom if t >= 1 else self.zoom_from + (self.zoom - self.zoom_from) * ease(t)
        return self._shown
    def toggle(self):
        self._go(-1 if self.active else 0); self._remember(); return self
    def set_level(self, i):
        if not 0 <= i < len(self.preset.levels): raise ValueError("level out of range")
        self._go(i); self._remember(); return self  # smooth re-target: center kept
    def cycle(self):
        # sequence: off -> L1 -> L2 -> L3 -> off ...
        self._go(self.level_index + 1 if self.level_index < len(self.preset.levels) - 1 else -1)
        self._remember(); return self
    def freeze(self, on=None):
        self.frozen = (not self.frozen) if on is None else bool(on); return self
    def load_preset(self, name):
        if name not in PRESETS: raise ValueError(f"unknown preset {name}")
        new = PRESETS[name].validate()
        before = self._on_screen()            # read against the preset still in force
        # Cap the level before anything reads self.zoom against the new, maybe
        # shorter, level list: the other order raised IndexError and left the
        # state unusable.
        self.level_index = min(self.level_index, len(new.levels) - 1)
        self.preset = new
        self.zoom_from = self._shown = before
        return self
    def switch_scene(self, scene):
        self._remember(); self.scene = scene
        # Per-scene memory. A scene may remember a level that a smaller preset,
        # loaded since, does not have; _go() caps it.
        self._go(self.scene_memory.get(scene, -1))
        return self
    def follow(self, cursor, source_size=(1920, 1080)):
        """Smart follow: margin gate, deadzone past it, speed-limited approach."""
        if not self.active or self.frozen: return self.center
        cx, cy = _clamp(cursor[0],0,1), _clamp(cursor[1],0,1)
        half = 0.5 / self.zoom
        # Work from the center the viewer sees. After a zoom out the stored
        # center can sit outside the range transform() clamps to; following
        # from there moved nothing on screen, or moved while the cursor was
        # inside the safe box.
        self.center = (_clamp(self.center[0], half, 1-half), _clamp(self.center[1], half, 1-half))
        # viewport rect in source coords
        left, top = self.center[0]-half, self.center[1]-half
        m = self.preset.margin * (2*half)
        # How far the cursor is past the inner box, in source pixels. Jitter
        # around that edge stays within the deadzone and moves nothing.
        over_x = max(left+m-cx, cx-(left+2*half-m), 0.0) * source_size[0]
        over_y = max(top+m-cy, cy-(top+2*half-m), 0.0) * source_size[1]
        if math.hypot(over_x, over_y) <= max(self.preset.deadzone_px, 1e-6): return self.center
        s = self.preset.follow_speed
        nx = self.center[0] + (cx-self.center[0])*s
        ny = self.center[1] + (cy-self.center[1])*s
        self.center = (_clamp(nx, half, 1-half), _clamp(ny, half, 1-half))
        return self.center
    def transform(self, source_w, source_h, ms=None):
        """Crop rect (x,y,w,h) in source pixels + scale to fill canvas. Pass ``ms``
        since the last zoom change for the eased scale; without it, the final one."""
        if source_w <= 0 or source_h <= 0: raise ValueError("source size")
        z = self.zoom if ms is None else self.zoom_at(ms); w, h = source_w/z, source_h/z
        half = 0.5/z
        cx = _clamp(self.center[0], half, 1-half); cy = _clamp(self.center[1], half, 1-half)
        return {"crop_x": round(cx*source_w - w/2, 2), "crop_y": round(cy*source_h - h/2, 2),
                "crop_w": round(w,2), "crop_h": round(h,2), "scale": z,
                "frozen": self.frozen, "level": self.level_index}

def ease(t):  # smoothstep re-target curve, t in [0,1]
    t = _clamp(t,0,1); return t*t*(3-2*t)

def interpolate(a, b, t):
    e = ease(t); return tuple(a[i] + (b[i]-a[i])*e for i in range(len(a)))

def diagnose(scenes):
    """Self-healing check: each scene needs a display-capture source fitted
    to canvas; returns fixes, never mutates input."""
    fixes = []
    for sc in scenes:
        if not sc.get("has_display_capture"):
            fixes.append({"scene": sc.get("name"), "fix": "add_display_capture"})
        elif not sc.get("transform_fitted"):
            fixes.append({"scene": sc.get("name"), "fix": "auto_fit_transform"})
    return {"ok": not fixes, "fixes": fixes}

HOTKEYS = ("toggle", "level_1", "level_2", "level_3", "cycle", "freeze")
def apply_hotkey(state, action):
    if action == "toggle": return state.toggle()
    if action == "cycle": return state.cycle()
    if action == "freeze": return state.freeze()
    if action.startswith("level_") and action[6:].isdecimal():
        return state.set_level(int(action[6:])-1)
    raise ValueError(f"unknown hotkey {action}")
