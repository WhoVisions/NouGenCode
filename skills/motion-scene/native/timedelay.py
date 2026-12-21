"""Dynamic delay: ring buffer of timestamped frames, eased playback-speed
control (rewind / slow-mo / fast-forward / pause), skip begin/end."""
from collections import deque
from .easing import ease_out_cubic

SPEEDS = {"backward": -1.0, "pause": 0.0, "slow": 0.5, "forward": 1.0, "fast": 2.0}

def buffer_bytes(frames, width, height, bytes_per_pixel=4):
    return frames * width * height * bytes_per_pixel

class TimeDelay:
    def __init__(self, capacity_seconds=10.0, fps=24, ease_seconds=0.4):
        self.capacity = capacity_seconds; self.fps = fps
        self.ease_seconds = ease_seconds
        self.frames = deque()          # (timestamp, payload)
        self.playhead = None           # timestamp being shown
        self.speed = 1.0; self._speed_from = 1.0; self._speed_at = 0.0
        self._last_tick = None; self.live_head = None

    def push(self, ts, payload):
        self.frames.append((ts, payload))
        if self.playhead is None: self.playhead = ts
        self.live_head = ts
        while self.frames and ts - self.frames[0][0] > self.capacity:
            self.frames.popleft()
        if self.frames and self.playhead < self.frames[0][0]:
            self.playhead = self.frames[0][0]

    def set_speed(self, name_or_value, now):
        self._speed_from = self.current_speed(now)
        self.speed = SPEEDS[name_or_value] if isinstance(name_or_value, str) else float(name_or_value)
        self._speed_at = now

    def current_speed(self, now):
        if self.ease_seconds <= 0: return self.speed
        t = min(1.0, max(0.0, (now - self._speed_at) / self.ease_seconds))
        return self._speed_from + (self.speed - self._speed_from) * ease_out_cubic(t)

    def tick(self, now):
        if self._last_tick is not None and self.playhead is not None:
            dt = now - self._last_tick
            self.playhead += self.current_speed(now) * dt
            if self.live_head is not None: self.live_head += dt
            if self.frames:
                lo = self.frames[0][0]
                hi = self.live_head if self.live_head is not None else self.frames[-1][0]
                self.playhead = min(hi, max(lo, self.playhead))
        self._last_tick = now
        return self.frame()

    def frame(self):
        best = None
        for ts, payload in self.frames:
            if ts <= self.playhead: best = payload
            else: break
        return best

    def skip_begin(self):
        if self.frames: self.playhead = self.frames[0][0]
    def skip_end(self):
        if self.frames: self.playhead = self.frames[-1][0]

    def delay(self):
        if not self.frames or self.playhead is None: return 0.0
        return (self.live_head if self.live_head is not None else self.frames[-1][0]) - self.playhead

    def readout(self, now):
        return {"speed_pct": round(self.current_speed(now) * 100),
                "target_pct": round(self.speed * 100),
                "delay_s": round(self.delay(), 3)}
