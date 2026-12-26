# Motion Effect — native

Provenance: OBS Forum resource `motion-effect.668` (CatxFish). Reversed
from the public feature description only — donor not downloaded,
installed, or copied.

Invariants in `native/motion_effect.py` (29 tests):

- **Motion transition** — animate every source across a scene switch:
  in both scenes → transform animation; only in previous → zoom out
  (shrink to center + fade); only in next → zoom in (grow from center).
  `plan_transition(prev, next)` → specs, `sample_transition(specs, t)`.
- **Curve path (transition)** — different acceleration/easing on X vs Y
  bends the straight line into an arc (`easing_x/easing_y`, `accel_x/y`).
- **Donor restrictions as diagnostics** — bounding box must be
  `"no-bound"`, same source may not appear twice in one scene.
  `diagnose_transition()` returns a fix list; `strict=True` raises.
- **Motion filter** — animate one source inside a scene. Filter lives on
  the scene (item position is held by the scene), picks a source, tweens
  to destination position + scale. Forward/Backward preview (`preview(t)`,
  pure), hotkey toggle, one-way + round-trip in one filter, scene-switch
  trigger, acceleration option, negative start positions allowed.
- **Bezier curve path (filter)** — two control points; reverse leg swaps
  them so the return rides the same curve backwards.
- Deterministic/host-applied: no wall clock, caller passes `t`/elapsed ms,
  engine emits transforms, OBS/NouGenStream applies. Opacity/rotation
  interpolation + presets (`linear/curve_arc/smooth/snap`) are native
  extensions.

Every trigger needs the host's clock (`now_ms`). Turning round part way starts
from the current position and goes straight back in the matching share of the time.
