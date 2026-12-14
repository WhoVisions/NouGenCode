---
name: motion-scene
description: Build and render a deterministic motion-graphics title scene from the Universal Motion-Graphics Scene Template in nougendesign — CONFIG-only retargeting, eight motion instruments, stills + 24fps MP4, verified before delivery. Trigger phrases 'motion scene', 'title scene', 'motion template', 'animated title', 'chapter card', 'stat reveal scene'.
allowed-tools: Read, Write, Edit, Bash
version: 1.0
---

# Motion Scene — Universal Motion-Graphics Template

The template lives in **nougendesign**, not here. This skill is the pointer
and the operating procedure; do not copy the scene into NouGenCode.

## Where the template lives

Two lane variants exist (Dave picks / mixes — taste-by-selection; neither is
locked until he says so):

| Variant | Location | Renderer |
|---|---|---|
| MotionScene lane | `Who-Visions/nougendesign` PR #35, `designs/motion-scene/` (landscape 1920×1080 + recomposed 9:16 1080×1920) | Playwright + ffmpeg, resumable; set `MOTION_CHROMIUM` if Playwright's pinned build is absent; `out/`, `out_v/`, generated `scene_v.html` gitignored |
| Mister Who lane | `Who-Visions/nougendesign` PR #37 (draft), `designs/motion-scene-mister-who/` (landscape; proof CONFIG NOUGEN NEWS / EIGHT TROPHIES) | `render.py` drives Chrome over CDP pipe, sequential + resumable (plain `--screenshot` produces nothing on the Muse VM) |

Read the variant's README first. When Dave locks a variant, pin this table
to the winner and delete the loser row.

## The contract (both variants)

- Single self-contained HTML file, 1920×1080. All motion is a **pure
  function of t in [0,1]** — scrubbing to the same t shows the same frame.
- `window.__setProgress(t)` exposed; `?t=0.5` opens at a progress point;
  `?clean` hides scrub UI.
- **One CONFIG object** at the top of the script. Editing CONFIG is the
  only customization step: kicker, title, subline, chips, five-color
  palette (bg / accent / accent2 / hot / ink / dim), fonts, durationMs,
  particleCount.
- Self-hosted or system fonts only — **no CDN at render time**. Display
  type is wide-tracked solid ink with a bloom stack; gradient-clip text
  renders blurry, avoid it. (Proof renders substituted Noto Sans / Noto
  Sans Mono for Unbounded / Chakra Petch / JetBrains Mono where those
  faces are not installed — CONFIG.fonts stays swappable.)

## Eight instruments (all in one scene, labeled in mono HUD chips)

1. **Text Animator** — per-character stagger, damped-spring overshoot +
   inertial bounce, range-selector style. Never whole-line fades.
2. **Trim Paths** — SVG stroke draw-on via stroke-dashoffset (ring,
   geometric mark, HUD lines).
3. **Repeater** — procedural copies from one path (12-copy radial burst,
   360/12), looping pulses.
4. **Track Matte** — stationary clip window; subline travels underneath,
   revealed by the window, not by fading.
5. **Physical Bloom** — layered blur stack, opacity quarters as radius
   doubles (inverse-square). A single flat glow is banned.
6. **Expressions** — wiggle, loop-pulse, spring, inertia as pure functions
   of t. No `Math.random()` in the render path; seed everything.
7. **Adjustment Pass** — seeded canvas grain + chromatic split +
   scanlines/vignette. No SVG turbulence filters (raster-expensive).
8. **Graph Easing** — named tokens (ease-out-expo, back-out, spring)
   reused everywhere. Linear motion banned. Staggered secondary motion;
   nothing static (particles drift, rings counter-rotate, scan sweep).

Material: frosted glass panel (backdrop blur + saturation, specular top
edge, corner brackets with accent bloom) over a volumetric light field;
perspective floor grid + glowing horizon; counter-rotating tick-marked
orbital rings; depth particles (far = faint/blurred); living chrome (top
status bar, side rails with t-counting mono readouts, bottom tick strip,
corner brackets); mixed type scales, **left-anchored**, never centered
poster type; entrances assemble from depth (translate + scale + slight
rotateY, overshoot easing).

## Retargeting = CONFIG swap only

Product launch, event title, stream overlay, chapter card, stat reveal
(counting percentages), hierarchy diagram (nodes + light-wires), quote
card (word-by-word bloom + waveform). Instruments and material stay;
only CONFIG changes. NouGen house locks when Dave's brand is the subject:
purple grade field, signal green `#39FF14` as the sparing `hot`, receipts
on screen (chips carry the verified facts).

## Rendering

Sequential headless renderer, one page at a time: stills at
t = 0.35 / 0.65 / 0.9 (mid-motion, so a still shows the animation), then a
24fps frame sequence for the full duration via `__setProgress(t)`,
assembled to H.264 yuv420p MP4 with ffmpeg. Renderer must be resumable
(skip existing frames, generous timeouts, retry on failure). Wait for
fonts before every screenshot and verify the intended families actually
loaded (`document.fonts.check`). Report JS errors per render; **zero is
the bar**. Generated stills/frames/MP4 are output, not source — do not
commit them.

## Verification before delivery (non-skippable)

1. **View the stills yourself.** Modern projected interface, or flat and
   dated? Fix flatness with material and motion, not more text.
2. **Check every rendered word against CONFIG exactly.** Invented text,
   numbers, or names are defects. (Instrument labels + t readouts are the
   only allowed extra text.)
3. **ffprobe the MP4:** resolution, fps, frame count, duration, codec
   (expect 1920×1080, 24fps, yuv420p; 6s = 144 frames).
4. Determinism spot-check: re-render a still, byte-identical.

## Why it works

Professional motion quality is graph-editor easing, stagger, secondary
motion, hierarchy, and finishing — not the tool. This template encodes
those five as reusable instruments, so any subject plugged into CONFIG
comes out designed rather than generated.

## Live counterpart: OBS 3D Effect (Exeldro)

For live/streamed scenes, the same depth language exists as an OBS filter:
**3D Effect** by Exeldro (obsproject.com/forum/resources/3d-effect.1692,
v0.1.5 Nov 2026, shear transform + OBS 33 folder structure; 4.83/5, 24
ratings). Perspective / orthographic / shear modes, rotation XYZ,
position/scale — the live equivalent of this template's rotateY entrance
and projected-space panel. Animate it with Exeldro's Move plugin (Move
Value filter targeting the 3D Effect settings; move-filter transition
support since 0.1.4), the live equivalent of graph easing + stagger.

Use it to tilt overlays, camera boxes, and title cards into the scene
(Rotation Y first, small). Known edges from reviews: pixelated white
border on Spout2 sources since 0.1.3 (reported Jul 2025, 0.1.4), no
built-in anti-aliasing/supersampling, and for fitting a source to an exact
quad (monitor/wall) Exeldro himself recommends a corner-pin shader
(obs-shaderfilter) over this plugin. It is the maintained StreamFX
3D-Transform replacement — prefer it over StreamFX for this one effect.

## Live avatar: OBS Image Reaction (scaled)

**Image Reaction** (obsproject.com/forum/resources/image-reaction.1342,
v1.4.1 Nov 2026, 4.8/5) is a *source*, not a filter: two images — silence
frame and sound frame — swapped by audio-source volume threshold. The
classic PNGTuber setup, two files and ready. Pair with Scale To Sound for
a talking bounce on one image.

NouGen use: a voice-reactive presenter/avatar frame for live NouGen News
or AI-with-Dave streams (idle pose / talking pose, mic or TTS audio as the
trigger source), composited over the motion-scene title card. Tune the
threshold at real speaking volume; add hold/delay if it strobes per
syllable. Limits: two frames only (no third intensity frame, no per-image
XY offset — both requested in reviews, unshipped). Caution: OBS 33.0/33.0.1
broke v1.4 (gs_image_file_tick_func); v1.4.1 landed in the Nov 2026 update
wave — verify it loads on the target OBS build before showtime, and
install Windows builds to `C:\ProgramData\obs-studio\plugins\`.

## Live rotation: OBS Source Switcher (Exeldro)

**Source Switcher** (obsproject.com/forum/resources/source-switcher.941,
v0.4.4, 4.08/5) is a source that cycles a named list of sources on
conditions: time interval, hotkey (incl. per-source), media state
(ended/not playing → next/random/none), with transitions between.
Canonical uses: rotate cameras every N seconds, random meme on hotkey,
fall back to an error image when a stream stops.

NouGen use: rotate Eye camera feeds or city views in a corner box;
sequence pre-rendered motion-scene cards / news chunks by media-ended;
hotkey-summon overlays. Edges from reviews: source names typed exact
(copy-paste, no picker), fade transitions misbehave on very short clips,
no per-source duration or pause-between on media-state switch (requested,
unshipped), positioning not inherited (wrap each source in its own scene
to keep transforms). Test the exact list + transition on the target OBS
build before showtime.

## Live routing: OBS Transition Table (Exeldro)

**Transition Table** (obsproject.com/forum/resources/transition-table.1174,
v0.3.1, 4.71/5, 48 ratings) maps transitions by scene pair: Tools →
Transition Table, set From scene / To scene (or Any) → transition +
duration. This is the routing layer native Transition Override lacks
(override is per-destination only).

NouGen use: title card → presenter gets the Move transition, presenter →
Eye feed gets a cut, anything → break gets the stinger; multiple Move
transitions at different durations selected per pair. Edge from reviews:
stale/deleted transition entries can persist in the table and corrupt
native overrides (durations collapsing, e.g. 500ms → 50ms, unsavable) —
audit the table for dead entries after deleting transitions, and export
the scene collection before first install.

## Live clock: Ashmanix Countdown Timer

**Ashmanix Countdown Timer**
(obsproject.com/forum/resources/ashmanix-countdown-timer.1610, v2.x,
4.65/5, 26 ratings) drives a text source from a dock: multiple timers,
period (d/h/m/s) or countdown-to-datetime, count up or down, unit/leading-
zero display, end message, **auto scene switch at zero**, start-on-stream-
start, hotkeys, and **obs-websocket vendor hooks**
(`ashmanix-countdown-timer`) so automation can start/pause/set timers.

NouGen use: Starting Soon card over the motion scene, countdown to the
next NouGen News edition air (datetime mode), segment clocks; websocket
hooks let a lane arm the timer without touching OBS. Edge from reviews:
displayed seconds can skip (timestamp-based update) — use Steady Second
Increment for period timers when every second must show; not a speedrun
timer. Test the zero-action with a 10s timer before showtime.

## Live time: OBS Dynamic Delay (Exeldro)

**Dynamic Delay** (obsproject.com/forum/resources/dynamic-delay.1035,
v0.1.4, 4.41/5; last updated 2022 — verify on current OBS) is an effect
filter that buffers a video source: hotkey slow-forward (0.5x), fast-
forward (2x), backward (-1x), pause, skip begin/end, eased speed changes,
optional text source showing %SPEED% / %TARGET% / %TIME%.

NouGen use: live chopped-and-screwed / slow-mo replay on a camera, Eye
feed, or game source, then speed up to catch live — the live cousin of
the template's graph easing. Hard edges: **video only, audio is NOT
delayed** (not a stream-delay/profanity tool; that is a different project,
obsdelay.com), and the buffer is uncompressed frames — reviews report
~4.5GB RAM for 5s and crashes above ~10s delay. Keep buffers short,
budget RAM, test on the target build.

## Avoid building on: FreeFX (StreamFX fork)

**FreeFX** (obsproject.com/forum/resources/freefx-streamfx-fork.1754,
0.12.0b299, 3.86/5) is a binaries-only fork of StreamFX (blur, 3D
Transform incl. corner pin, dynamic mask, SDF glow/outline, source
mirror, shaders, encoders). Verdict 2026-12-14: **do not build the stack
on it** — reviews since Aug 2024 report it abandoned and broken on
OBS 30.2.2+, still broken Mar 2026. Upstream StreamFX itself is now
supporter-gated (current builds target OBS 33). The maintained
single-purpose plugins above cover the same ground: 3D Effect for 3D
tilt, obs-shaderfilter corner-pin for exact quads, Composite Blur for
blur, Stroke Glow Shadow for SDF, Source Clone for mirroring, Move for
animated transitions. FreeFX only as a legacy-scene rescue on a pinned
old OBS, never on the show machine.

## Documents on screen: obs-ghostscript (legacy)

**obs-ghostscript** (obsproject.com/forum/resources/obs-ghostscript.556,
NLeseul, v1.3, last updated 2020-04, OBS 20+ era, Win/Linux) renders
PDF/PostScript/EPS as a video source via Ghostscript, page scroll by
hotkey/interaction, page-size/DPI override, PDF password. Idea is right
for receipts-on-screen (thesis/paper pages live), build is stale —
**do not install on the show machine without a load test on the target
OBS**. Modern route: browser source with a local PDF viewer, or
pre-render pages to images and sequence them with Source Switcher
(media-state/hotkey), which also keeps page turns deterministic.

## Live adjustment: obs-shaderfilter (Exeldro)

**obs-shaderfilter** (obsproject.com/forum/resources/obs-shaderfilter.1736,
v2.6.1, updated Oct 2026) adds a "User-defined shader" filter: OBS-flavoured
HLSL, uniforms auto-exposed as sliders/color pickers, standard params
`elapsed_time`, `audio_peak`, `audio_magnitude`, ~164 bundled examples
(bloom, corner_pin, 3d-panel, chromatic-aberration, scan_line, VHS/glitch,
rounded_rect, drop_shadow, audio-reactive, background removal).

This is the live Adjustment Pass + Bloom + corner-pin layer. House shader
ships beside this skill: `shaders/nougen-adjustment.shader` — purple grade
lift + chromatic split + scanlines + vignette, slider-tunable, signal
green kept honest. Stack order: source → 3D Effect → shaderfilter
adjustment → Move animates the uniforms.
