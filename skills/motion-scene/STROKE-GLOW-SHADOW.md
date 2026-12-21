# Stroke / Glow / Shadow — native

Provenance: OBS Forum resource `stroke-glow-shadow.1800`
(FiniteSingularity), public feature description only. Donor not
downloaded, copied, installed, or depended on.

Native module: `native/stroke_glow_shadow.py` — pure deterministic
planning math over a signed-distance mask (positive = outside the mask,
negative = inside, px). Host (OBS script / NouGenStream / WebGL /
Remotion) supplies the mask and applies the plan/uniforms.

## Invariants reversed

- Three effects on any masked source (chroma-keyed facecam → text):
  **stroke** (line of `size` px at `offset` px from mask edge),
  **glow** (feathered stroke, `size` + `intensity`),
  **shadow** (offset drop shadow: `size` feather, `intensity`,
  `light_angle_deg`, `distance`).
- **Inner vs outer** for all three: outer drawn from mask edge outward
  (behind source), inner from edge inward over the source.
- **Fill**: solid RGBA color (alpha = opacity) or another source/scene.
- **Filter vs source mode**: filter composites effect+source (transform
  together); source mode draws effect alone from another source's mask
  (own layering/blending/filters, original untouched).
- Stroke: **offset quality** fast (approx) vs accurate (two-pass,
  double texture samples); **anti-alias** 1px smooth edges.
- Glow/shadow **blur**: triangular (accurate, tighter, less diffuse)
  vs dual Kawase (efficient, more spread) — cost model included.
- **Intensity**: higher = brighter/stronger, less feathering.
- Options: **infill** (outer, source mode: fill area behind source;
  sticker look at zero offset), **ignore source border** (inner:
  suppress where mask meets source edge).
- Canvas **padding** per side so outer effects never clip; shadow
  padding is directional (angle + distance). Inner needs none.
- **Stacking**: `stack_plan` composes effects (inner+outer glow,
  stroke+shadow) — union padding, back-to-front layers, total cost.
- **Diagnostics**: empty/full mask, clipping vs supplied padding,
  zero-size no-op, infill outside source mode.
- Presets: `sticker`, `neon_glow`, `inner_glow`, `floating`,
  `cutout`, `outline_text`.

## Use

```python
from stroke_glow_shadow import PRESETS, stack_plan, diagnose
plan = stack_plan([PRESETS["floating"], PRESETS["sticker"]], 1920, 1080)
# plan["padding"], plan["expanded_canvas"], plan["layer_order"],
# plan["effects"][i] = deterministic host uniforms
alpha = PRESETS["neon_glow"].alpha_at(d)   # d = signed distance px
```

Tests: `native/tests/test_stroke_glow_shadow.py` — 26/26.
