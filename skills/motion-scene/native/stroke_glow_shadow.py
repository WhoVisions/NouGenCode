"""Native Stroke / Glow / Shadow invariants.

Provenance: OBS Forum resource stroke-glow-shadow.1800 (FiniteSingularity),
public feature description only. No donor code downloaded, copied, installed,
or depended on.

Pure deterministic planning math: the host (OBS script / NouGenStream /
WebGL / Remotion) supplies a source alpha mask (signed distance field) and
applies the render plan / uniforms this module emits. Signed distance `d`:
positive = outside the mask, negative = inside, 0 = mask edge, in pixels.
"""
from __future__ import annotations
from dataclasses import dataclass, field
import math

EFFECTS = ("stroke", "glow", "shadow")
POSITIONS = ("outer", "inner")
FILL_TYPES = ("color", "source")
MODES = ("filter", "source")          # inline filter vs standalone source
BLUR_TYPES = ("triangular", "dual_kawase")
OFFSET_QUALITIES = ("fast", "accurate")  # accurate = two-pass, double samples

def _clamp(v, lo, hi): return max(lo, min(hi, v))
def _smoothstep(edge0, edge1, x):
    if edge1 == edge0: return 1.0 if x >= edge1 else 0.0
    t = _clamp((x - edge0) / (edge1 - edge0), 0.0, 1.0)
    return t * t * (3 - 2 * t)

@dataclass(frozen=True)
class Fill:
    type: str = "color"                # color | source
    rgba: tuple = (255, 255, 255, 255) # alpha < 255 = lower opacity fill
    source: str | None = None          # other source/scene name when type=source
    def validate(self):
        if self.type not in FILL_TYPES: raise ValueError(f"fill type {self.type}")
        if len(self.rgba) != 4 or any(not 0 <= c <= 255 for c in self.rgba):
            raise ValueError("rgba channels 0..255")
        if self.type == "source" and not self.source:
            raise ValueError("source fill needs a source name")
        return self
    @property
    def alpha(self): return self.rgba[3] / 255.0
    def resolve(self):
        self.validate()
        return ({"kind": "color", "rgba": self.rgba, "alpha": round(self.alpha, 4)}
                if self.type == "color" else
                {"kind": "source", "source": self.source, "alpha": round(self.alpha, 4)})

@dataclass(frozen=True)
class Effect:
    kind: str = "stroke"               # stroke | glow | shadow
    position: str = "outer"            # outer: edge outward; inner: edge inward over source
    size: float = 8.0                  # stroke thickness / glow+shadow feather, px
    fill: Fill = field(default_factory=Fill)
    mode: str = "filter"               # filter (with source) | source (effect only)
    # stroke only
    offset: float = 0.0                # px from mask edge where stroke starts
    offset_quality: str = "fast"       # fast approx | accurate two-pass
    anti_alias: bool = True
    # glow / shadow only
    blur: str = "triangular"           # triangular tighter | dual_kawase efficient+spread
    intensity: float = 1.0             # higher = brighter/stronger, less feathering
    # shadow only
    light_angle_deg: float = 45.0      # direction shadow is cast
    distance: float = 16.0             # px shadow is cast
    # options
    infill: bool = False               # outer+source mode: fill area behind source
    ignore_source_border: bool = False # inner: suppress where mask meets source edge
    def validate(self):
        if self.kind not in EFFECTS: raise ValueError(f"kind {self.kind}")
        if self.position not in POSITIONS: raise ValueError(f"position {self.position}")
        if self.mode not in MODES: raise ValueError(f"mode {self.mode}")
        if self.blur not in BLUR_TYPES: raise ValueError(f"blur {self.blur}")
        if self.offset_quality not in OFFSET_QUALITIES:
            raise ValueError(f"offset_quality {self.offset_quality}")
        if self.size < 0 or self.offset < 0 or self.distance < 0:
            raise ValueError("size/offset/distance >= 0")
        if self.intensity <= 0: raise ValueError("intensity > 0")
        self.fill.validate()
        return self

    # --- alpha profile over signed distance d (px, +outside / -inside) ---
    def alpha_at(self, d: float, at_source_border: bool = False) -> float:
        """Effect alpha 0..1 (before fill alpha) at signed distance d."""
        self.validate()
        if self.position == "inner" and self.ignore_source_border and at_source_border:
            return 0.0
        if self.kind == "stroke":
            lo, hi = ((self.offset, self.offset + self.size) if self.position == "outer"
                      else (-(self.offset + self.size), -self.offset))
            if self.size == 0: return 0.0
            if not self.anti_alias:
                a = 1.0 if lo <= d <= hi else 0.0
            else:  # 1px smooth edges remove jaggies
                a = _smoothstep(lo - 0.5, lo + 0.5, d) * (1 - _smoothstep(hi - 0.5, hi + 0.5, d))
            if self.infill and self.mode == "source" and self.position == "outer" and d < lo:
                # infill (zero-offset sticker fill): solid inside the stroke ring
                a = max(a, 1.0)
            return round(_clamp(a, 0.0, 1.0), 6)
        # glow / shadow: feathered falloff from the edge over `size` px.
        # Higher intensity -> brighter, less feathering (flatter curve).
        if self.size == 0: return 0.0
        depth = d if self.position == "outer" else -d   # distance into effect zone
        if depth < 0:
            # behind the source: only infill (outer, source mode) paints there
            return 1.0 if (self.infill and self.mode == "source"
                           and self.position == "outer") else 0.0
        t = _clamp(1.0 - depth / self.size, 0.0, 1.0)
        spread = 1.25 if self.blur == "dual_kawase" else 1.0  # kawase more diffuse
        a = t ** (spread / self.intensity)
        return round(_clamp(a, 0.0, 1.0), 6)

    def shadow_offset(self) -> tuple:
        """(dx, dy) px the shadow mask is cast; angle 0 = +x, 90 = +y (down)."""
        r = math.radians(self.light_angle_deg)
        return (round(math.cos(r) * self.distance, 4),
                round(math.sin(r) * self.distance, 4))

    def padding(self) -> dict:
        """Canvas padding (px per side) so the effect is not clipped.
        Inner effects paint over the source: no padding. Outer effects
        extend past the mask; shadow extends directionally."""
        self.validate()
        if self.position == "inner":
            return {"left": 0, "right": 0, "top": 0, "bottom": 0}
        reach = (self.offset + self.size if self.kind == "stroke" else self.size)
        if self.kind == "shadow":
            dx, dy = self.shadow_offset()
            return {"left": math.ceil(reach + max(0, -dx)),
                    "right": math.ceil(reach + max(0, dx)),
                    "top": math.ceil(reach + max(0, -dy)),
                    "bottom": math.ceil(reach + max(0, dy))}
        p = math.ceil(reach)
        return {"left": p, "right": p, "top": p, "bottom": p}

    def sample_cost(self) -> dict:
        """Relative texture-sample cost; accurate offset = double (two-pass),
        dual kawase = log passes vs triangular linear taps."""
        self.validate()
        if self.kind == "stroke":
            base = 1
            return {"passes": 2 if (self.offset and self.offset_quality == "accurate") else 1,
                    "samples": base * (2 if (self.offset and self.offset_quality == "accurate") else 1)}
        if self.blur == "dual_kawase":
            passes = max(1, math.ceil(math.log2(max(2.0, self.size))))
            return {"passes": passes, "samples": passes * 5}
        taps = max(1, math.ceil(self.size))
        return {"passes": 2, "samples": taps * 2}  # separable H+V

    def layer_order(self) -> list:
        """Draw order back->front. Filter: outer effect behind source, inner
        over it. Source mode: effect alone (own layer/blending upstream)."""
        self.validate()
        if self.mode == "source": return [f"{self.kind}_effect"]
        return ([f"{self.kind}_effect", "source"] if self.position == "outer"
                else ["source", f"{self.kind}_effect"])

    def uniforms(self) -> dict:
        """Deterministic host uniforms (shader/script), no donor dependency."""
        self.validate()
        u = {"effect": self.kind, "position": self.position, "mode": self.mode,
             "size_px": self.size, "fill": self.fill.resolve(),
             "ignore_source_border": self.ignore_source_border,
             "infill": self.infill, "padding": self.padding(),
             "layer_order": self.layer_order(), "cost": self.sample_cost()}
        if self.kind == "stroke":
            u.update({"offset_px": self.offset, "offset_quality": self.offset_quality,
                      "anti_alias": self.anti_alias})
        else:
            u.update({"blur": self.blur, "intensity": self.intensity})
        if self.kind == "shadow":
            u.update({"light_angle_deg": self.light_angle_deg % 360,
                      "distance_px": self.distance, "offset_xy": self.shadow_offset()})
        return u

PRESETS = {
    # sticker: offset outer stroke around chroma-keyed facecam
    "sticker": Effect("stroke", "outer", 10, Fill("color", (255, 255, 255, 255)),
                      offset=6, offset_quality="accurate", anti_alias=True),
    "neon_glow": Effect("glow", "outer", 32, Fill("color", (0, 255, 140, 255)),
                        blur="dual_kawase", intensity=1.6),
    "inner_glow": Effect("glow", "inner", 24, Fill("color", (255, 255, 255, 200)),
                         blur="triangular", intensity=1.2, ignore_source_border=True),
    "floating": Effect("shadow", "outer", 24, Fill("color", (0, 0, 0, 180)),
                       blur="dual_kawase", intensity=1.0,
                       light_angle_deg=45, distance=18),
    "cutout": Effect("shadow", "inner", 20, Fill("color", (0, 0, 0, 200)),
                     blur="triangular", intensity=1.1,
                     light_angle_deg=45, distance=10, ignore_source_border=True),
    "outline_text": Effect("stroke", "outer", 4, Fill("color", (0, 0, 0, 255)),
                           offset=0, anti_alias=True),
}

def stack_plan(effects, canvas_w=None, canvas_h=None) -> dict:
    """Compose several effects (e.g. inner+outer glow, stroke+shadow):
    union padding, back-to-front layers, total cost. Deterministic."""
    effects = [e.validate() for e in effects]
    pad = {"left": 0, "right": 0, "top": 0, "bottom": 0}
    for e in effects:
        for k, v in e.padding().items(): pad[k] = max(pad[k], v)
    # outer effects behind source (in given order), then source, then inner
    layers = ([f"{e.kind}_effect" for e in effects
               if e.mode == "filter" and e.position == "outer"]
              + (["source"] if any(e.mode == "filter" for e in effects) else [])
              + [f"{e.kind}_effect" for e in effects
                 if e.mode == "filter" and e.position == "inner"]
              + [f"{e.kind}_effect" for e in effects if e.mode == "source"])
    plan = {"padding": pad, "layer_order": layers,
            "effects": [e.uniforms() for e in effects],
            "total_samples": sum(e.sample_cost()["samples"] for e in effects)}
    if canvas_w and canvas_h:
        plan["expanded_canvas"] = [canvas_w + pad["left"] + pad["right"],
                                   canvas_h + pad["top"] + pad["bottom"]]
    return plan

def diagnose(effects, mask_coverage: float, canvas_padding: dict | None = None) -> dict:
    """Self-check: empty/full mask, clipping, no-op effects. Never mutates."""
    fixes = []
    if mask_coverage <= 0: fixes.append("mask_empty: nothing to stroke/glow/shadow")
    if mask_coverage >= 1: fixes.append("mask_full: no edge inside canvas; add padding or key the source")
    for e in effects:
        e.validate()
        if e.size == 0: fixes.append(f"{e.kind}: size 0 is a no-op")
        if canvas_padding is not None:   # {} means no padding, not "not told"
            need = e.padding()
            short = [k for k in need if canvas_padding.get(k, 0) < need[k]]
            if short: fixes.append(f"{e.kind}: clipped on {','.join(short)}; padding {need}")
        if e.infill and e.mode != "source":
            fixes.append(f"{e.kind}: infill only applies in source mode")
    return {"ok": not fixes, "fixes": fixes}
