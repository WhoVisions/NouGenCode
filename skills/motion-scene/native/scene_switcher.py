"""Advanced scene switcher — native reversal (Dave donor, 2026-12-21).

Provenance: OBS Advanced Scene Switcher resource page
(obsproject.com/forum/resources/advanced-scene-switcher.395/),
supplied by Dave as reference. Invariants reversed, donor plugin
not downloaded/installed/copied, zero external dependencies, no
OBS runtime required.

Donor invariant, in one line: macros — a list of conditions under
which a list of actions is performed — polled continuously.

Reversed natively as a deterministic macro engine:

  * Condition catalog (donor types): audio, clipboard, cursor,
    date/time, display, file, filter, folder watch, hotkey, idle,
    midi, macro, media, obs statistics, openvr, plugin state,
    process, profile, queue, recording, replay buffer, run, scene,
    scene item order/transform/visibility, slide show, source,
    streaming, studio mode, timer, transition, twitch, usb,
    variable, video, virtual camera, websocket, window.
    A condition reads one named field from a host-supplied state
    snapshot and compares it (eq/ne/gt/gte/lt/lte/contains/in/
    between/is_true/is_false). The engine never probes the OS,
    network, or OBS itself — the host fills the snapshot, so every
    tick is reproducible from its inputs.
  * Action catalog (donor types): audio, clipboard, file, filter,
    http, hotkey, midi, macro, media, osc, plugin state, profile,
    projector, queue, random, recording, replay buffer, run,
    scene collection, scene item lock/order/transform/visibility,
    screenshot, sequence, source, streaming, studio mode,
    switch scene, tray notification, timer, transition, twitch,
    variable, virtual camera, wait, websocket, window.
    Actions are emitted as intents for the host to execute; the
    engine executes nothing itself. Variable and timer actions
    mutate engine state (they are pure); everything else is an
    intent. Dangerous donor actions (run/http/websocket/file/
    clipboard/hotkey/twitch) are refused unless the macro opts in
    by name via ``allow`` — never silently armed.
  * Macro semantics: ALL/ANY condition logic, optional else
    actions, edge trigger (fire on false->true, default) or level
    trigger (fire every tick while true), per-macro cooldown,
    hold time (conditions must stay true N seconds), enable/
    disable, priority ordering, run-once.
  * Composition: sequence (ordered steps with waits), queue
    (named FIFO drained one action per tick), random (seeded,
    deterministic pick among branches), macro action (run another
    macro by name, depth-capped against recursion), wait (delays
    the rest of the action list via the tick scheduler).
  * Variables: typed store macros can set/increment/compare —
    the donor's variable condition/action pair.
  * Timers: named countdowns started by timer actions, readable
    as timer conditions (expired / remaining comparisons).
  * Determinism: time is an explicit tick argument, randomness is
    seeded per engine; same macros + same snapshots + same ticks
    = same intents, byte for byte. No wall clock in values.
"""
from __future__ import annotations

import math
import random as _random
from dataclasses import dataclass, field

CONDITION_TYPES = (
    "audio", "clipboard", "cursor", "date_time", "display", "file",
    "filter", "folder_watch", "hotkey", "idle", "midi", "macro",
    "media", "obs_statistics", "openvr", "plugin_state", "process",
    "profile", "queue", "recording", "replay_buffer", "run", "scene",
    "scene_item_order", "scene_item_transform",
    "scene_item_visibility", "slide_show", "source", "streaming",
    "studio_mode", "timer", "transition", "twitch", "usb",
    "variable", "video", "virtual_camera", "websocket", "window",
)

ACTION_TYPES = (
    "audio", "clipboard", "file", "filter", "http", "hotkey",
    "midi", "macro", "media", "osc", "plugin_state", "profile",
    "projector", "queue", "random", "recording", "replay_buffer",
    "run", "scene_collection", "scene_item_lock",
    "scene_item_order", "scene_item_transform",
    "scene_item_visibility", "screenshot", "sequence", "source",
    "streaming", "studio_mode", "switch_scene", "tray_notification",
    "timer", "transition", "twitch", "variable", "virtual_camera",
    "wait", "websocket", "window",
)

# Donor actions that reach outside the show. Refused unless a macro
# names them in ``allow``; even then they are emitted as intents,
# never executed by this engine.
GATED_ACTIONS = frozenset(
    {"run", "http", "websocket", "file", "clipboard", "hotkey",
     "twitch", "osc", "midi"})

OPERATORS = ("eq", "ne", "gt", "gte", "lt", "lte", "contains",
             "in", "between", "is_true", "is_false")

MAX_MACRO_DEPTH = 8
MAX_ACTIONS_PER_TICK = 1000        # macros calling macros multiply; depth alone is no bound
FIRED_LOG_LIMIT = 1000             # newest intents kept in Engine.fired_log


@dataclass
class Condition:
    type: str                      # one of CONDITION_TYPES
    field_name: str = ""           # snapshot key; defaults to type
    op: str = "is_true"
    value: object = None
    negate: bool = False

    def validate(self) -> list[str]:
        errs = []
        if self.type not in CONDITION_TYPES:
            errs.append(f"unknown condition type {self.type!r}")
        if self.op not in OPERATORS:
            errs.append(f"unknown operator {self.op!r}")
        if self.op == "between" and not (
                isinstance(self.value, (list, tuple))
                and len(self.value) == 2):
            errs.append("between needs a [low, high] value")
        return errs

    def evaluate(self, snapshot: dict, engine: "Engine") -> bool:
        if self.type == "variable":
            actual = engine.variables.get(self.field_name or self.type)
        elif self.type == "timer":
            actual = engine.timer_remaining(self.field_name)
        elif self.type == "macro":
            actual = engine.macro_active.get(self.field_name, False)
        elif self.type == "queue":
            actual = len(engine.queues.get(self.field_name, []))
        else:
            actual = snapshot.get(self.field_name or self.type)
        result = _compare(actual, self.op, self.value)
        if result is None:
            return False        # unknown never matches, negated or not
        return (not result) if self.negate else result


def _compare(actual, op: str, value) -> bool | None:
    """True or False, or None when the answer cannot be known."""
    if actual is None or (isinstance(actual, float) and math.isnan(actual)):
        return None             # unknown stays unknown, never guessed
    if op == "is_true":
        return actual is True or (actual is not None and actual != 0
                                  and actual != "" and actual is not False)
    if op == "is_false":
        return not _compare(actual, "is_true", None)
    try:
        if op == "eq":
            return actual == value
        if op == "ne":
            return actual != value
        if op == "gt":
            return actual > value
        if op == "gte":
            return actual >= value
        if op == "lt":
            return actual < value
        if op == "lte":
            return actual <= value
        if op == "contains":
            return value in actual
        if op == "in":
            return actual in value
        if op == "between":
            return value[0] <= actual <= value[1]
    except TypeError:
        return None             # not comparable, so not known
    return None


@dataclass
class Action:
    type: str                      # one of ACTION_TYPES
    target: str = ""               # scene/source/variable/macro name
    value: object = None
    # composition payloads
    steps: list = field(default_factory=list)     # sequence/random
    seconds: float = 0.0                          # wait/timer

    def validate(self) -> list[str]:
        errs = []
        if self.type not in ACTION_TYPES:
            errs.append(f"unknown action type {self.type!r}")
        if self.type == "switch_scene" and not self.target:
            errs.append("switch_scene needs a target scene")
        if self.type in ("sequence", "random") and not self.steps:
            errs.append(f"{self.type} needs steps")
        if self.type in ("wait", "timer") and not (
                math.isfinite(self.seconds) and self.seconds >= 0):
            errs.append(f"{self.type} seconds must be >= 0")
        if self.type == "variable" and _step_of(self.value) is None:
            errs.append(f"variable step {self.value!r} is not a number")
        for step in self.steps:
            errs += step.validate()
        return errs

    def intent(self, macro_name: str, now: float) -> dict:
        return {"macro": macro_name, "action": self.type,
                "target": self.target, "value": self.value,
                "at": now}


def _step_of(value):
    """The signed step of a "+=n" / "-=n" value, None when n is not a number,
    and 0.0 for a plain value."""
    if not (isinstance(value, str) and value[:2] in ("+=", "-=")):
        return 0.0
    try:
        step = float(value[2:])
    except ValueError:
        return None
    if not math.isfinite(step):
        return None
    return step if value[0] == "+" else -step


@dataclass
class Macro:
    name: str
    conditions: list = field(default_factory=list)
    actions: list = field(default_factory=list)
    else_actions: list = field(default_factory=list)
    logic: str = "all"             # "all" | "any"
    trigger: str = "edge"          # "edge" | "level"
    cooldown_s: float = 0.0
    hold_s: float = 0.0            # conditions true this long first
    enabled: bool = True
    priority: int = 0              # lower runs first
    run_once: bool = False
    allow: tuple = ()              # gated action types opted into

    def validate(self) -> list[str]:
        errs = []
        if not self.name.strip():
            errs.append("macro name required")
        if not self.conditions:
            errs.append(f"{self.name}: at least one condition required")
        if not self.actions:
            errs.append(f"{self.name}: at least one action required")
        if self.logic not in ("all", "any"):
            errs.append(f"{self.name}: logic must be all|any")
        if self.trigger not in ("edge", "level"):
            errs.append(f"{self.name}: trigger must be edge|level")
        if self.cooldown_s < 0 or self.hold_s < 0:
            errs.append(f"{self.name}: cooldown/hold must be >= 0")
        for c in self.conditions:
            errs += [f"{self.name}: {e}" for e in c.validate()]
        for a in self.actions + self.else_actions:
            errs += [f"{self.name}: {e}" for e in a.validate()]
            for gated in _gated_in(a):
                if gated not in self.allow:
                    errs.append(
                        f"{self.name}: gated action {gated!r} refused "
                        f"— name it in allow to arm it")
        return errs


def _gated_in(action: Action) -> list[str]:
    found = [action.type] if action.type in GATED_ACTIONS else []
    for step in action.steps:
        found += _gated_in(step)
    return found


class Engine:
    """Deterministic macro engine. Host supplies snapshots + time."""

    def __init__(self, macros: list[Macro], seed: int = 0):
        errs: list[str] = []
        names = [m.name for m in macros]
        if len(names) != len(set(names)):
            errs.append("macro names must be unique")
        for m in macros:
            errs += m.validate()
        if errs:
            raise ValueError("; ".join(errs))
        self.macros = sorted(macros, key=lambda m: (m.priority, m.name))
        self.variables: dict = {}
        self.timers: dict[str, float] = {}      # name -> expiry tick
        self.queues: dict[str, list] = {}
        self.macro_active: dict[str, bool] = {}
        self._rng = _random.Random(seed)
        self._now = 0.0
        self._was_true: dict[str, bool] = {}
        self._true_since: dict[str, float] = {}
        self._last_fired: dict[str, float] = {}
        self._done_once: set[str] = set()
        self._scheduled: list[tuple[float, int, Action, str, str]] = []
        self._seq = 0
        self._left = MAX_ACTIONS_PER_TICK
        self.fired_log: list[dict] = []

    # -- state helpers -------------------------------------------------
    def timer_remaining(self, name: str):
        if name not in self.timers:
            return None
        return max(0.0, self.timers[name] - self._now)

    def set_enabled(self, name: str, enabled: bool) -> None:
        for m in self.macros:
            if m.name == name:
                m.enabled = enabled
                if not enabled:
                    self.macro_active[name] = False   # others may test it before the next pass
                    self._was_true[name] = False
                    self._true_since.pop(name, None)
                    # Its delayed steps go too, or a disabled macro still acts.
                    self._scheduled = [s for s in self._scheduled
                                       if name not in (s[3], s[4])]
                return
        raise KeyError(name)

    # -- main tick -----------------------------------------------------
    def tick(self, snapshot: dict, now: float) -> list[dict]:
        """Advance to ``now``; return action intents due this tick."""
        if not math.isfinite(now) or now < self._now:
            raise ValueError("tick time must be a number and must not go backwards")
        self._now = now
        self._left = MAX_ACTIONS_PER_TICK
        intents: list[dict] = []
        intents += self._drain_scheduled(now)
        intents += self._drain_queues(now)
        for macro in self.macros:
            if not macro.enabled or macro.name in self._done_once:
                self.macro_active[macro.name] = False
                continue
            results = [c.evaluate(snapshot, self)
                       for c in macro.conditions]
            truth = all(results) if macro.logic == "all" else any(results)
            self.macro_active[macro.name] = truth
            if truth:
                self._true_since.setdefault(macro.name, now)
            else:
                self._true_since.pop(macro.name, None)
            held = truth and (now - self._true_since[macro.name]
                              >= macro.hold_s)
            # ``acted``: the actions have run for this stretch of truth.
            acted = self._was_true.get(macro.name, False)
            cooled = (now - self._last_fired.get(macro.name, -1e18)
                      >= macro.cooldown_s)
            # No room left this tick: leave ``acted`` alone, so the macro runs on
            # the next tick instead of being marked done with nothing done.
            full = self._left <= 0
            if held and cooled and (macro.trigger == "level" or not acted):
                if full:
                    continue
                if macro.else_actions and not acted:
                    self._drop_waiting(macro.name)
                intents += self._run_actions(macro.name, macro.actions,
                                             now, depth=0)
                self._last_fired[macro.name] = now
                acted = True
                if macro.run_once:
                    self._done_once.add(macro.name)
            elif not truth and acted:
                if full and macro.else_actions:
                    continue
                # The way back is never held by the cooldown, or the show stays
                # on the fallback. The cooldown only spaces out the way there,
                # and a rising edge inside it waits instead of being lost.
                if macro.else_actions:
                    self._drop_waiting(macro.name)
                intents += self._run_actions(macro.name, macro.else_actions,
                                             now, depth=0)
                acted = False
            self._was_true[macro.name] = acted
        self.fired_log += intents
        del self.fired_log[:-FIRED_LOG_LIMIT]
        return intents

    # -- action execution (intents + pure state) -----------------------
    def _drop_waiting(self, name: str) -> None:
        """Forget delayed steps this macro started, also through other macros:
        the condition has flipped, so the other list decides where it ends.
        Without an else list there is no other list, and the steps finish."""
        self._scheduled = [s for s in self._scheduled if s[4] != name]

    def _run_actions(self, owner: str, actions: list, now: float,
                     depth: int, root: str = "") -> list[dict]:
        """Run a list in order. Sequences and random picks are opened in place,
        so a wait anywhere in them delays everything after it. ``root`` is the
        macro whose condition started this, when another macro called ``owner``."""
        root = root or owner
        intents: list[dict] = []
        pending = list(actions)
        delay = 0.0
        while pending:
            action = pending.pop(0)
            if action.type == "sequence":
                pending[:0] = action.steps
            elif action.type == "random":
                pending.insert(0, action.steps[self._rng.randrange(len(action.steps))])
            elif action.type == "wait":
                delay += action.seconds
            elif delay > 0:
                self._seq += 1
                self._scheduled.append((now + delay, self._seq, action, owner, root))
            else:
                intents += self._run_one(owner, action, now, depth, root)
        return intents

    def _run_one(self, owner: str, action: Action, now: float,
                 depth: int, root: str) -> list[dict]:
        self._left -= 1
        if self._left < 0:
            return [] if self._left < -1 else [self._note(owner, action, "action-cap")]
        t = action.type
        if t == "variable":
            if not self._apply_variable(action):
                return [self._note(owner, action, "not-a-number")]
        elif t == "timer":
            self.timers[action.target] = now + action.seconds
        elif t == "queue":
            self.queues.setdefault(action.target, []).extend(action.steps)
        elif t == "macro":
            if depth >= MAX_MACRO_DEPTH:
                return [self._note(owner, action, "depth-cap")]
            target = next((m for m in self.macros
                           if m.name == action.target), None)
            if target is None or not target.enabled:
                return [self._note(owner, action, "missing-or-disabled")]
            return self._run_actions(target.name, target.actions, now,
                                     depth + 1, root)
        return [action.intent(owner, now)]

    def _note(self, owner: str, action: Action, why: str) -> dict:
        return {"macro": owner, "action": action.type, "target": action.target,
                "value": why, "at": self._now}

    def _apply_variable(self, action: Action) -> bool:
        name, value = action.target, action.value
        step = _step_of(value)
        if isinstance(value, str) and value[:2] in ("+=", "-="):
            before = self.variables.get(name, 0)
            if step is None or not isinstance(before, (int, float)):
                return False
            value = before + step
        self.variables[name] = value
        return True

    def _drain_scheduled(self, now: float) -> list[dict]:
        due = [s for s in self._scheduled if s[0] <= now]
        self._scheduled = [s for s in self._scheduled if s[0] > now]
        intents = []
        for _, _, action, owner, root in sorted(due, key=lambda s: s[:2]):
            intents += self._run_one(owner, action, now, 0, root)
        return intents

    def _drain_queues(self, now: float) -> list[dict]:
        intents = []
        for name in sorted(self.queues):
            if self.queues[name]:
                intents += self._run_actions(
                    f"queue:{name}", [self.queues[name].pop(0)], now, depth=0)
        return intents


def switch_on_silence(scene: str, fallback: str,
                      threshold_db: float = -50.0,
                      hold_s: float = 5.0) -> Macro:
    """Canonical donor use: audio goes quiet -> cut to fallback scene,
    audio returns -> cut back. Else-actions carry the return leg."""
    return Macro(
        name="silence-fallback",
        conditions=[Condition("audio", "mic_db", "lt", threshold_db)],
        actions=[Action("switch_scene", fallback)],
        else_actions=[Action("switch_scene", scene)],
        hold_s=hold_s)
