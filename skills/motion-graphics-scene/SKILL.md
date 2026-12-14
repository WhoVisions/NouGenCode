# Motion-Graphics Scene Template

Dave's universal build prompt, filed 2026-12-14 with a working implementation.
Canonical implementation: `~/workspace/motion-template/` (`scene.html`, `render.mjs`,
self-hosted `fonts/`, demo renders). Deliverables of the demo build:
`~/workspace/your_files/motion-template/`. Cross-reference: the motion-graphics
library in `ai-video-editing` — this skill is the deterministic scene instrument
that library's templates should be built with.

## The contract

- One HTML file, 1920×1080, deterministic: all motion is a pure function of
  `t ∈ [0,1]`. Scrubbing to the same `t` always shows the same frame.
- Expose `window.__setProgress(t)`; support `?t=0.5` to open at a progress
  point and `?clean` to hide scrub UI.
- Every content and style choice lives in one `CONFIG` object at the top of the
  script. Editing CONFIG is the only customization step:

```js
const CONFIG = {
  kicker:   "YOUR KICKER LINE",
  title:    "YOUR TITLE",
  subline:  "YOUR SUBLINE / LOCATION / DATE",
  chips:    ["LABEL ONE", "LABEL TWO", "LABEL THREE"],
  colors: {           // five-ish colors max, everything derives from these
    bg:"#050505", accent:"#7C3AED", accent2:"#A855F7",
    hot:"#FFB020", ink:"#F5F0FF", dim:"#6B7280"
  },
  fonts: { display:"Unbounded", secondary:"Chakra Petch", mono:"JetBrains Mono" },
  durationMs: 6000,
  particleCount: 130
};
```

- Self-hosted or system fonts only — no CDN dependency at render time. The
  implementation ships Unbounded, Chakra Petch, and JetBrains Mono TTFs in
  `fonts/` beside the HTML.
- Display type is wide-tracked solid ink with a bloom stack. Gradient-clip
  text renders blurry; avoid it.

## Eight motion instruments, all in one scene

Label each subtly in small mono HUD chips so a viewer can see what is firing
(the implementation lights each label as its instrument runs).

1. **Text Animator** — per-character stagger with damped-spring overshoot and
   inertial bounce, range-selector style. Never whole-line fades.
2. **Trim Paths** — SVG stroke draw-on via `stroke-dashoffset`: a ring, a
   geometric mark, HUD lines.
3. **Repeater** — procedural copies generated from one path (e.g. a 12-copy
   radial burst, 360/12), with looping pulses.
4. **Track Matte** — a stationary clip window; the subline travels underneath
   it and is revealed by the window, not by fading. Size the window and the
   travel distance to the actual text width — a too-narrow matte clips the
   tail of the subline (caught in the demo build: "MIAMI / 2" for 2026).
5. **Physical Bloom** — layered blur stack where opacity quarters as radius
   doubles (inverse-square falloff). A single flat glow is banned.
6. **Expressions** — wiggle, loop-pulse, spring, and inertia as pure functions
   of `t`. No `Math.random()` in the render path; seed everything
   (mulberry32 in the implementation).
7. **Adjustment Pass** — seeded canvas grain + chromatic split +
   scanlines/vignette as a final overlay. Avoid SVG turbulence filters; they
   are raster-expensive. Keep the grain canvas small (480×270 upscaled is
   plenty) — full-res grain makes frame capture crawl.
8. **Graph Easing** — named easing tokens (ease-out-expo, back-out, spring)
   reused everywhere. Linear motion is banned. Staggered secondary motion on
   every element; nothing on screen is static — particles drift, rings
   counter-rotate, a scan sweep crosses.

## Material and composition

- Frosted glass panel: backdrop blur + saturation boost, specular top edge,
  corner brackets with accent bloom, floating over a volumetric accent light
  field. Nothing is a flat fill on black.
- Projected space: perspective floor grid with a glowing horizon, orbital HUD
  rings (dashed, tick-marked, counter-rotating) behind the panel, drifting
  particles with depth (far = faint/blurred).
- Living chrome: top status bar, vertical side rails with mono readouts that
  count with `t`, tick strip along the bottom, corner frame brackets.
- Mixed type scales, left-anchored. Never centered poster type.
- Entrances assemble from depth: translate + scale + slight rotateY with
  overshoot easing.

## Rendering

- Sequential headless-browser renderer, one page at a time: stills at
  `t = 0.35, 0.65, 0.9` (mid-motion, so a still shows the animation), then a
  frame sequence at 24fps for the full duration via `__setProgress(t)`,
  assembled to H.264 yuv420p MP4 with ffmpeg.
- Make the renderer resumable: skip frames that already exist, generous
  timeouts, retry on failure. Renders get interrupted; design for it.
- Wait for fonts to load before every screenshot, and verify the intended
  families actually loaded (`document.fonts.check` per family).
- Report JS errors per render; zero errors is the bar.
- On this box `/opt/meta-chromium/chrome` refuses to start headless
  ("Hatch WebGL domain policy is required"). The working browser is
  chrome-headless-shell, installed in `~/workspace/motion-template/` via
  `npx -y @puppeteer/browsers install chrome-headless-shell@stable`;
  `render.mjs` drives it over CDP with Node's built-in WebSocket, no
  puppeteer dependency. `CHROME_BIN` overrides the binary.
- Capture frames as JPEG (quality ~93), stills as PNG — PNG frames roughly
  double render time. JPEG input is full-range, so convert on assembly or the
  MP4 lands as yuvj420p instead of yuv420p:
  `ffmpeg -framerate 24 -i frames/frame-%04d.jpg -vf "scale=in_range=full:out_range=tv,format=yuv420p" -c:v libx264 -crf 17 -movflags +faststart out.mp4`
- Budget ~4 minutes for 144 frames on this box; backdrop blur is the cost.

## Verification before delivery

- View the stills yourself. Does it read as modern projected interface, or
  flat and dated? Fix flatness with material and motion, not more text.
- Check every rendered word against CONFIG exactly. Invented text, numbers,
  or names are defects. (HUD readouts that count with `t` and the instrument
  labels are the sanctioned exceptions.)
- Confirm video specs with ffprobe: resolution, fps, frame count, duration,
  codec, pix_fmt.

## Variations from the same template

Swap CONFIG content and palette to retarget: product launch, event title,
stream overlay, chapter card, stat reveal (rows with counting percentages),
hierarchy diagram (nodes with flowing light-wires), quote card (word-by-word
bloom-in with a live waveform). The instruments and material system stay;
only CONFIG changes. A variation that needs new layout gets its own scene file
beside `scene.html`, never a silent edit to the template.

## Why it works

The quality of professional motion design is not the tool — it is
graph-editor easing, stagger, secondary motion, hierarchy, and finishing.
This template encodes those five things as reusable instruments, so any
subject plugged into CONFIG comes out looking designed rather than generated.

## Demo build record (2026-12-14)

CONFIG: kicker "MOTION SYSTEM // TEMPLATE 01", title "NOUGEN", subline
"PROJECTED INTERFACE — MIAMI / 2026", chips TEXT ANIMATOR / TRIM PATHS /
REPEATER, purple/gold palette as above. Rendered stills at t=0.35/0.65/0.9
plus 144 frames → `nougen-motion-template.mp4` (1920×1080, 24fps, 6.0s,
H.264 yuv420p, ffprobe-verified), zero JS errors, all three font families
verified loaded. Subline matte clipping and right-rail/instrument-chip
overlap were caught on the stills and fixed before the frame render.

## Live counterpart: OBS Stroke Glow Shadow

Dave flagged 2026-12-14: https://obsproject.com/forum/resources/stroke-glow-shadow.1800/
(FiniteSingularity; OBS 28/29/30, Windows/macOS/Linux). Stroke, glow, and drop
shadow around any masked source — chroma-keyed facecam to native text — inner
or outer, solid color or another source as fill, as inline filters or separate
sources. This is the live-stream version of this template's Physical Bloom and
corner-bracket stroke language: cyan outer glow + white stroke on the facecam
matches the Dav1d variant palette, and the sticker-offset stroke is the
facecam treatment to reach for in OBS scenes. Glow blur types: Triangular
(tighter, accurate) vs Dual Kawase (efficient, diffuse) — Kawase for live
perf, Triangular for recorded polish.

## Live counterpart: OBS 3D Effect

Dave flagged 2026-12-14: https://obsproject.com/forum/resources/3d-effect.1692/
(exeldro; ~4.83/5). Filter that rotates a source around three axes, moves it
on three axes, scales on two, perspective or orthographic mode with FOV —
the live version of this template's assemble-from-depth entrance (translate +
scale + rotateY) and perspective floor. It is static by itself; animate it
with the Move Value filter (e.g. Rotation Y + scale keyframed with easing)
for panel swing-ins. Pairing for the Dav1d look in OBS: 3D Effect slight
Rotation Y on the overlay/panel + Stroke Glow Shadow cyan outer glow and
white stroke on the facecam = the projected-interface scene, live. Caveats
from the forum: no anti-aliasing/supersampling yet (edges can alias at
steep angles), corner-pin fitting is not its job (use a corner-pin shader),
and filter order matters — put it late in the chain.

## Live counterpart: OBS Image Reaction

Dave flagged 2026-12-14: https://obsproject.com/forum/resources/image-reaction.1342/
(v1.4; ~4.8/5). A source, not a filter: two images, swaps between them by
audio volume — the PNGTuber mechanism. For Dav1d: idle hero frame / talking
hero frame reacting to voice, layered with Stroke Glow Shadow (cyan glow,
white stroke) and 3D Effect (slight Rotation Y) for a reactive Dav1d overlay
that matches the motion-scene palette. Caveat: a Nov 2026 review reports it
broke on OBS 33.0.1 — check OBS version before building a scene on it.

## Live counterpart: OBS Source Switcher

Dave flagged 2026-12-14: https://obsproject.com/forum/resources/source-switcher.941/
(~4.08/5). A source that switches between a list of sources on hotkeys, time,
or media state (e.g. advance when a clip ends). Use with this template:
rotate title-card variants / B-roll / overlay states on a timer or hotkey,
or chain the 6s motion scene into the next source on media-ended. Caveats
from reviews: a bit buggy, fade transitions can misbehave on short clips,
source names are typed exactly (no picker).

## Dav1d reactive frames (2026-12-14)

Idle + talking bust frames generated for Image Reaction: hero alone, long
dreadlocks, goatee, glowing cyan eyes, white/black armor with cyan trim,
green-screen originals keyed to transparent PNGs
(`dav1d-idle.png` / `dav1d-talking.png`, deliverables in
`~/workspace/your_files/motion-template/`). Same pose/armor across both so
the swap is clean; mouth closed vs open mid-speech.

## Live counterpart: OBS Transition Table

Dave flagged 2026-12-14: https://obsproject.com/forum/resources/transition-table.1174/
(exeldro, v0.3.1, ~4.71/5). Tools-menu table assigning a transition +
duration per from-scene/to-scene pair (Any allowed), overriding the global
transition. The choreography layer for the stack: Intro -> Gameplay uses the
motion scene as a stinger, Gameplay -> BRB a slow fade, Any -> Dav1d cam a
Move transition, each pair its own timing. Caveat from reviews: one report
of it breaking existing Transition Overrides (durations reset, stale deleted
transition lingering in the list) — back up the scene collection before
installing.
