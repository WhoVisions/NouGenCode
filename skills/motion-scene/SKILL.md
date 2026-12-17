---
name: motion-scene
description: After Effects motion-design instruments rebuilt natively in HTML/SVG deterministic render(t) scenes — text animator stagger, trim paths, repeater, track matte, physical bloom, expressions, adjustment finishing, graph-editor easing. Use for Veilverse gfx/title/stat/quote motion work. 2185 holographic glass, never 1985 flat.
---

# AE Motion Instruments (native steal)

Research: `~/workspace/after-effects-research/after-effects-editing-research-2026-12-14.md`
Proof scene: `~/workspace/veilverse-gfx/ae-steal.html` (+ renders/ae-steal.mp4,
6s 1920×1080 24fps, zero JS errors, Dave-approved "super clean" 2026-12-14).
System conventions: `~/workspace/veilverse-gfx/README.md` — deterministic
render(t) t∈[0,1], CONFIG object, ?clean/?t=, window.__setProgress,
locked palette (#050505, violet #A855F7/#8B5CF6, amber #FFB020, bone #EDE6F7),
self-hosted fonts, sequential Playwright render (RAM-tight box).

## The eight instruments

1. **Text Animator** — per-character stagger, range-selector style;
   damped-spring overshoot + inertial bounce. Never whole-line fades.
2. **Trim Paths** — SVG stroke draw-on via stroke-dashoffset (rings,
   glyphs, HUD lines).
3. **Repeater** — procedural copies from one path (radial burst =
   360/n), loopOut pulses.
4. **Track Matte** — stationary clip window, content travels under it.
5. **Physical Bloom** — layered blur stack, opacity quartering as radius
   doubles (inverse-square falloff). Flat single glow is 1985.
6. **Expressions** — wiggle / loopPulse / spring / inertia as pure
   functions of t; scrubbing to same t = same frame.
7. **Adjustment Pass** — seeded canvas grain + chromatic split +
   scanlines/vignette overlay (not feTurbulence; raster cost).
8. **Graph Easing** — named easing tokens; linear motion banned.
   Staggered secondary motion on everything; nothing static.

## Quality rules (Dave)

- 2185, not 1985: glass UI, holographic, more motion. Flat fills and
  poster type fail review.
- Bone display type + bloom stack beats gradient-clip text (renders
  blurry violet — measured in proof).
- Verify stills visually mid-motion (t≈0.35/0.65/0.9) before delivery;
  check rendered text for invented canon.
- Renderer must be resumable under load (skip existing frames, long
  timeouts, retry) — VM swaps mid-render are normal here.
- AE itself cannot run on this Linux VM; if Dave ever wants real AE it
  lives on blade1tb, his explicit call, free-plan rule applies.


## Canonical template

The runnable scene + renderers live in Who-Visions/nougendesign
`designs/motion-scene/` (PR #35). This skill is the instrument
knowledge; TEMPLATE-16x9.md / TEMPLATE-9x16.md beside it are the
IP-free universal build prompts.
