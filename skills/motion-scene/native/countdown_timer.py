"""NouGen native countdown timers.

Provenance: OBS Forum resource ashmanix-countdown-timer.1610 (Ashmanix),
feature behaviour reversed from its public wiki only. Donor not downloaded,
installed, or copied. Dependency-free and deterministic: the host supplies
monotonic/epoch milliseconds; this module never reads a clock, touches OBS,
or executes scene/text changes. It emits intents and display frames.
"""
from __future__ import annotations

import re
from dataclasses import asdict, dataclass, field

UNITS = ("days", "hours", "minutes", "seconds")
UNIT_SECONDS = {"days": 86400, "hours": 3600, "minutes": 60, "seconds": 1}
TEMPLATE_CODES = ("%time%", "%days2%", "%hours2%", "%minutes2%", "%seconds2%",
                  "%days%", "%hours%", "%minutes%", "%seconds%")
VENDOR_NAME = "nougen-countdown-timer"  # native name; donor name is provenance only
HOTKEYS = {
    "add_new_timer": "add", "start_all_timers": "play_all",
    "stop_all_timers": "stop_all", "start_countdown_timer": "period_play",
    "pause_countdown_timer": "period_pause", "set_countdown_timer": "period_set",
    "start_countdown_to_time": "to_time_play", "stop_countdown_to_time": "to_time_stop",
}


def parse_duration(value):
    """Parse ms int, or DD:HH:MM:SS / HH:MM:SS / MM:SS into milliseconds."""
    if isinstance(value, (int, float)):
        if value < 0:
            raise ValueError("duration must be >= 0")
        return int(value)
    parts = str(value).strip().split(":")
    if not 2 <= len(parts) <= 4 or any(not p.isdigit() for p in parts):
        raise ValueError(f"bad duration {value!r}; want DD:HH:MM:SS")
    nums = [int(p) for p in parts]
    while len(nums) < 4:
        nums.insert(0, 0)
    d, h, m, s = nums
    if h > 23 or m > 59 or s > 59:
        raise ValueError("hours/minutes/seconds out of range")
    return (((d * 24 + h) * 60 + m) * 60 + s) * 1000


def split_parts(total_seconds, units=UNITS):
    """Displayed parts; time in an unselected unit folds into the next selected
    smaller one, and anything below the smallest selected unit is not shown."""
    units = tuple(u for u in UNITS if u in units)
    if not units:
        raise ValueError("at least one display unit required")
    remaining = max(0, int(total_seconds))
    parts = {}
    for unit in UNITS:
        if unit in units:
            parts[unit], remaining = divmod(remaining, UNIT_SECONDS[unit])
        else:
            parts[unit] = 0  # not shown; its time stays in ``remaining``
    return parts


def format_time(ms, units=UNITS, leading_zero=True, ceil_seconds=True):
    seconds = max(0, int(ms)) / 1000
    total = int(seconds + 0.999999) if ceil_seconds and seconds else int(seconds)
    parts = split_parts(total, units)
    selected = [u for u in UNITS if u in units]
    fmt = (lambda v: f"{v:02d}") if leading_zero else str
    return ":".join(fmt(parts[u]) for u in selected), parts


@dataclass
class ColorRule:
    min_ms: int
    max_ms: int
    color: str

    def __post_init__(self):
        if self.min_ms < 0 or self.max_ms <= self.min_ms:
            raise ValueError("colour rule needs 0 <= min < max")
        if not re.fullmatch(r"#[0-9a-fA-F]{6}", self.color or ""):
            raise ValueError("colour must be #RRGGBB")


@dataclass
class TimerConfig:
    timer_id: str = "timer-1"
    mode: str = "period"              # period | datetime
    duration_ms: int = 300_000
    target_epoch_ms: int | None = None
    count_up: bool = False
    steady_second: bool = False       # period only: exactly 1s per tick call
    source: str | None = None         # optional text source name (intent only)
    start_on_stream_start: bool = False
    reset_on_stream_start: bool = False
    end_message: str | None = None    # may contain %time%
    end_scene: str | None = None
    units: tuple = UNITS
    leading_zero: bool = True
    format_output: str | None = None
    main_color: str | None = None
    color_rules: list = field(default_factory=list)

    def __post_init__(self):
        if not self.timer_id.strip():
            raise ValueError("timer_id required")
        if self.mode not in ("period", "datetime"):
            raise ValueError("mode must be period or datetime")
        if self.duration_ms < 0:
            raise ValueError("duration_ms must be >= 0")
        if self.mode == "datetime" and self.target_epoch_ms is None:
            raise ValueError("datetime mode needs target_epoch_ms")
        if self.steady_second and self.mode != "period":
            raise ValueError("steady_second is period-timer only")
        self.units = tuple(u for u in UNITS if u in self.units)
        if not self.units:
            raise ValueError("at least one display unit required")
        self.color_rules = [r if isinstance(r, ColorRule) else ColorRule(**r)
                            for r in self.color_rules]
        rules = sorted(self.color_rules, key=lambda r: r.min_ms)
        for a, b in zip(rules, rules[1:]):
            if b.min_ms < a.max_ms:
                raise ValueError("colour rules must not overlap")
        if self.main_color and not re.fullmatch(r"#[0-9a-fA-F]{6}", self.main_color):
            raise ValueError("main_color must be #RRGGBB")


class CountdownTimer:
    def __init__(self, config=None):
        self.config = config or TimerConfig()
        self.state = "idle"  # idle | running | paused | completed
        self.remaining_ms = self.config.duration_ms
        self._anchor_ms = None
        self._anchor_remaining = self.remaining_ms
        self._end_fired = False

    # -- setup -------------------------------------------------------------
    def set_period(self, days=0, hours=0, minutes=0, seconds=0):
        ms = (((days*24+hours)*60+minutes)*60+seconds)*1000
        if ms < 0: raise ValueError("period must be >= 0")
        self.config.mode, self.config.duration_ms = "period", ms
        return self.reset()

    def set_datetime(self, target_epoch_ms):
        self.config.mode, self.config.target_epoch_ms = "datetime", int(target_epoch_ms)
        self.config.steady_second = False  # period timers only
        self.state, self._end_fired = "idle", False
        return self

    def reset(self):
        self.state, self._end_fired, self._anchor_ms = "idle", False, None
        self.remaining_ms = 0 if self.config.count_up and self.config.mode == "period" \
            else self.config.duration_ms
        if self.config.count_up:
            self.remaining_ms = self.config.duration_ms  # remaining drives both views
        return self

    # -- transport ---------------------------------------------------------
    def play(self, now_ms, epoch_ms=None):
        if now_ms is None:
            raise ValueError("play needs now_ms")
        if self.config.mode == "period" and not self.config.steady_second:
            self._sync(now_ms)  # already running: keep the time that has passed
        if self.config.mode == "datetime":
            if epoch_ms is None:
                raise ValueError("datetime play needs epoch_ms")
            self.remaining_ms = max(0, self.config.target_epoch_ms - int(epoch_ms))
            if self.state == "idle":
                self.config.duration_ms = self.remaining_ms
        if self.state == "completed":
            self.reset()
            if self.config.mode == "datetime":
                self.remaining_ms = max(0, self.config.target_epoch_ms - int(epoch_ms))
        self.state, self._anchor_ms = "running", int(now_ms)
        self._anchor_remaining, self._end_fired = self.remaining_ms, False
        return [self._event("started")]

    def pause(self, now_ms=None):
        if self.state == "running" and now_ms is not None and not self.config.steady_second:
            self._sync(now_ms)
        if self.state != "running":
            return []  # nothing was running, so nothing changed
        self.state = "paused"
        return [self._event("paused")]

    stop = pause

    def _sync(self, now_ms):
        if self.state != "running" or self._anchor_ms is None:
            return
        elapsed = max(0, int(now_ms) - self._anchor_ms)
        self.remaining_ms = max(0, self._anchor_remaining - elapsed)
        # Move both halves of the anchor together, so a later add_time/set_time
        # never has this stretch of time taken off it twice.
        self._anchor_ms += elapsed
        self._anchor_remaining = self.remaining_ms

    def tick(self, now_ms, epoch_ms=None):
        """Advance and return a display frame. Timestamp mode is exact under
        dropped frames; steady mode moves exactly one second per call."""
        events = []
        if self.state == "running":
            if self.config.steady_second:
                self.remaining_ms = max(0, self.remaining_ms - 1000)
            elif self.config.mode == "datetime" and epoch_ms is not None:
                self.remaining_ms = max(0, self.config.target_epoch_ms - int(epoch_ms))
                self._anchor_remaining = self.remaining_ms
                if now_ms is not None:  # or pause() takes this stretch off again
                    self._anchor_ms = int(now_ms)
            else:
                self._sync(now_ms)
            if self.remaining_ms <= 0:
                self.state = "completed"
                if not self._end_fired:
                    self._end_fired = True
                    events.append(self._event("completed"))
                    if self.config.end_message:
                        events.append({"type": "end_message", "timer_id": self.config.timer_id,
                                       "source": self.config.source,
                                       "text": self.render(self.config.end_message)})
                    if self.config.end_scene:
                        events.append({"type": "switch_scene", "timer_id": self.config.timer_id,
                                       "scene": self.config.end_scene})
            else:
                events.append({"type": "timer_tick", "timer_id": self.config.timer_id,
                               "time_display": self.text(), "time_left_ms": self.remaining_ms})
        return self.frame(events)

    # -- mutation ----------------------------------------------------------
    def add_time(self, value, now_ms=None):
        """Add time. Pass ``now_ms`` on a running timer; without it the last tick counts as now."""
        ms = parse_duration(value)
        if now_ms is not None and not self.config.steady_second:
            self._sync(now_ms)
        if self.config.mode == "datetime":
            self.config.target_epoch_ms += ms  # the target drives the next tick
        self.remaining_ms += ms
        self.config.duration_ms += ms
        self._anchor_remaining = self.remaining_ms
        if self.state == "completed" and ms:
            self.state, self._end_fired = "paused", False
        return self

    def set_time(self, value, now_ms=None):
        if self.config.mode == "datetime":
            raise ValueError("a datetime timer counts to its target; use set_datetime")
        ms = parse_duration(value)  # before anything changes
        if now_ms is not None and not self.config.steady_second:
            self._sync(now_ms)
        self.remaining_ms = self.config.duration_ms = ms
        self._anchor_remaining = self.remaining_ms
        self._end_fired = False
        if self.state == "completed":
            self.state = "idle"
        return self

    # -- display -----------------------------------------------------------
    @property
    def display_ms(self):
        return max(0, self.config.duration_ms - self.remaining_ms) \
            if self.config.count_up else self.remaining_ms

    def text(self):
        plain, _ = format_time(self.display_ms, self.config.units,
                               self.config.leading_zero,
                               ceil_seconds=not self.config.count_up)
        return self.render(self.config.format_output) if self.config.format_output else plain

    def render(self, template):
        plain, parts = format_time(self.display_ms, self.config.units,
                                   self.config.leading_zero,
                                   ceil_seconds=not self.config.count_up)
        values = {"%time%": plain}
        for unit in UNITS:
            values[f"%{unit}%"] = str(parts[unit])
            values[f"%{unit}2%"] = f"{parts[unit]:02d}"
        out = template
        for code in TEMPLATE_CODES:
            out = out.replace(code, values[code])
        return out

    def color(self):
        for rule in self.config.color_rules:
            if rule.min_ms <= self.remaining_ms < rule.max_ms:
                return rule.color
        return self.config.main_color

    def frame(self, events=None):
        return {"timer_id": self.config.timer_id, "state": self.state,
                "text": self.text(), "source": self.config.source,
                "color": self.color(), "time_left_ms": self.remaining_ms,
                "events": events or []}

    def _event(self, state):
        return {"type": "state_changed", "timer_id": self.config.timer_id,
                "state": state, "text": self.text(), "source": self.config.source}

    def summary(self):
        c = self.config
        return (f"{c.timer_id}: {c.mode} {'up' if c.count_up else 'down'} "
                f"{format_time(c.duration_ms)[0]} source={c.source or '-'} "
                f"end_scene={c.end_scene or '-'}")

    def diagnostics(self, epoch_ms=None):
        issues, c = [], self.config
        if not c.source:
            issues.append("no text source selected (display frame only)")
        if c.mode == "period" and c.duration_ms == 0:
            issues.append("zero-length period timer")
        if c.mode == "datetime" and epoch_ms is not None and c.target_epoch_ms <= epoch_ms:
            issues.append("target datetime is in the past")
        if c.format_output:
            unknown = set(re.findall(r"%[a-z0-9]+%", c.format_output)) - set(TEMPLATE_CODES)
            if unknown:
                issues.append(f"unknown format codes: {sorted(unknown)}")
        if c.end_scene is not None and not c.end_scene.strip():
            issues.append("end scene enabled but blank")
        return issues

    def to_dict(self):
        data = asdict(self.config)
        data["units"] = list(self.config.units)
        return {"config": data, "state": self.state, "remaining_ms": self.remaining_ms}

    @classmethod
    def from_dict(cls, data):
        cfg = dict(data["config"]); cfg["units"] = tuple(cfg["units"])
        timer = cls(TimerConfig(**cfg))
        state, remaining = data.get("state", "idle"), int(data["remaining_ms"])
        if state not in ("idle", "running", "paused", "completed"):
            raise ValueError(f"unknown timer state {state!r}")
        if remaining < 0:
            raise ValueError("remaining_ms must be >= 0")
        # never resurrect running across a restart
        timer.state = "paused" if state == "running" else state
        timer.remaining_ms = timer._anchor_remaining = remaining
        return timer


class TimerBank:
    """Ordered multi-timer bank; always holds at least one timer."""

    def __init__(self, timers=None):
        self.timers = list(timers) if timers else [CountdownTimer()]
        ids = [t.config.timer_id for t in self.timers]
        if len(set(ids)) != len(ids):
            raise ValueError(f"duplicate timer_id in {ids}")

    def get(self, timer_id=None):
        if timer_id is None:
            return self.timers[0]
        for timer in self.timers:
            if timer.config.timer_id == timer_id:
                return timer
        raise KeyError(f"unknown timer_id {timer_id!r}")

    def add(self, config=None):
        timer = CountdownTimer(config)
        if any(t.config.timer_id == timer.config.timer_id for t in self.timers):
            raise ValueError(f"duplicate timer_id {timer.config.timer_id!r}")
        self.timers.append(timer)
        return timer

    def delete(self, timer_id):
        if len(self.timers) == 1:
            raise ValueError("cannot delete the only timer")
        self.timers.remove(self.get(timer_id))

    def rename(self, timer_id, new_id):
        if not str(new_id or "").strip():
            raise ValueError("timer_id required")
        if any(t.config.timer_id == new_id for t in self.timers):
            raise ValueError(f"duplicate timer_id {new_id!r}")
        self.get(timer_id).config.timer_id = new_id

    def move(self, timer_id, delta):
        i = self.timers.index(self.get(timer_id))
        j = min(len(self.timers) - 1, max(0, i + delta))
        self.timers.insert(j, self.timers.pop(i))
        return [t.config.timer_id for t in self.timers]

    def play_all(self, now_ms, epoch_ms=None):
        # Check first: failing half way would leave some timers started.
        if now_ms is None:
            raise ValueError("play needs now_ms")
        if epoch_ms is None and any(t.config.mode == "datetime" for t in self.timers):
            raise ValueError("datetime play needs epoch_ms")
        return [e for t in self.timers for e in t.play(now_ms, epoch_ms)]

    def stop_all(self, now_ms=None):
        return [e for t in self.timers for e in t.pause(now_ms)]

    def stream_started(self, now_ms, epoch_ms=None):
        # Checked first, so a refused start leaves every timer as it was.
        if now_ms is None:
            raise ValueError("play needs now_ms")
        if epoch_ms is None and any(t.config.start_on_stream_start and
                                    t.config.mode == "datetime" for t in self.timers):
            raise ValueError("datetime play needs epoch_ms")
        events = []
        for t in self.timers:
            if t.config.start_on_stream_start:
                if t.config.reset_on_stream_start and t.config.mode == "period":
                    t.reset()
                events += t.play(now_ms, epoch_ms)
        return events

    def tick_all(self, now_ms, epoch_ms=None):
        return [t.tick(now_ms, epoch_ms) for t in self.timers]

    def vendor_request(self, request_type, now_ms=None, epoch_ms=None, timer_id=None, **data):
        """OBS-websocket-style vendor dispatch; returns intents/frames only."""
        if request_type == "play_all":
            return self.play_all(now_ms, epoch_ms)
        if request_type == "stop_all":
            return self.stop_all(now_ms)
        timer = self.get(timer_id)
        if request_type in ("period_play", "to_time_play"):
            return timer.play(now_ms, epoch_ms)
        if request_type in ("period_pause", "to_time_stop"):
            return timer.pause(now_ms)
        if request_type == "period_set":
            timer.reset(); return [timer.frame()]
        if request_type == "add_time":
            timer.add_time(data["time_to_add"], now_ms); return [timer.frame()]
        if request_type == "set_time":
            timer.set_time(data["time_to_set"], now_ms); return [timer.frame()]
        raise ValueError(f"unknown request_type {request_type!r}")

    def hotkey(self, name, now_ms=None, epoch_ms=None, timer_id=None):
        if name not in HOTKEYS:
            raise ValueError(f"unknown hotkey {name!r}")
        action = HOTKEYS[name]
        if action == "add":
            n = len(self.timers) + 1
            while any(t.config.timer_id == f"timer-{n}" for t in self.timers):
                n += 1
            return self.add(TimerConfig(timer_id=f"timer-{n}")).frame()
        return self.vendor_request(action, now_ms, epoch_ms, timer_id)


def preset(name, timer_id="timer-1"):
    presets = {
        "starting_soon": TimerConfig(timer_id, duration_ms=300_000, units=("minutes", "seconds"),
                                     format_output="Starting in %time%",
                                     end_message="We're live!", start_on_stream_start=True),
        "break": TimerConfig(timer_id, duration_ms=600_000, units=("minutes", "seconds"),
                             format_output="Back in %time%", end_message="Back now"),
        "subathon": TimerConfig(timer_id, duration_ms=3_600_000, steady_second=True,
                                color_rules=[ColorRule(0, 60_000, "#ff3b30"),
                                             ColorRule(60_000, 300_000, "#ffcc00")],
                                main_color="#ffffff"),
        "count_up": TimerConfig(timer_id, duration_ms=3_600_000, count_up=True),
    }
    if name not in presets:
        raise ValueError(f"unknown preset {name!r}; want {sorted(presets)}")
    return CountdownTimer(presets[name])
