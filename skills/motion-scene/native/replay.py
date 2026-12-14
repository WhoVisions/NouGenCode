"""Instant replay choreography, reversed native.

Invariant: a rolling buffer holds the last N seconds; on trigger the
buffer is saved to file, a write pause lets the file land, a stinger
covers the switch to a replay scene with live audio muted, the saved
clip plays (optionally slow-mo), then a stinger covers the switch back
and audio is restored. This module owns the timeline math and state;
buffer capture, file IO, and scene switching are surface concerns.
"""
from dataclasses import dataclass, field

RETRIGGER_POLICIES = ("ignore", "queue")


@dataclass
class ReplayChoreography:
    buffer_seconds: float = 30.0
    replay_length_s: float = 10.0
    write_pause_s: float = 1.0
    transition_ms: float = 800.0
    replay_scene: str = "Replay"
    home_scene: str = "Main"
    mute_desktop: bool = True
    mute_mic: bool = True
    speed: float = 1.0          # <1 slow-mo stretches the play phase
    retrigger: str = "ignore"   # trigger while running: ignore | queue

    _started_at: float = field(default=None, repr=False)
    _queued: bool = field(default=False, repr=False)

    def __post_init__(self):
        if self.buffer_seconds <= 0:
            raise ValueError("buffer_seconds must be > 0")
        if self.replay_length_s <= 0:
            raise ValueError("replay_length_s must be > 0")
        if self.replay_length_s > self.buffer_seconds:
            raise ValueError(
                "replay_length_s (%s) exceeds buffer_seconds (%s): "
                "the buffer cannot replay what it never held"
                % (self.replay_length_s, self.buffer_seconds))
        if self.write_pause_s < 0 or self.transition_ms < 0:
            raise ValueError("write_pause_s / transition_ms must be >= 0")
        if not 0 < self.speed <= 4:
            raise ValueError("speed must be in (0, 4]")
        if self.retrigger not in RETRIGGER_POLICIES:
            raise ValueError("retrigger must be one of %r"
                             % (RETRIGGER_POLICIES,))

    # -- derived durations (ms) --------------------------------------
    @property
    def write_ms(self):
        return self.write_pause_s * 1000.0

    @property
    def play_ms(self):
        """Wall-clock play phase; slow-mo stretches it."""
        return self.replay_length_s * 1000.0 / self.speed

    @property
    def play_start_ms(self):
        return self.write_ms + self.transition_ms

    @property
    def play_end_ms(self):
        return self.play_start_ms + self.play_ms

    @property
    def total_ms(self):
        return self.play_end_ms + self.transition_ms

    @property
    def muted_channels(self):
        out = []
        if self.mute_desktop:
            out.append("desktop")
        if self.mute_mic:
            out.append("mic")
        return out

    # -- timeline -----------------------------------------------------
    def timeline(self):
        """Ordered events with absolute ms offsets from trigger."""
        w, t = self.write_ms, self.transition_ms
        ps, pe, tot = self.play_start_ms, self.play_end_ms, self.total_ms
        return [
            {"at_ms": 0.0, "event": "save_buffer",
             "buffer_seconds": self.buffer_seconds,
             "replay_length_s": self.replay_length_s},
            {"at_ms": 0.0, "event": "wait_write", "until_ms": w},
            {"at_ms": w, "event": "stinger_in",
             "duration_ms": t, "to_scene": self.replay_scene},
            {"at_ms": ps, "event": "switch_replay_scene",
             "scene": self.replay_scene},
            {"at_ms": ps, "event": "mute_channels",
             "channels": self.muted_channels},
            {"at_ms": ps, "event": "play",
             "length_s": self.replay_length_s, "speed": self.speed,
             "until_ms": pe},
            {"at_ms": pe, "event": "stinger_out",
             "duration_ms": t, "to_scene": self.home_scene},
            {"at_ms": tot, "event": "switch_back",
             "scene": self.home_scene},
            {"at_ms": tot, "event": "restore_audio",
             "channels": self.muted_channels},
            {"at_ms": tot, "event": "done"},
        ]

    # -- state ---------------------------------------------------------
    def state_at(self, elapsed_ms):
        """Phase + active scene + muted channels at an offset."""
        w, ps, pe, tot = (self.write_ms, self.play_start_ms,
                          self.play_end_ms, self.total_ms)
        if elapsed_ms < 0:
            phase, scene, muted = "idle", self.home_scene, []
        elif elapsed_ms < w:
            phase, scene, muted = "writing", self.home_scene, []
        elif elapsed_ms < ps:
            phase, scene, muted = "stinger_in", self.home_scene, []
        elif elapsed_ms < pe:
            phase, scene = "playing", self.replay_scene
            muted = self.muted_channels
        elif elapsed_ms < tot:
            phase, scene = "stinger_out", self.replay_scene
            muted = self.muted_channels
        else:
            phase, scene, muted = "done", self.home_scene, []
        pos = None
        if phase == "playing":
            pos = (elapsed_ms - ps) / 1000.0 * self.speed
        return {"phase": phase, "scene": scene, "muted": muted,
                "elapsed_ms": elapsed_ms, "total_ms": tot,
                "replay_position_s": pos,
                "done": phase == "done"}

    # -- trigger policy -------------------------------------------------
    def is_running(self, now_ms):
        return (self._started_at is not None
                and now_ms - self._started_at < self.total_ms)

    def trigger(self, now_ms):
        """Start a replay. While running: ignored or queued per policy.
        Returns 'started' | 'ignored' | 'queued'."""
        if self.is_running(now_ms):
            if self.retrigger == "queue" and not self._queued:
                self._queued = True
                return "queued"
            return "ignored"
        self._started_at = now_ms
        self._queued = False
        return "started"

    def poll(self, now_ms):
        """Fire a queued replay once the current one finishes.
        Returns 'started_queued' or None."""
        if self._queued and not self.is_running(now_ms):
            self._started_at = now_ms
            self._queued = False
            return "started_queued"
        return None

    def state_now(self, now_ms):
        if self._started_at is None:
            return self.state_at(-1)
        return self.state_at(now_ms - self._started_at)
