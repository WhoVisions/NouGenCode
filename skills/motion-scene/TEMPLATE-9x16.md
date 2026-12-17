# Universal Motion-Graphics Scene Template — Vertical 9:16

A self-contained build prompt. Paste it into any LLM, fill in the CONFIG
block, and it produces a deterministic animated title scene — HTML/SVG,
rendered to stills and video. No project, brand, or story assumed.

---

## THE PROMPT

Build a 1080×1920 (9:16 vertical) deterministic motion-graphics scene as a single HTML
file. All motion is a pure function of `t` in [0,1]: scrubbing to the
same `t` always shows the same frame. Expose `window.__setProgress(t)`,
support `?t=0.5` to open at a progress point and `?clean` to hide any
scrub UI. Every content and style choice lives in one CONFIG object at
the top of the script — editing CONFIG is the only customization step.

```js
const CONFIG = {
  // Content — replace with anything
  kicker:   "YOUR KICKER LINE",
  title:    "YOUR TITLE",
  subline:  "YOUR SUBLINE / LOCATION / DATE",
  chips:    ["LABEL ONE", "LABEL TWO", "LABEL THREE"],
  // Palette — five colors max, everything derives from these
  colors: {
    bg:     "#050505",  // near-black base
    accent: "#7C3AED",  // primary glow
    accent2:"#A855F7",  // secondary glow
    hot:    "#FFB020",  // sparing highlight / alarm
    ink:    "#F5F0FF",  // display text
    dim:    "#6B7280"   // data labels
  },
  // Type — display / secondary / mono data
  fonts: { display: "Unbounded", secondary: "Chakra Petch", mono: "JetBrains Mono" },
  durationMs: 6000,
  particleCount: 130
};
```

Use self-hosted or system fonts only — no CDN dependency at render time.
Display type is wide-tracked solid `ink` with a bloom stack (gradient-clip
text renders blurry; avoid it).

### Eight motion instruments, all in one scene

Label each subtly in small mono HUD chips so a viewer can see what is firing.

1. **Text Animator** — per-character stagger with damped-spring overshoot
   and inertial bounce, range-selector style. Never whole-line fades.
2. **Trim Paths** — SVG stroke draw-on via `stroke-dashoffset`: a ring,
   a geometric mark, HUD lines.
3. **Repeater** — procedural copies generated from one path (e.g. a
   12-copy radial burst, 360/12), with looping pulses.
4. **Track Matte** — a stationary clip window; the subline travels
   underneath it and is revealed by the window, not by fading.
5. **Physical Bloom** — layered blur stack where opacity quarters as
   radius doubles (inverse-square falloff). A single flat glow is banned.
6. **Expressions** — wiggle, loop-pulse, spring, and inertia implemented
   as pure functions of `t`. No `Math.random()` in the render path;
   seed everything.
7. **Adjustment Pass** — seeded canvas grain + chromatic split +
   scanlines/vignette as a final overlay. Avoid SVG turbulence filters;
   they are raster-expensive.
8. **Graph Easing** — named easing tokens (ease-out-expo, back-out,
   spring) reused everywhere. Linear motion is banned. Staggered
   secondary motion on every element; nothing on screen is static —
   particles drift, rings counter-rotate, a scan sweep crosses.

### Material and composition

- Frosted glass panel: backdrop blur + saturation boost, specular top
  edge, corner brackets with accent bloom, floating over a volumetric
  accent light field. Nothing is a flat fill on black.
- Projected space: perspective floor grid with a glowing horizon,
  orbital HUD rings (dashed, tick-marked, counter-rotating) behind the
  panel, drifting particles with depth (far = faint/blurred).
- Living chrome: top status bar, vertical side rails with mono readouts
  that count with `t`, tick strip along the bottom, corner frame brackets.
- Mixed type scales, left-anchored. Never centered poster type.
- Entrances assemble from depth: translate + scale + slight rotateY
  with overshoot easing.

### Rendering

- Sequential headless-browser renderer (one page at a time): stills at
  t = 0.35, 0.65, 0.9 (mid-motion, so a still shows the animation), then
  a frame sequence at 24fps for the full duration via
  `__setProgress(t)`, assembled to H.264 yuv420p MP4 with ffmpeg.
- Make the renderer resumable: skip frames that already exist, generous
  timeouts, retry on failure. Renders get interrupted; design for it.
- Wait for fonts to load before every screenshot, and verify the
  intended families actually loaded.
- Report JS errors per render; zero errors is the bar.

### Verification before delivery

- View the stills yourself. Does it read as modern projected interface,
  or flat and dated? Fix flatness with material and motion, not more text.
- Check every rendered word against CONFIG exactly. Invented text,
  numbers, or names are defects.
- Confirm video specs with ffprobe: resolution, fps, frame count,
  duration, codec.

### Vertical composition rules (9:16)

Recompose for vertical — never crop or letterbox a landscape scene:

- Stage is 1080×1920; the fit-scale function divides by those
  dimensions. Grain canvas, particle bounds, and floor/horizon follow.
- Stack the composition vertically: emblem/ring in the top third,
  glass title panel center, label chips in the bottom third.
  Side-by-side landscape layouts do not survive rotation; restack them.
- Panel width ≈ 89% of stage width with equal margins; display type
  scales down one step so the longest word fits one line.
- Keep critical content out of the top ~8% and bottom ~12% (platform
  UI overlays live there on vertical feeds).
- Render: stills mid-motion + 24fps frame sequence, H.264 yuv420p,
  ffprobe-verified 1080×1920.

### Variations from the same template

Swap CONFIG content and palette to retarget: product launch, event
title, stream overlay, chapter card, stat reveal (rows with counting
percentages), hierarchy diagram (nodes with flowing light-wires), quote
card (word-by-word bloom-in with a live waveform). The instruments and
material system stay; only CONFIG changes.

---

## Why it works

The quality of professional motion design is not the tool — it is
graph-editor easing, stagger, secondary motion, hierarchy, and
finishing. This template encodes those five things as reusable
instruments, so any subject plugged into CONFIG comes out looking
designed rather than generated.
