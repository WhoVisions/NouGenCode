# Native web-clipping pipeline (Dave 2026-12-19 21:12 EST)

Dave: "instead of using generations reverse engineer clipping videos
from the web." Companion to the hero overlay template (21:11 EST;
21:10: pulsating a picture is not motion). Overlay sits on top; this
supplies the real moving picture under it. Proven 2026-12-19: three
clips rebuilt on licensed Pexels B-roll, frame-diff gate passed,
contact-sheet self-watch before delivery.

## Invariants
- Shot per spoken beat, subject matched to the words.
- Footage USED only from rights-labeled sources (licensed / owned /
  public domain) with an http(s) source URL per shot (optional for
  footage we own); the plan's credit line covers any shot without its
  own. YouTube/Twitch
  and any unlicensed web video are reference-only: reverse their
  invariants (beat structure, shatter->reassemble, glide), never
  reuse footage. No donor tools downloaded or installed.
- Cover-crop 9:16 (1080x1920, scale increase + crop, 30fps).
- Never freeze, never pulse a still: slow-mo stretch (cap 2x) or
  ping-pong loop fills a short source (take_s says how much of it).
- Hard cuts on beats, ~3s pattern-interrupt rhythm, shot cap 13s.
- Hero overlay compositor on top, unchanged (native/overlay.py).
- Frame-diff motion gate: center-band mean abs diff, 13 samples.
  Measured: old pulse heroes avg 22.5/11.5/10.1 vs real motion
  34.3/33.5/27.9, every interval >9. Gate: avg >=25 and min >9.
- Vision contact sheet (start/mid/end) self-watch before delivery.
- Provenance credit always; ESTIMATED is required when the words put
  money next to a rate or a guarantee ("$5,000/day").

Code: native/clipper.py (ClipPlan.validate, frame_diff_gate,
deterministic ffmpeg filter builders), native/tests/test_clipper.py.
