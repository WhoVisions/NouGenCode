# motion-scene

Deterministic motion-graphics title scene template (HTML/SVG/canvas). All motion is a pure
function of `t` in [0,1]; `window.__setProgress(t)`, `?t=0.5`, `?clean`. Every content/style
choice lives in the `CONFIG` object at the top of `scene.html`.

- `scene.html` 1920x1080 landscape. `make_vertical.py` derives `scene_v.html` (1080x1920, 9:16
  recomposed, not cropped; top 8% / bottom 12% kept clear).
- `render.py` / `render_v.py`: sequential, resumable renderer (stills at t=0.35/0.65/0.9, then 24fps
  frames, H.264 yuv420p via ffmpeg). `python render.py [stills|frames|video|all]`.
  Set `MOTION_CHROMIUM` to a Chromium executable if Playwright's pinned build is not installed.
- Fonts: system families only (no CDN). Defaults Segoe UI Black / Semibold / Consolas; swap
  `CONFIG.fonts` or add `@font-face` for Unbounded / Chakra Petch / JetBrains Mono.
- Delete `out/frames` (or `out_v/frames`) before re-rendering after a change.

## Node/CDP renderer (no Playwright)
`node render.mjs [--vertical] [--stills] [--no-video]` drives Chrome over the DevTools protocol
(one page, `__setProgress(t)`, PNG screenshots, resumable, 3 retries, ffmpeg to H.264 yuv420p).
Finds Chrome via `CHROME_BIN`, else Playwright's Chromium or system Chrome/Edge. Verifies fonts via
`window.__fontsReady()` and exits non-zero on any JS error. Frames span t=0..1 inclusive.
Vertical needs `python make_vertical.py` first. Output: `out_cdp/` and `out_cdp_v/`.

## Beats and recolor variants

Workflow lessons absorbed from the Dec 14 2026 video-editing reviews: lock structure early, make changes at
the lowest level, and never re-render what did not change.

- `CONFIG.beats` splits the 6 s scene into t-ranges (build / title / detail / hold). Because every pixel is a
  pure function of `t`, per-beat clips are byte-identical to a monolithic render (checked on frames 10/50/90/130).
- `python render.py beats [--palette sky] [--force title]` renders each beat as its own clip, keyed by a hash of
  `scene.html` + palette + range. Unchanged beats are reused; `--force <id>` re-renders one. Clips are concatenated
  with `-c copy` into `out/scene[.<palette>].mp4`.
- `python render.py verify [--palette sky]` is the independent check: frame counts per beat, no near-blank frames,
  no duplicate consecutive frames. Exits non-zero on failure.
- `?palette=sky|ember|mint` (or `--palette`) recolors without touching motion: one edit, several A/B variants.
  Add palettes in `CONFIG.palettes`.
- `render_v.py` takes the same flags (regenerate with `make_vertical.py`).

