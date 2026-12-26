# Audio Transition (native)

Provenance: OBS Forum resource `audio-transition.2117` (OBS Lua - Audio
Transition, published 2025-03-20, updated 2026-12-01), reversed from its
public description only. Donor not downloaded, installed, or copied.
Native code: `native/audio_transition.py`, dependency-free, deterministic —
host supplies monotonic ms and applies emitted intents to real sources.

## Invariants

- A transition item controls designated audio source(s) when its scene
  enters or leaves the program scene.
- Effects per phase: `mute` / `unmute` (instant, volume preserved),
  `fade` (gradual steps to a rest volume over a duration, unmuting if
  necessary), `ramp` (silence first, then adjust up to rest), `set`
  (instant volume), `save` (remember volume + mute), `restore` (return to
  the most recently saved volume + mute; no save = diagnostic no-op).
- Fade/ramp/set carry `rest_volume` (linear 0..1, `db_to_linear` helper)
  and fade/ramp carry `duration_ms` + curve (`perceptual` dB-linear
  default, `smooth`, `linear`).
- `restore_on_leave`: entering saves prior state; leaving restores it
  before the item's own leave effect.
- Order: scene-item order bottom-to-top; leaving scene processed before
  the entering scene.
- One fader per source: a new fade/ramp successively updates (replaces)
  the in-progress fader, retargeting from the volume it had reached —
  last one takes precedence, fades never stack. Mute/set/restore cancel
  a running fader.
- `diagnostics()` flags zero-duration fades, fade/ramp to silence,
  unknown sources, and duplicate targeting (last in scene order wins).
- Presets: `duck_music_under_voice`, `brb` (mic mute + music up, restore
  on leave), `intro_sting` (ramp in, fade out), `mic_only_scene`.

## Host contract

```python
eng = AudioTransitionEngine({"Music": {"volume": 0.8}, "Mic": {}})
intents = eng.scene_transition(leaving_items, entering_items, now_ms)
intents += eng.tick(now_ms)   # each frame while active_fades()
# apply intents in order: {"source", "volume"?, "muted"?, "reason"}
```

Tests: `native/tests/test_audio_transition.py` — 25/25.

Register each source with its real volume and mute state first. For one that isn't
registered, every action except `mute` returns a diagnostic and changes nothing.
