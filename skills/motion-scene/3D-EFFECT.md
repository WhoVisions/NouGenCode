# 3D Effect — native

Provenance: OBS Forum resource `3d-effect.1692` (exeldro). Reversed from the
public feature description only — donor not downloaded, installed, or copied.

Invariants in `native/effect3d.py` (26 tests):
- Per-source effect: Mode (perspective/orthographic), Field of View,
  Rotation X/Y/Z (donor limit -180..180 enforced), Position X/Y/Z,
  Scale X/Y in donor percent convention; shear added (user-requested).
- Deterministic corner projection (scale→shear→rotX→rotY→rotZ→translate→
  perspective divide) + 3x3 homography host applies in OBS/NouGenStream/CSS.
  Camera-plane guard: corner at/behind focal plane raises, never NaNs.
- Presets: keystone_fix (whiteboard), tilt L/R, floor/ceiling, ortho_iso,
  spin-in/out (forum Move-Value recipe, native).
- Tweening built in (donor needs external Move Value): easings +
  shortest-path angles across the ±180 seam.
- Diagnostics fix list, never mutates: bounds overflow, backface mirror,
  edge-on collapse, filter-order (last), AA supersample factor from area
  ratio, 0.5px UV inset/premultiply white-edge-bleed guard.

JS engine (lane report 2026-12-21, folded into this PR):
- `native/fx-3d-engine.js` + `native/fx-3d-controller.html`, spec
  `FX-3D-ENGINE.md` (incl. QMatrix4x4 composer spec, spec-only).
- window.NouGen3D.set / fromConfig / loadConfig (fx_3d.json) on
  #show #term #chat #lower; presets flat/cockpit/isometric(±45)/
  coin-flip/card-tilt/idle-float; GPU transform only.
- 23 JS tests; 49/49 total with the Python core.
