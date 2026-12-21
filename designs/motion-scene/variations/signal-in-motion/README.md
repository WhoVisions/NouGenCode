# Universal Motion-Graphics Scene Template

Built 2026-12-14 from Dave pasted template. Deterministic 1920x1080 HTML/SVG scene, all motion a pure function of t in [0,1].

## Use
- Open `index.html?t=0.65` to scrub at a progress point, add `&clean` to hide scrub UI.
- `window.__setProgress(t)` sets the exact frame. Same t, same frame.
- Edit only the CONFIG object at the top of the script: kicker, title, subline, chips, palette, fonts, durationMs, fps, particleCount, seed.
- Fonts are self-hosted in `fonts/` (Syne, Space Grotesk, JetBrains Mono, Orbitron, Michroma). No CDN at render time.
- Default content is NouGen News style with generic labels only, no personal name in UI. Palette canon: obsidian #05050A, purple #7C3AED, neon green #39FF88, gold #CFAF5A, ink #EDEDED.

## Eight instruments
01 Text Animator per-character spring stagger. 02 Trim Paths SVG stroke draw-on rings. 03 Repeater 12 radial copies from one path. 04 Track Matte subline revealed by stationary clip window. 05 Physical Bloom layered blur, opacity quarters as radius doubles. 06 Expressions seeded wiggle, loop-pulse, spring, inertia, no Math.random in render path. 07 Adjustment seeded canvas grain, scanlines, vignette. 08 Graph Easing named tokens, linear banned.

Material: frosted glass panel with backdrop blur and specular edge, perspective floor grid with glowing horizon, counter-rotating orbital HUD rings, depth particles, living chrome status bar, side rails, tick strip, corner brackets, left-anchored mixed type, depth entrances with overshoot.

## Render
`node render.mjs` renders stills at t 0.35, 0.65, 0.9, then frames at CONFIG fps for CONFIG duration, assembled with ffmpeg to H.264 yuv420p MP4. Sequential one page via CDP against Remotion chrome-headless-shell, resumable (skips existing frames, `--force` to redo, `--stills-only` for stills, `--out`, `--fps`, `--scene`), retry 3 per shot, fonts ready plus double rAF before every screenshot, font check per CONFIG role, JS error report with zero as the bar.

Dave reference renderer saved verbatim as `reference-render.py` 2026-12-14. Its strengths adopted into render.mjs: determinism hash check (t 0.65, away t 0.2, t 0.65 again, md5 must match, exit 2 on mismatch), per-role font report, still naming `stills/still-t35.png` with legacy `still-t0.35.png` copy kept, `render-report.json` with still md5s, fonts, determinism, video md5, js_errors. Scene exposes `window.__config` alias beside `window.__CONFIG` for reference compatibility. Gap plain: Playwright lane not runnable on this box, no `~/.cache/ms-playwright/chromium-1255` and no playwright module, so Remotion chrome-headless-shell remains the working lane, add and amend not replace. Verified 2026-12-14 stills-only force run: determinism MATCH 630198fa8e951b66525697d3c077ba88 both shots, JS errors 0, five font roles loaded true.

## Variations
Swap CONFIG only: product launch, event title, stream overlay, chapter card, stat reveal, hierarchy diagram, quote card. Instruments and material stay.
