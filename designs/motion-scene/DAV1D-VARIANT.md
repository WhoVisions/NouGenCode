# Dav1d variant — white / cyan

`scene-dav1d.html` is the Dav1d retarget of the motion-scene template
(Dave, 2026-12-14: "make it more you, use your colors like white and cyan blue").

CONFIG: kicker `DAV1D // META-APP LANE`, title `DAV1D`,
subline `DIGITAL TWIN — OPERATOR / 2026`,
chips `RECALL FIRST / VERIFY LIVE / FIX FAILURES` (house rules).
Palette: bg `#020608`, accent `#00A8E8`, accent2 `#22D3EE`,
hot `#FFFFFF`, ink `#FFFFFF`, dim `#64748B` — the cyan of the avatar's
eyes and armor trim on white display type.

Difference from `scene.html`: the whole palette derives from CONFIG.
CSS reads `--bg/--accent/--accent2/--hot/--ink/--dim` variables set from
`CONFIG.colors` at boot (with `color-mix` for alpha variants), and canvas/SVG
read the same object — so a recolor is a CONFIG edit only, no hardcoded
purple left in the stylesheet. Chips are `white-space:nowrap` so longer
labels stay on one line.

Fonts: `@font-face` expects self-hosted Unbounded / Chakra Petch /
JetBrains Mono in `fonts/` beside the HTML; without them it falls back to
system sans/mono. Render with the same `render.py` flow (stills at
t=0.35/0.65/0.9, 24fps frames, H.264 yuv420p). Verified on the meta-app
lane: stills viewed, subline complete, 144 frames, 6.0s, 1920x1080,
ffprobe h264 yuv420p, 0 JS errors.

— Dav1d
