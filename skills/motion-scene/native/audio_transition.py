"""NouGen native audio transitions.

Provenance: OBS Forum resource audio-transition.2117 (OBS Lua - Audio
Transition), feature behaviour reversed from its public description only.
Donor not downloaded, installed, or copied. Dependency-free and
deterministic: the host supplies monotonic milliseconds and applies the
emitted intents to real audio sources; this module never reads a clock,
touches OBS, or changes a mixer itself.

Invariants reversed:
- A transition item controls designated audio source(s) when its scene
  enters or leaves the program scene.
- Effects: mute / unmute (instant), fade (gradual steps to a rest volume,
  unmuting if necessary), ramp (silence first, then adjust up to rest),
  set (instant volume), save (remember volume + mute), restore (return to
  the most recently saved volume + mute).
- Fade/ramp carry a customizable rest volume and transition duration.
- An entering item may restore the prior volume/mute upon leaving.
- Order: scene-item order bottom-to-top, leaving scene processed before
  the entering scene.
- Concurrent fades on one source never stack: a new fader successively
  updates (replaces) the in-progress one; the last one takes precedence.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field

ACTIONS = ("none", "mute", "unmute", "fade", "ramp", "set", "save", "restore")
CURVES = ("linear", "smooth", "perceptual")
MAX_VOLUME = 1.0  # linear rest volume; >100% boost is a host decision
FLOOR_DB = -60.0  # where a perceptual fade meets silence


def clamp_volume(v):
    if math.isnan(float(v)):
        raise ValueError("volume is not a number")
    return max(0.0, min(MAX_VOLUME, float(v)))


def db_to_linear(db):
    if db is None or db == float("-inf"):
        return 0.0
    return clamp_volume(10 ** (float(db) / 20.0))


def linear_to_db(v):
    v = clamp_volume(v)
    return float("-inf") if v <= 0 else 20.0 * math.log10(v)


def ease(curve, t):
    """Deterministic easing on t in [0,1]; endpoints exact."""
    t = max(0.0, min(1.0, float(t)))
    if curve == "linear":
        return t
    if curve == "smooth":  # smoothstep, gentle in/out
        return t * t * (3.0 - 2.0 * t)
    if curve == "perceptual":  # dB-linear: equal loudness steps
        if t <= 0:
            return 0.0
        if t >= 1:
            return 1.0
        return 10 ** ((FLOOR_DB * (1.0 - t)) / 20.0)
    raise ValueError(f"unknown curve {curve!r}; want one of {CURVES}")


def fade_volume(curve, start, rest, t):
    """Volume at ``t`` of a fade; endpoints exact. The perceptual curve moves in
    equal dB steps in both directions, so a fade out is as even as a fade in."""
    t = max(0.0, min(1.0, float(t)))
    if t <= 0:
        return start
    if t >= 1:
        return rest
    if curve == "perceptual":
        a, b = (max(FLOOR_DB, linear_to_db(v)) for v in (start, rest))
        return 10 ** ((a + (b - a) * t) / 20.0)
    return start + (rest - start) * ease(curve, t)


@dataclass
class Effect:
    """One enter/leave effect. rest_volume/duration_ms serve fade/ramp/set."""
    action: str = "none"
    rest_volume: float = 1.0
    duration_ms: int = 1000
    curve: str = "perceptual"
    unmute: bool = True  # set/fade/ramp unmute unless told otherwise

    def __post_init__(self):
        if self.action not in ACTIONS:
            raise ValueError(f"unknown action {self.action!r}; want {ACTIONS}")
        if self.curve not in CURVES:
            raise ValueError(f"unknown curve {self.curve!r}; want {CURVES}")
        if not 0.0 <= float(self.rest_volume) <= MAX_VOLUME:
            raise ValueError("rest_volume must be linear 0..1")
        if int(self.duration_ms) < 0:
            raise ValueError("duration_ms must be >= 0")
        self.rest_volume = float(self.rest_volume)
        self.duration_ms = int(self.duration_ms)


@dataclass
class AudioTransition:
    """One scene item: targets + what happens on enter and on leave."""
    name: str
    targets: tuple
    on_enter: Effect = field(default_factory=Effect)
    on_leave: Effect = field(default_factory=Effect)
    restore_on_leave: bool = False  # save prior state at enter, restore at leave

    def __post_init__(self):
        self.targets = tuple(self.targets)
        if not self.targets:
            raise ValueError("audio transition needs at least one target source")
        if len(set(self.targets)) != len(self.targets):
            raise ValueError("duplicate target in one transition")


@dataclass
class SourceState:
    volume: float = 1.0
    muted: bool = False

    def copy(self):
        return SourceState(self.volume, self.muted)


@dataclass
class _Fader:
    source: str
    start_volume: float
    rest_volume: float
    start_ms: int
    duration_ms: int
    curve: str
    owner: str  # transition name that last claimed this source


class AudioTransitionEngine:
    """Host-fed mixer model. Every method returns intent dicts for the host:
    {"source", "volume"?, "muted"?, "reason"} — apply in order."""

    def __init__(self, sources=None):
        self.state = {}
        for name, cfg in (sources or {}).items():
            st = SourceState(**(cfg or {}))
            self.register(name, st.volume, st.muted)  # same checks as register()
        self.saved = {}    # source -> SourceState, most recent save wins
        self.faders = {}   # source -> _Fader, one per source (last wins)
        self._restore_stack = {}  # transition name -> {source: SourceState}

    # -- registration -----------------------------------------------------
    def register(self, source, volume=1.0, muted=False):
        self.state[source] = SourceState(clamp_volume(volume), bool(muted))

    def _ensure(self, source):
        if source not in self.state:
            self.state[source] = SourceState()
        return self.state[source]

    @staticmethod
    def _unregistered(source, act):
        return {"source": source, "reason": f"{act}:unregistered",
                "diagnostic": "source not registered, state unknown; no-op"}

    # -- faders ------------------------------------------------------------
    def _current_volume(self, source, now_ms):
        f = self.faders.get(source)
        if f is None:
            return self._ensure(source).volume
        if f.duration_ms <= 0 or now_ms >= f.start_ms + f.duration_ms:
            return f.rest_volume
        t = (now_ms - f.start_ms) / f.duration_ms
        return fade_volume(f.curve, f.start_volume, f.rest_volume, t)

    def tick(self, now_ms):
        """Advance faders; emit an intent per still-moving/finishing source."""
        return self._advance(sorted(self.faders), now_ms)

    def _advance(self, sources, now_ms):
        intents = []
        for source in sources:
            f = self.faders[source]
            vol = self._current_volume(source, now_ms)
            done = f.duration_ms <= 0 or now_ms >= f.start_ms + f.duration_ms
            self.state[source].volume = vol
            intents.append({"source": source, "volume": vol,
                            "reason": f"fade:{f.owner}" + (":done" if done else "")})
            if done:
                del self.faders[source]
        return intents

    def active_fades(self):
        return {s: f.owner for s, f in sorted(self.faders.items())}

    # -- effects ------------------------------------------------------------
    def apply_effect(self, transition_name, targets, effect, now_ms, phase):
        intents = []
        for source in targets:
            act = effect.action
            if act == "none":
                continue
            if source not in self.state:
                # Its real volume and mute are unknown. Guessing could blast
                # music or open a muted mic; muting is the only safe action.
                # It stays unregistered: one mute does not tell us its volume.
                intents.append({"source": source, "muted": True, "reason": f"mute:{phase}"}
                               if act == "mute" else self._unregistered(source, act))
                continue
            st = self._ensure(source)
            if act == "save":
                self.saved[source] = SourceState(self._current_volume(source, now_ms),
                                                 st.muted)
                continue
            if act == "restore":
                saved = self.saved.get(source)
                if saved is None:
                    intents.append({"source": source, "reason": "restore:no-save",
                                    "diagnostic": "restore with nothing saved; no-op"})
                    continue
                self.faders.pop(source, None)
                st.volume, st.muted = saved.volume, saved.muted
                intents.append({"source": source, "volume": st.volume,
                                "muted": st.muted, "reason": f"restore:{phase}"})
                continue
            if act == "mute":
                self.faders.pop(source, None)
                st.muted = True
                intents.append({"source": source, "muted": True,
                                "reason": f"mute:{phase}"})
                continue
            if act == "unmute":
                st.muted = False
                intents.append({"source": source, "muted": False,
                                "reason": f"unmute:{phase}"})
                continue
            if act == "set":
                self.faders.pop(source, None)
                st.volume = effect.rest_volume
                intent = {"source": source, "volume": st.volume,
                          "reason": f"set:{phase}"}
                if effect.unmute and st.muted:
                    st.muted = False
                    intent["muted"] = False
                intents.append(intent)
                continue
            if act in ("fade", "ramp"):
                # Last fader wins: replace any in-progress fader, retargeting
                # from the volume it had reached at now_ms (fade) or from
                # silence (ramp silences first, then adjusts up).
                start = 0.0 if act == "ramp" else self._current_volume(source, now_ms)
                if act == "ramp":  # silence before unmuting, or the old level pops
                    st.volume = 0.0
                    intents.append({"source": source, "volume": 0.0,
                                    "reason": "ramp:silence"})
                if effect.unmute and st.muted:
                    st.muted = False
                    intents.append({"source": source, "muted": False,
                                    "reason": f"{act}:unmute"})
                self.faders[source] = _Fader(source, start, effect.rest_volume,
                                             int(now_ms), effect.duration_ms,
                                             effect.curve, transition_name)
                if effect.duration_ms <= 0:
                    intents.extend(self._advance([source], now_ms))  # this source only
                continue
        return intents

    # -- scene transitions ----------------------------------------------------
    @staticmethod
    def _hands_over(item, source, entering):
        """True when the next scene does the same thing to ``source`` and restores
        it later, so restoring in between would only make the level jump."""
        return item.on_leave.action == "none" and any(
            e.restore_on_leave and source in e.targets
            and e.on_enter.action == item.on_enter.action for e in entering or [])

    def scene_transition(self, leaving, entering, now_ms):
        """leaving/entering: AudioTransition lists in scene-item order
        (bottom-to-top). Leaving scene is processed before entering."""
        intents, carried = [], {}
        # When several leaving items hold a level for one source, the oldest is the
        # level from before any of them; the later ones saved a changed level.
        order = {name: i for i, name in enumerate(self._restore_stack)}
        gone = {i.name for i in leaving or [] if i.restore_on_leave}
        oldest = {}  # source -> (place in order, SourceState)
        for name, at in order.items():
            if name in gone:
                for source, prior in self._restore_stack[name].items():
                    oldest.setdefault(source, (at, prior))
        for item in leaving or []:
            if item.restore_on_leave and item.name in self._restore_stack:
                for source in self._restore_stack.pop(item.name):
                    prior = oldest[source][1]
                    if self._hands_over(item, source, entering):
                        carried[source] = prior  # the next scene restores it instead
                        continue
                    self.faders.pop(source, None)
                    st = self._ensure(source)
                    st.volume, st.muted = prior.volume, prior.muted
                    intents.append({"source": source, "volume": st.volume,
                                    "muted": st.muted,
                                    "reason": f"restore-on-leave:{item.name}"})
            intents.extend(self.apply_effect(item.name, item.targets,
                                             item.on_leave, now_ms, "leave"))
        for item in entering or []:
            # Entering twice must not save the already changed level as the prior one.
            if item.restore_on_leave and item.name not in self._restore_stack:
                self._restore_stack[item.name] = {
                    s: carried.get(s) or SourceState(self._current_volume(s, now_ms),
                                                     self.state[s].muted)
                    for s in item.targets if s in self.state}
            elif item.restore_on_leave:  # already on: take over an older level only
                held = self._restore_stack[item.name]
                held.update({s: prior for s, prior in carried.items() if s in held
                             and oldest[s][0] < order.get(item.name, -1)})
            intents.extend(self.apply_effect(item.name, item.targets,
                                             item.on_enter, now_ms, "enter"))
        return intents


def diagnostics(items, known_sources=None):
    """Static checks over a scene's transition items (bottom-to-top)."""
    problems = []
    seen = {}
    for item in items:
        for phase, effect in (("enter", item.on_enter), ("leave", item.on_leave)):
            if effect.action in ("fade", "ramp") and effect.duration_ms == 0:
                problems.append(f"{item.name}: {phase} {effect.action} duration 0 "
                                "is an instant set")
            if effect.action == "fade" and effect.rest_volume == 0:
                problems.append(f"{item.name}: {phase} fade to silence; "
                                "consider mute so state is explicit")
            if effect.action == "ramp" and effect.rest_volume == 0:
                problems.append(f"{item.name}: {phase} ramp to silence is a no-op")
        for source in item.targets:
            if known_sources is not None and source not in known_sources:
                problems.append(f"{item.name}: unknown audio source {source!r}")
            if source in seen:
                problems.append(
                    f"{source!r} targeted by {seen[source]!r} then {item.name!r}; "
                    "last in scene order wins per phase")
            seen[source] = item.name
    return problems


def preset(name):
    """Ready-made transition items for common scene shapes."""
    if name == "duck_music_under_voice":
        return AudioTransition(
            "duck-music", ("Music",),
            on_enter=Effect("fade", rest_volume=db_to_linear(-18), duration_ms=600),
            restore_on_leave=True)
    if name == "brb":
        return [
            # restore, not unmute: a mic muted before the break stays muted after it
            AudioTransition("brb-mic", ("Mic",), on_enter=Effect("mute"),
                            restore_on_leave=True),
            AudioTransition("brb-music", ("Music",),
                            on_enter=Effect("fade", rest_volume=0.8, duration_ms=1500),
                            restore_on_leave=True),
        ]
    if name == "intro_sting":
        return AudioTransition(
            "intro-sting", ("Sting",),
            on_enter=Effect("ramp", rest_volume=0.9, duration_ms=800),
            on_leave=Effect("fade", rest_volume=0.0, duration_ms=1200))
    if name == "mic_only_scene":
        return AudioTransition(
            "mic-only", ("Desktop Audio",), on_enter=Effect("mute"),
            restore_on_leave=True)
    raise ValueError(f"unknown preset {name!r}")
