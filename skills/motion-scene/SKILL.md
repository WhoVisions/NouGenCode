---
name: motion-scene
description: Native motion engine + deterministic title scene. Reverse-engineered invariants as dependency-free Python (easing, 3D transform/corner-pin, audio reaction, source switching, transition routing, countdown, dynamic delay, adjustment pass, document sequencing, encoder profiles, shared-element motion, markdown source, HTML stinger, LAN teleport transport, telestration draw, closed captions + house karaoke, local vocal captions/translation, scene-as-transition) plus CONFIG-driven frame_state. Trigger phrases 'motion scene', 'title scene', 'motion template', 'animated title', 'chapter card', 'stat reveal', 'PNGTuber', 'countdown scene', 'slow-mo replay'.
allowed-tools: Read, Write, Edit, Bash
version: 2.0
---

# Motion Scene — native reflex

The engine is ours: `native/` in this skill, dependency-free Python, pure
functions and deterministic state machines. Reach for it directly; render
surfaces consume its state.

## Reflex core

```python
from native import Config, frame_state
state = frame_state(Config(kicker="NOUGEN NEWS", title="EIGHT TROPHIES",
    subline="GTA VI TAKES GAME OF THE YEAR",
    chips=("31 CATEGORIES","VERIFIED LIVE","GAME AWARDS")), t=0.65)
```

CONFIG is the only customization: kicker/title/subline/chips, five-color
palette (bg/accent/accent2/hot/ink/dim), fonts, duration, particles, seed.
House locks: purple field, signal green `#39FF14` as `hot`, receipts in
chips. Same t -> identical state, always. Eight instruments in the state:
per-char spring text animator (never whole-line fades), trim-path
dashoffsets, 12-copy repeater burst, track-matte subline reveal, bloom
stack (opacity quarters as radius doubles), seeded expressions
(wiggle/pulse/spring/scan sweep), adjustment params, named easing tokens
(ease-out-expo, back-out, spring — linear is banned). Left-anchored,
mixed type scales, frosted panel over volumetric field, counter-rotating
rings, depth particles: the surface renders what the state says.

## Invariants, by need

| Need | Module | Call |
|---|---|---|
| Ease/stagger anything | `easing` | `ease("back-out",t)`, `spring(t)`, `stagger(i,n,t)` |
| Tilt a source in 3D, fit a quad | `transform3d` | `project_quad(mode="perspective",rotation=(0,ry,0))`, `corner_pin_uv(pt,quad)` |
| Voice-reactive avatar | `reaction` | `Reaction((0.2,),hysteresis=0.05,hold=0.12).update(level,now)` |
| Rotate feeds/cards, fallback | `switcher` | `Switcher(srcs,interval=5).tick(now)` / `.media_ended()` |
| Scene-pair transitions | `transitions` | `TransitionTable.set(f,t,tr,ms)`, `.resolve`, `.audit` |
| Countdown to air, switch at zero | `countdown` | `Countdown(target=...,end_scene=...).tick(now)` |
| Slow-mo / rewind / catch up live | `timedelay` | `TimeDelay().set_speed("slow",now)`, `.readout(now)` |
| Grade/bloom/scanlines/vignette | `adjustment` | `purple_grade`, `bloom_stack`, `chromatic_split` on RGBA rows |
| Document pages on screen | `document` | `Document(pages,dpi=150).next()`, `.pixel_size` |
| Encode profile -> ffmpeg argv | `encode` | `ffmpeg_args(streaming_profile(),in,out)`; yuv420p house, CBR+2s GOP live, ProRes=mov+422p10 |
| Shared-element scene move | `motion` | `shared_element_transition(prev,next,t,easing_x,easing_y)`; exit zoom-out, enter zoom-in |
| Animate item along a path | `motion` | `MotionTrack(start,dest,control_points,duration,mode).trigger/state_at` |
| Markdown block on screen | `markdown` | `render_block(md)` house theme; `MarkdownSource.update` re-renders on hash change |
| HTML scene as stinger | `stinger` | `Stinger(duration_ms,transition_point,track_matte).events/js_snippet` drives `__setProgress` |
| Telestrate over a frame | `draw` | `Canvas.add(Stroke(pts,tool,color,width,lifespan_ms))`; undo/clear/show/hide; `svg_document(canvas,now,w,h)` overlay, fade last 20% of lifespan |
| Captions / karaoke | `captions` | `CaptionEngine(replacements,delay_ms).feed(text,is_final,now_ms)` mic-gated; interim replaces, final commits; `.srt()`; `slate_state` periods end slates, word-by-word reveal, centered |
| Local captions + translation, no cloud | `vocal` | `pick_model(hardware,budget_ms,language_count)` Whisper ladder; `vad_segments(levels)` hangover/min/max; `merge_chunks` overlap dedupe + repetition collapse; `route_translation('en',['en','ht'])` Kreyol target; `VocalPipeline(...).feed_chunks` into `CaptionEngine` |
| Transition defined as a scene | `stinger` | `SceneTransition([TransitionItem('title',text='{from_scene} -> {to_scene}: {custom}',enter,exit)]).state_at(t,context)` item alpha/phase + resolved text + gains; equal-power crossfade default (~0.707 midpoint), linear option; swap at transition_point |
| Instant replay from rolling buffer | `replay` | `ReplayChoreography(buffer_seconds,replay_length_s,speed).timeline/state_at/trigger` mute windows, retrigger ignore/queue |
| Virtual background / portrait matte | `segment` | `composite(fg,bg,matte)`; `blur_background`; `feather_matte`; `temporal_smooth`; `spill_suppress` |
| Color look / cast fix | `lut` | `less_red/green/blue()`, `more_warm/cold()`, `more_vibrant()` skin-safe, `purple_grade_lut()`; `LUT.from_cube(text)`, `.apply_image(img,intensity)`, `.to_cube()` |
| Stream alerts/labels/goals | `alerts` | `AlertQueue().push(StreamEvent)/state_at(now)` priority+coalesce; `Labels().feed/goal_progress`; `Moderation().check` allow/delete/timeout; `Giveaway(seed).draw`; `multistream(targets,uplink_mbps)` |
| Loudness meter / normalize | `loudness` | `measure(samples)` integrated/momentary/short-term LUFS + LRA + true peak; `normalize(samples,target=-14)` YouTube target, ceiling-capped |
| Scene/source over LAN | `teleport` | `StreamDescriptor` + `encode_announce`; `pack_packet(seq,pts,payload)`; `Receiver(playout_delay_ms)` reorders, drops late/dup, counts loss; `bandwidth_mbps/headroom` before sending |

| Simple cinematic edit plan | `editing` | `shot_sequence(clips)` equal cuts one action = hook; `beat_grid(bpm,dur)`+`find_dips(energy)`+`snap_cuts` music-first; `chapter_plan` 3 chapters 2-3 songs; `grade_preset('cinematic'|'nougen-purple')` one-click LUT; `capture_checklist(flags)`; `sound_layer(cuts)` whoosh/riser/impact |

| Timeline edit: clips/keyframes/ramp/reframe/blend/mask/HSL/export | `timeline` | `Timeline().split_at/ripple_delete/gaps`; `Transform().key(prop,t,v,interp).state_at`; `SpeedRamp(pts).source_time_at/timeline_duration`; `reframe(w,h,'9:16',focal)`; `blend_pixel(mode,b,t)`; `mask_alpha(shape,w,h,feather)`; `hsl_adjust_pixel`; `export_preset('youtube'|'tiktok'|'instagram-reel')` |

| Direct an AI edit end-to-end | `director` | `EditRoom().validate()`; `Director()` stop-and-wait gates, build refused pre-approval; `measure_style(shots,transition_frames)` cuts/min + whips; `validate_storyboard(shots)` first-2s-move/no-logo/big-hit 15-25s; `apply_note` single-shot fix; `align_drop`/`duck_gain`; `qa_check` cut frames/loudness/safe-margin/black/re-transcript diff; `Cast` reference-sheet scene prompts + per-scene remake; `quote(offer)` |

| Generate image/video agentically | `generate` | `generate_plan(prompt,references=)` route search/code-render/compose/edit; `RefineLoop().step(scope)` local-edit/regen/tool-call; `allocate_compute(budget)` reasoning+tools compound, BoN saturates; `compose_spec` interleaved refs w/ roles; `edit_spec` preserve list; `seal_record/encode` provenance; `VideoSpec` count locks + native audio + sync |

| Product ad from photos | `ad` | `AdPlan` plan-before-make gates; `ReferenceSheet` identity anchor verbatim; `EditSpec` hook 2.5s/CTA last 3s; `caption_fix` boxes off +20% flicker shut |

| Video stinger | `stinger` | `VideoStinger` alpha-required, swap frame, invalid-file state |

| Two-source shader effect | `multisource` | `MultiSourceEffect` blend/luma/alpha-over, `ShaderSpec` built-in or custom |

| Zoom to mouse | `zoom` | `ZoomFollow` smooth follow, deadzone, eased zoom, crop clamped covered |

| AI editing pipeline | `aiedit` | four classes, motion library, VAD+mistake filter, arrange+hook, style/taste, automate loop, compute route |

| Free editor landscape | `editors` | qualify/rank/pick VSDC-Resolve, bonus disqualifiers |

| Mobile editor basics | `mobile` | CTI, layers, split, join transitions, manual export |

| Design loop + gen hacks | `designloop` | reference DNA, critics, five hacks, approval/sample, cost routing |

| Agent edit test harness | `museedit` | planted pause/mistake/callouts, safe placement, punch-ins, A-F grade |

| Voiceover edit | `voedit` | cut list, caption/sound rules, frame check, mistakes log |

Full map + examples: `native/README.md`. Tests: 194, stdlib unittest:
`python3 -m unittest discover -s native/tests -t .`

## Render surfaces

- HTML scene variants in nougendesign: PR #35 `designs/motion-scene/`
  (landscape + 9:16) and PR #37 `designs/motion-scene-mister-who/`
  (CDP renderer). Dave picks/mixes; pin the winner here.
- Stills t=0.35/0.65/0.9, 24fps frame sequence, H.264 yuv420p via
  `encode` profiles. Verify: view stills, words match CONFIG exactly,
  ffprobe specs, determinism re-render byte-identical, zero JS errors.
- `shaders/nougen-adjustment.shader`: GPU twin of `adjustment.py`.

## Provenance

Invariants reversed 2026-12-14 from Dave's donor set: Universal
Motion-Graphics Scene Template; Exeldro 3D Effect, Source Switcher,
Transition Table, Dynamic Delay, obs-shaderfilter; scaled Image
Reaction; Ashmanix Countdown Timer; StreamFX/FreeFX transform + FFmpeg
Encoders; obs-ghostscript; CatxFish Motion Effect; Markdown Source; Exeldro Browser Transition; Teleport; Exeldro Draw; Closed Captioning via Google Speech Recognition; LocalVocal; StreamUP Scene as Transition; Instant Replay; Virtual Background by AISegment; Free LUTs; Streamlabs; Loudness Dock; The Power of SIMPLE Editing (YouTube pdLEHfkwgV8); Etubers Video Editing Full Course (YouTube NgrXxAPxmEY); Learn Claude Video Editing (YouTube XdKJxgvN-yI); Meta Muse Image and Muse Video (2026-07-07). ChatGPT + CapCut AI ad workflow. Donors are sources of invariants, not
dependencies.

## AE motion instruments (from the first motion-scene skill)

Research: `~/workspace/after-effects-research/after-effects-editing-research-2026-12-14.md`
Proof scene: `~/workspace/veilverse-gfx/ae-steal.html` (+ renders/ae-steal.mp4,
6s 1920×1080 24fps, zero JS errors, Dave-approved "super clean" 2026-12-14).
System conventions: `~/workspace/veilverse-gfx/README.md` — deterministic
render(t) t∈[0,1], CONFIG object, ?clean/?t=, window.__setProgress,
locked palette (#050505, violet #A855F7/#8B5CF6, amber #FFB020, bone #EDE6F7),
self-hosted fonts, sequential Playwright render (RAM-tight box).

### The eight instruments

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

### Quality rules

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


### Canonical template

The runnable scene + renderers live in Who-Visions/nougendesign
`designs/motion-scene/` (PR #35). This skill is the instrument
knowledge; TEMPLATE-16x9.md / TEMPLATE-9x16.md beside it are the
IP-free universal build prompts.
