# Zoom to Mouse — native

Provenance: OBS Forum resource `zoom-to-mouse-pro.2646` (realTimexo; based on
BlankSourceCode's classic OBS Zoom to Mouse). Reversed from the public feature
description only — donor not downloaded, installed, or copied.

Invariants in `native/zoom_to_mouse.py` (24 tests):
- 3 zoom levels (1.5x/2x/3x) hotkeys + single-button cycle off→L1→L2→L3→off,
  smooth re-target (center kept, smoothstep ease).
- Freeze view: locks camera position, keeps zoom level.
- Presets (coding/gaming/presentation): levels, follow speed, margin, deadzone.
- Per-scene memory of last zoom level.
- Smart follow: outer-margin gate + deadzone jitter lock + speed-limited approach,
  center clamped so crop never leaves source.
- Self-healing diagnostics: per-scene display-capture presence + transform fit,
  returns fix list, never mutates.
- Deterministic crop transform (x/y/w/h + scale) host applies in OBS/NouGenStream.

For the eased scale, pass `transform(w, h, ms)` the time since the last zoom change.
