# Native motion engine

Invariants reversed from Dave's donor set, implemented as dependency-free
Python: pure functions and deterministic state machines. No host app, no
plugins — surfaces (HTML scene, ffmpeg, a live compositor) consume state.

## Invariant map

| Donor | Invariant | Module | API |
|---|---|---|---|
| Motion template | CONFIG -> frame state at t, 8 instruments | `scene.py` | `frame_state(Config(), t)` |
| Graph editor | named easing tokens, stagger, spring, inertia | `easing.py` | `ease(name,t)`, `spring(t)`, `stagger(i,n,t)` |
| 3D Effect / StreamFX transform | perspective/ortho/shear quad, corner-pin inverse | `transform3d.py` | `project_quad(...)`, `corner_pin_uv(pt,quad)` |
| Image Reaction | level -> frame + scale envelope | `reaction.py` | `Reaction.update`, `ScaleToSound.update(level,dt)` |
| Source Switcher | rotation by time/hotkey/media-ended/random, fallback | `switcher.py` | `Switcher(...).tick/hotkey/media_ended()` |
| Transition Table | scene-pair routing, priority, dead-entry audit | `transitions.py` | `TransitionTable.resolve/audit` |
| Ashmanix Countdown | period/datetime, zero event once, scene switch | `countdown.py` | `Countdown(...).tick/display` |
| Dynamic Delay | ring buffer, eased speed -1..2, skip, readout | `timedelay.py` | `TimeDelay.set_speed/tick/readout` |
| obs-shaderfilter / FreeFX | grade, chromatic, scanlines, vignette, blur, bloom, mask, shadow | `adjustment.py` | functions on RGBA row lists |
| obs-ghostscript | page sequence, nav events, pt->px at DPI | `document.py` | `Document.next/prev/goto/pixel_size` |
| FFmpeg Encoders (StreamFX) | codec/rate-control/GOP/preset/pixfmt profile -> argv | `encode.py` | `ffmpeg_args(profile,in,out)`, `validate` |
| Motion Effect (CatxFish) | shared-element transition, per-axis easing, Bezier motion track | `motion.py` | `shared_element_transition(prev,next,t)`, `MotionTrack(...).state_at` |
| Markdown Source | markdown -> house-themed HTML, hash change detection | `markdown.py` | `render_block(md)`, `MarkdownSource().update(md)` |
| YouTube first-month monetization | RPM, revenue split (shorts=funnel not revenue), back-catalog share, top-5 concentration, watch-hours ETA lens, sponsor selectivity gate, AdSense prep + momentum video ready, cadence floor, tool costs, comment-loop series; donor numbers labeled unverified | `monetize.py` | `revenue_split`, `sponsor_gate`, `monetization_ready`, `channel_math` |
| 41 proof headlines built | tax checklist, price compare buyer-total/seller-net, income ledger, money leaks, travel cost fees-included, agent-office negative gates, quote checker exact/fuzzy, cron audit + schedule flags, app-forge spec, friends filter counts-only, band spec, redaction, shared-folder task claim, idea miner dedupe, space index, restore manifest/verify drift, speaking time, package quiet hours, playlist vote, road trip, job leash, security classify, read-aloud queue, repair gate, clip window, store draft checkout-off, lead score, listing drafts, receipt rewards manual-only, bill clause coverage/exclusion split | `proofs41.py` | `agent_office_gate`, `restore_verify`, `bill_clauses`, `cron_audit` |
| Steal reflexes (41 use cases, built) | ADHD gatekeeper idea parking, direct-booking undercut math, inventory diff + listing gate, schedule-photo paycheck, train-crossing alert, fridge countdown, casual-comment rewrite, gas-escape gallons, survey queue, family-tree frontier, build-or-pay payback, schedule audit, earn-keep approval pipeline, offline pack, lesson plan, recipe score, friends-only filter, YT-podcast due, free-plan handoff, comment playlist, shared notepad, check-in watch, avatar outfits | `reflexes.py` | `Gatekeeper`, `direct_price`, `paycheck`, `casualize`, `audit_jobs` |
| 41 Muse use cases (viewers) | pattern registry: bill-vs-contract, crew orchestration no-invent + second-AI check, approval gates, read-only scheduled jobs, restore kit, schedule-aware token economy, mileage split approve-before-log, spaces index, accessibility independence; steal candidates = patterns Dave lacks | `usecases.py` | `CASES`, `steal_candidates()`, `gates()` |
| Netflix documentary with Muse (free tutorial) | master-prompt intake category/language, 10 topics title+hook+viral+visual strength, length/format/tone defaults, script ~150wpm, beat sheet per sentence shot+keywords+source, archive>map>generated sourcing, check every image, beats timed to VO, packaging titles/thumbnail/description/tags/voice settings, credits with license + AI disclosure, timing/frames/audio self-check | `documentary.py` | `intake`, `rank_topics`, `beat_sheet`, `time_beats`, `credits`, `self_check` |
| Edit Videos With Muse AI (3 mistakes) | skill YAML colon fix, brief cut list silence/repetition/weak, captions one line max 8 words, pauses to 0.3s, music no vocals below VO, SFX limit 4 matched, frame check every 2s, mistakes log | `voedit.py` | `cut_list`, `caption_chunks`, `frame_check`, `mistakes_log` |
| Fully Automate Editing with Claude (full course) | departments/project folders, many small skills + orchestrator, intake->rough->polish/enhance->grade->graphics plan/build/QA->sfx->music->review->export, word timestamps, taste baked into presets, revision bake-back, style sampling frame-by-frame, transparent one-layer graphics, synth SFX from math, bridge self-heal, export once | `pipeline.py` | `Orchestrator.run`, `bake_preset`, `synth_sfx`, `export_once` |
| I Let Meta Muse Edit My Video | planted-test harness pause/mistake/callouts, callout detection, safe placement (not on face), punch-in cadence, A-F grade | `museedit.py` | `PlantedTest.check`, `detect_callouts`, `punch_ins`, `grade_edit` |
| Claude 10X / HappyWan | design loop reference DNA + critic panel, character sheets, five hacks (second angle/continuous 45s/background/last-frame/overlays), approval gate + 60s sample, director-delegates cost, animation library reuse, cheap draft then max, model routing | `designloop.py` | `CriticPanel.loop`, `approval_gate`, `cheap_draft`, `delegate`, `model_route` |
| VN App course class 1 (Hindi) | project modes, proxy import, CTI playhead, layer stack video/overlay/text/music, split-at-CTI, join transitions, manual 1080p30 export, 12 animation principles | `mobile.py` | `MobileProject.import_clip/seek/split_at_cti/add_transition/export_settings` |
| New Era of Video Editing | four shifts, automate-vs-taste split, take scoring (not always last), flashy audit, editor's eye notes, friction-to-tool, editor tiers | `taste.py` | `pick_take`, `task_split`, `flashy_audit`, `EditorsEye`, `editor_tier` |
| Claude Video Editing Workflow | modular steps, rough-cut+storyboard parallel gates, per-beat clips re-render only changed, notes batch, sound curation keep 10-15, hardware render path, template evolution, hook/recolor variants | `workflow.py` | `EditWorkflow.storyboard/render_plan/note/apply_notes`, `curate_sounds`, `variants` |
| Top 5 free editors (2026) | qualify no-watermark/no-limit/4K, ranked profiles VSDC/OpenShot/Shotcut/Kdenlive/Resolve + bonus disqualifiers, pick by platform/skill/need | `editors.py` | `pick_editor(platform,skill,needs)`, `compare_editors()` |
| AI Video Editing course (Nick Saraev) | four classes, motion library match/expand, VAD cuts + mistake filter, layer arrange + hook, style anchor + taste variants, once-fix-skill-optimize benchmark, compute routing | `aiedit.py` | `classify`, `vad_segments`, `filter_mistakes`, `arrange`, `AutomateLoop`, `compute_route` |
| Zoominator (zoom to mouse) | capture smoothly follows cursor, eased zoom toggle, deadzone, crop clamped fully covered | `zoom.py` | `ZoomFollow().update(mx,my)`, `toggle_zoom(level)`, `crop_rect()` |
| Multi Source Effect | two textures through one shader: blend modes, luma key, alpha-over, B offset, built-in/custom shader spec | `multisource.py` | `MultiSourceEffect(mode,amount).render(a,b)`, `ShaderSpec` |
| Video Transition / Stinger Transition | alpha video over the cut, swap at a frame, invalid-file state, audio monitoring | `stinger.py` | `VideoStinger(path,fps,swap_frame).state_at(ms)/validate()` |
| Browser Transition (Exeldro) | HTML stinger: swap point, track matte, event timeline, JS wiring | `stinger.py` | `Stinger(...).events/visible_scene/js_snippet` |
| Draw (Exeldro) | telestration strokes: tools, lifespan fade, Chaikin smoothing, arrowheads, SVG overlay | `draw.py` | `Canvas().add(Stroke(pts,tool='arrow'))`, `svg_document(canvas,now,w,h)` |
| Closed Captioning (Google SR) | mic gate, interim/final, replacement map, delay, wrap, SRT, house karaoke slates | `captions.py` | `CaptionEngine(replacements).feed(text,final,now)`, `.srt()`, `slate_state(text,s,e,now)` |
| LocalVocal | local Whisper ladder + hardware/latency model pick, VAD segmentation, overlap-chunk dedupe + repetition collapse, translation routing incl. Kreyol `ht`, pipeline into captions | `vocal.py` | `pick_model(hw,budget_ms,langs)`, `vad_segments(levels)`, `merge_chunks(chunks)`, `route_translation('en',['en','ht'])`, `VocalPipeline(...).feed_chunks` |
| StreamUP Scene as Transition | transition defined as a scene: item enter/exit windows, dynamic text binding, audio crossfade | `stinger.py` | `SceneTransition(items).state_at(t,context)`, `TransitionItem(name,text='{from_scene} -> {to_scene}')`, `gains_at(t)` equal-power |
| Teleport | LAN scene transport: discovery announce, sequenced frame packets, jitter buffer, bandwidth/headroom | `teleport.py` | `encode_announce(desc)`, `pack_packet(...)`, `Receiver(delay).insert/release`, `headroom(desc,link)` |

| Instant Replay | rolling-buffer replay choreography: save, write pause, stinger in/out, mute windows, slow-mo stretch, retrigger policy | `replay.py` | `ReplayChoreography(buffer_seconds=30, replay_length_s=10, speed=0.5).timeline()/state_at(ms)/trigger(now)` |
| Virtual Background (AISegment) | portrait matte compositing: composite, blur background, feather, temporal anti-flicker, soft-knee threshold, spill suppression, coverage stats | `segment.py` | `composite(fg,bg,matte)`, `blur_background(fg,matte,r)`, `temporal_smooth(prev,cur,a)` |

| Free LUTs (PuzzleAndy) | 3D LUT cube, trilinear apply, .cube parse/emit, cast removal, warm/cold, skin-safe vibrance, house purple baked | `lut.py` | `LUT.from_function(fn)`, `less_red()`, `more_vibrant()`, `purple_grade_lut()`, `.apply_image(img,intensity)` |

| Streamlabs | alert queue priority/coalesce, labels + goal bar, chat moderation decisions, giveaway seeded draw, multistream uplink math | `alerts.py` | `AlertQueue().push/state_at`, `Labels().feed/goal_progress`, `Moderation().check`, `Giveaway(seed).draw`, `multistream(targets,uplink)` |

| Loudness Dock | EBU R128 meter: K-weighted momentary/short-term/gated integrated LUFS, LRA percentiles, true-peak 4x interp, gain-to-target (-14 YouTube), normalize with ceiling | `loudness.py` | `measure(samples)`, `integrated(samples)`, `normalize(samples,target=-14)` |

| SIMPLE Editing (YouTube pdLEHfkwgV8) | shot-sequence hook (equal cuts, one action), music-first BPM grid + dip scene-changes + cut snapping, 3-chapter plan (2-3 songs each), one-click grade LUT presets, capture checklist, sound-design layer | `editing.py` | `shot_sequence(clips)`, `beat_grid(bpm,dur)`, `find_dips(energy)`, `chapter_plan(chapters)`, `grade_preset('cinematic')`, `capture_checklist(flags)`, `sound_layer(cuts)` |

| Etubers Video Editing Full Course | timeline core: clip split/trim/ripple/speed, keyframe property animation, speed-ramp integral, aspect reframe w/ focal, blend modes, feathered masks, HSL grade, platform export presets | `timeline.py` | `Timeline().add(TimelineClip(...))`, `Transform().key('x',t,v)`, `SpeedRamp(pts).source_time_at(t)`, `reframe(1920,1080,'9:16')`, `blend_pixel('overlay',b,t)`, `mask_alpha('ellipse',w,h,feather=)`, `export_preset('tiktok')` |

| Claude Video Editing (XdKJxgvN-yI) | director workflow: edit-room contract, stop-and-wait phase gates (no build before storyboard approved), measured style notes + whip detection, storyboard opening rules, note-fix single-shot targeting, music-drop alignment + ducking, QA checklist w/ re-transcript word diff, cast reference-sheet consistency, offers table | `director.py` | `Director().advance()`, `measure_style(shots)`, `validate_storyboard(shots)`, `apply_note(shots,id,note,changes)`, `qa_check(...)`, `Cast(...).scene_prompt(...)` |

| Muse Image / Muse Video (Meta) | agentic generation plan (search/code-render/multi-ref/edit routing), self-refinement policy by defect scope, test-time compute allocation (reasoning+tools compound, BoN saturates), multi-reference compose spec, precise-edit preserve list, Content Seal provenance record, video spec w/ count locks + native audio + sync | `generate.py` | `generate_plan(prompt,references=)`, `RefineLoop().step(scope)`, `allocate_compute(budget)`, `compose_spec(parts)`, `edit_spec(...)`, `seal_record/seal_encode`, `VideoSpec(...).render_prompt()` |

| ChatGPT + CapCut AI (RAPOrFZmtpU) | product-ad pipeline: plan-before-make gates (sheet -> scenes -> edit), reference sheet + identity description repeated verbatim as consistency anchor, mid-action scene prompts (3 handheld shots, sound line, no baked text), edit brief (VO t=0, music/scene under VO, 1.5s fade, hook 2.5s, CTA last 3s, captions 2-4 words no box), caption fix pass (boxes off, +20%, flicker gaps), editable draft tracks, style-skill save | `ad.py` | `AdPlan(...).choose/approve/can_make`, `build_scene_prompts(scenes,sheet)`, `EditSpec(...).timeline/validate`, `caption_fix(style,cues)`, `save_style_skill(name,style)` |

## Usage

```python
from native import Config, frame_state, Reaction, Switcher, Countdown
state = frame_state(Config(title="EIGHT TROPHIES"), 0.65)   # deterministic
avatar = Reaction(thresholds=(0.2,), hysteresis=0.05, hold=0.12)
frame = avatar.update(level=0.5, now=12.0)                  # -> 1 (talking)
```

## Surfaces

- HTML scene renders `frame_state` (nougendesign #35 / #37 variants).
- `encode.ffmpeg_args` renders frame sequences / streams (yuv420p house).
- `shaders/nougen-adjustment.shader` is the GPU twin of `adjustment.py`.
- Document rasterization (PDF -> pixels) is a surface concern;
  `document.py` owns order, navigation, and size math.

## Tests

`python3 -m unittest discover -s native/tests -t .` — 159 tests.
