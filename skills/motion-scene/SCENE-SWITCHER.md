# Advanced Scene Switcher — native

Provenance: OBS Advanced Scene Switcher resource page
(obsproject.com/forum/resources/advanced-scene-switcher.395/)
supplied by Dave 2026-12-21 as donor reference; invariants
reversed native, donor plugin not downloaded/installed/copied,
zero external dependencies, no OBS runtime required.

Donor invariant: macros — a list of conditions under which a
list of actions is performed, polled continuously.

`native/scene_switcher.py`: deterministic `Engine` over `Macro`
(condition list + action list + else actions). Full donor
catalogs: 39 condition types, 38 action types. Host supplies a
state snapshot per tick; the engine probes nothing itself, so
every tick replays byte-for-byte from its inputs. Conditions
compare snapshot fields (eq/ne/gt/gte/lt/lte/contains/in/
between/is_true/is_false, negate); a missing field never
matches — unknown stays unknown. ALL/ANY logic, edge (default)
or level trigger, hold time, cooldown, priority, run-once,
enable/disable. Composition: sequence, wait (tick-scheduled),
queue (one action drained per tick), random (seeded), macro
action (depth-capped at 8). Variables (set/+=/-=) and timers
are pure engine state; every other action is emitted as an
intent dict for the host to execute — the engine executes
nothing. Gated donor actions (run/http/websocket/file/
clipboard/hotkey/twitch/osc/midi) are refused at validation
unless a macro names them in `allow`, nested steps included.
`switch_on_silence()` ships the canonical use: mic quiet past
a threshold for N seconds cuts to a fallback scene, audio back
cuts home via else-actions.

Tests: native/tests/test_scene_switcher.py — 21/21.

When a condition flips, delayed steps still waiting from the other list are
cancelled, including steps started through another macro. A macro with no else
list finishes its delayed steps. Disabling a macro stops it at once and drops
its delayed steps; it does not run the else list.
