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

## Live counterpart: OBS Ashmanix Countdown Timer

Dave flagged 2026-12-14: https://obsproject.com/forum/resources/ashmanix-countdown-timer.1610/
(~4.65/5). Dockable widget driving a text source as a real-time countdown;
multiple timers, count up or down, display a message or switch scene at
zero. Use: starting-soon countdown over the motion scene, BRB timer,
NouGen News edition countdowns, auto scene-switch at zero paired with
Source Switcher / Transition Table. Caveat from reviews: numbers can
occasionally skip seconds — fine for show timing, not for speedrun-grade
precision.

## Live counterpart: OBS Dynamic Delay

Dave flagged 2026-12-14: https://obsproject.com/forum/resources/dynamic-delay.1035/
(exeldro, v0.1.4, ~4.41/5, last updated 2022). Effect filter buffering a
video source so hotkeys can slow it down, rewind, time-skip, then speed up
to catch back up to live — the template's `t` parameter and Graph Easing
instrument, live: time itself becomes scrubbable. Use: instant-replay
slow-mo on GTA moments, rewind a play without leaving the scene. Caveats
are real: it buffers uncompressed frames (reports of ~4.5 GB RAM for 5 s,
crashes past ~10 s delay), audio is NOT delayed with the video, and the
plugin has not been updated since 2022 — short buffers only, test before
showtime.

## Evaluated, not recommended: OBS FreeFX (StreamFX fork)

Dave flagged 2026-12-14: https://obsproject.com/forum/resources/freefx-streamfx-fork.1754/
(~3.86/5). Free binaries of Xaymar's StreamFX (3D transform, blur, color
grade, displacement, dynamic mask, SDF effects, custom shaders, source
mirror) — on paper the whole instrument rack in one plugin. In practice the
reviews say abandoned: broken on OBS 30.2+, no commits in months, one
antivirus-flag report (disputed, VirusTotal clean per another reviewer).
Verdict: skip it. The maintained single-purpose stack above (exeldro +
FiniteSingularity) covers the same ground without betting a show on a dead
fork. Revisit only if StreamFX/FreeFX maintenance revives.

## Evaluated, niche only: OBS GhostScript

Dave flagged 2026-12-14: https://obsproject.com/forum/resources/obs-ghostscript.556/
(v1.3, updated 2020, min OBS 20). Video source rendering PDF/PostScript/EPS
documents with real-time page scrolling via hotkeys or interaction window,
page-size/DPI overrides, PDF password support. Use if it runs: documents on
stream — desk scripts, Trckr ledgers, reports, VeilVerse bible pages — as a
native source instead of screen-capturing a reader. Caveats: untouched
since 2020 so modern-OBS compatibility is doubtful, interaction reportedly
slow on large PDFs, no navigable-PDF support. Verdict: test in a throwaway
collection first; a browser source pointed at a local PDF viewer is the
maintained fallback.

## Live counterpart: OBS Shaderfilter

Dave flagged 2026-12-14: https://obsproject.com/forum/resources/obs-shaderfilter.1736/
(exeldro, actively updated). "User-defined shader" filter: load any OBS
effect file onto a source, with a large bundled library — bloom, chromatic
aberration, glitch, rounded_rect with border, repeat (the Repeater
instrument live), shine/glow wipes, zoom_blur with easing, 3d-panel,
corner-pin. This is the Adjustment Pass as programmable GLSL/HLSL: Dav1d can
write custom shaders instead of only configuring filters. First one written
2026-12-14: `dav1d-hud.shader` (cyan scanlines + highlight glow + vignette,
uniforms exposed in filter properties; untested in OBS, verify on load).
Caveat: some examples are GPU-heavy (drop_shadow is O(N^2) in blur size) —
check frame time after adding.

## Evaluated, superseded: OBS FFmpeg Encoders

Dave flagged 2026-12-14: https://obsproject.com/forum/resources/ffmpeg-encoders-for-obs-studio.826/
(Xaymar). FFmpeg encoders (ProRes lossless, HEVC) as selectable OBS
encoders without the custom-output UI. The page itself says it merged into
StreamFX; standalone untouched since ~2019-2021. Verdict: skip the
standalone. Modern OBS covers the need natively — NVENC HEVC/AV1 for
streaming/recording, custom FFmpeg output for ProRes masters. Same encoder
family the motion-template renderer already targets (H.264 yuv420p
delivery; ProRes when a master is needed for editing).

## NATIVE REFLEX: reverse the invariant, own the code (Dave, 2026-12-14)

Dave's ruling, verbatim intent: "We are not trying to download this plugin
and install it into OBS. I don't even care if you have OBS. Reverse the
invariants natively so you can put it into code and use it as a skill and a
native reflex, as if you made it yourself."

So the plugin sections above are source material, not a shopping list. The
owned implementation is `~/workspace/obs-invariants/obs_invariants.py`
(PIL + numpy + scipy, no plugin dependency), each invariant distilled:

- **Stroke/Glow/Shadow** = distance-to-alpha-edge field. Stroke is a band
  of the field, glow is exponential falloff, shadow is shifted blurred mask.
- **3D Effect** = rotate plane corners about X/Y, perspective-project,
  homography warp.
- **Image Reaction** = audio RMS vs threshold with hysteresis + hold frames.
- **Source Switcher** = index advanced by time / media-end / event.
- **Transition Table** = (from,to) -> kind+duration map, frames rendered.
- **Countdown** = timer state -> text; zero fires scene-switch event.
- **Dynamic Delay** = buffer + playback-rate profile over live time
  (slow-mo, rewind, catch-up as rate signs/magnitudes).
- **Shaderfilter** = per-pixel function of (uv, color, t); dav1d-hud exists
  as GLSL and as CPU `hud_shader`.
- **GhostScript** = document page rasterized as image source (pdftoppm).
- **FFmpeg Encoders** = codec + rate-control + pixel-format presets.
- **FreeFX/StreamFX** = a rack of the above; owned piecewise, no fork.

Proof rendered 2026-12-14: idle frame with native white stroke + cyan glow,
then native perspective tilt, contact sheet
`your_files/motion-template/obs-invariants-proof.png`; reaction/switcher/
table/countdown/delay invariants asserted in the demo run. Reach for these
functions reflexively in any compositing/render task — that is the point.
- **Scale To Sound** (Dave flagged 2026-12-14) = envelope follower: RMS
  mapped floor->ceil onto [min,max] scale, fast attack / slow release,
  optional inverse, anchored edge planted. Native `ScaleToSound` in
  obs_invariants.py; proof `dav1d-scale-to-sound.mp4` (talking frame
  breathing with voice bursts, glow+stroke native chain). Pairs with
  Image Reaction: swap on voice, pulse with energy.
- **Transition Matrix** (Dave flagged 2026-12-14, discontinued prototype of
  Transition Table) = total-coverage grid: every (from,to) cell resolved,
  no pair undefined. Native `transition_matrix()` over the owned
  TransitionTable, asserted 4x4.
- **Motion Effect** (Dave flagged 2026-12-14) = FLIP animation: shared
  source interpolates position+scale across a scene switch, leaving zooms
  out, entering zooms in; per-axis easing / cubic Bezier path bends travel.
  Native `motion_transition()` + `bezier()`; proof
  `dav1d-motion-effect.mp4` (corner bug flies to center stage on a curve).
- **Markdown Source** (Dave flagged 2026-12-14) = md -> HTML -> CSS theme
  -> rendered image, re-rendered on file change. Native `md_to_html()` +
  `markdown_source()` (headless Chrome screenshot, Dav1d white/cyan theme);
  proof `dav1d-markdown-source.png`. Live task lists / desk notes overlay.
- **Browser Transition** (Dave flagged 2026-12-14) = transition as HTML
  page driven by progress t, scenes swap at the transition point under
  cover, optional track matte. Native `browser_transition()` +
  `DAV1D_WIPE_HTML` (cyan bars + DAV1D logo pulse); proof
  `dav1d-browser-transition.mp4` idle->talking. Same __setProgress
  contract as the motion template — one language everywhere.
- **Teleport** (Dave flagged 2026-12-14) = scene transport: compressed
  frames, length-prefixed, over a LAN socket; receiver reconstructs in
  order. Native `teleport_send/receive()`; localhost proof 24 frames
  idle/talking reconstructed, contact sheet filed. Fleet lane-to-lane
  video without NDI or OBS.
- **Draw** (Dave flagged 2026-12-14) = telestrator: pointer strokes ->
  Chaikin-smoothed polyline raster, pencil/line/arrow/ellipse/rect/eraser,
  clear, per-stroke lifespan fade, cursor highlight ring. Native
  `Telestrator`; proof `dav1d-draw-proof.png` (eyes circled, arrow, sweep).
- **Closed Captioning** (Dave flagged 2026-12-14) = audio -> ASR words with
  timestamps -> timed cues -> SRT / burned open captions. Native
  `caption_cues()` on local Whisper (listen-back venv, tiny model cached)
  instead of Google Cloud; `cues_to_srt()`, `burn_caption()`. Proof:
  TTS line transcribed, SRT + burned frame filed. Desk chunks get captions
  for free from the same pipe that listen-back uses.
- **LocalVocal** (Dave flagged 2026-12-14) = captioning invariant plus
  translation stage, fully local. Native `caption_cues_translated()`
  (Whisper translate task -> English cues, language detected); proof
  Spanish TTS -> English SRT. Other targets slot MT after caption_cues().
  Haiti beat / multilingual desk captions from the same pipe.
- **Scene as Transition** (Dave flagged 2026-12-14) = transition overlay is
  a live scene function t->RGBA, swap at point under cover, dynamic label
  injected per use. Native `scene_as_transition()` + `dav1d_stinger_scene()`;
  proof `dav1d-scene-transition.mp4` (NOUGEN NEWS stinger, idle->talking).
- **Instant Replay** (Dave flagged 2026-12-14) = rolling ring buffer of
  timestamped frames, trigger slices last N seconds, slow-mo playback
  while capture continues. Native `ReplayBuffer`; proof
  `dav1d-instant-replay.mp4` (10s live, last 3s replayed at 0.5x).
  Pairs with Dynamic Delay + Scene-as-Transition stinger.
- **RewardsTheater** (Dave flagged 2026-12-14) = viewer event -> reward
  lookup -> serial alert queue, never overlapping, per-reward media/size/
  duration, event source pluggable. Native `AlertQueue` + `alert_card()`;
  proof `dav1d-rewards-theater.mp4` (two redeems back-to-back). Msgs or
  Twitch points can drive the same queue.
