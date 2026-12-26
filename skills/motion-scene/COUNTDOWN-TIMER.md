# Countdown Timer — native

Provenance: OBS Forum resource `ashmanix-countdown-timer.1610` (Ashmanix),
behaviour reversed from its public v2 wiki only — donor not downloaded,
installed, or copied.

Invariants in `native/countdown_timer.py` (28 tests):
- Ordered multi-timer bank, always at least one timer; add/delete (last one
  protected)/reorder/rename with duplicate-ID guard; start-all/stop-all.
- Period (days/hours/minutes/seconds) and datetime-target modes; count down
  or count up toward the set time in both modes; play/pause/resume/reset.
  Datetime resume recalculates from the target, period resume keeps remaining.
- Timestamp ticking is exact under dropped frames (host supplies monotonic
  ms); optional steady-second mode moves exactly 1s per tick call for
  smoothness at accuracy cost (period only) — pick per timer, e.g. subathon.
- Optional text source per timer (frame intent only, host writes the source);
  start-on-stream-start, with period-only reset-on-stream-start.
- End behaviour fires once: end message (`%time%` supported) and/or
  switch-scene intent; `add_time` revives a completed timer to paused.
- Display units (days/hours/minutes/seconds, unselected higher units fold
  into the first selected), leading-zero toggle, format-output templates
  (`%time% %days% %hours% %minutes% %seconds%` + `2`-padded variants;
  parts are remainders, not totals).
- Text colours: main colour plus non-overlapping min/max remaining-time
  rules (overlap rejected at config time).
- Hotkey names and OBS-websocket-style vendor requests (`period_play`,
  `period_pause`, `period_set`, `to_time_play`, `to_time_stop`, `add_time`,
  `set_time`, `play_all`, `stop_all`; omitted `timer_id` = first timer),
  `timer_tick`/`state_changed` events, `DD:HH:MM:SS` duration parsing.
- Diagnostics (no source, zero period, past target, unknown format codes),
  tooltip summary, serialization that never resurrects a running timer,
  presets: starting_soon / break / subathon / count_up.
- Deterministic: module never reads a clock or executes OBS actions;
  host supplies time and applies text/scene intents.

Calls that depend on the time need `now_ms`. For a timer that ends at a set date and
time, `add_time` moves that end and `set_time` is refused.
