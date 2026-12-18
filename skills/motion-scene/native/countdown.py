"""Countdown/count-up timer. Events are data: zero fires once, carrying
end message + scene switch. Steady-increment or timestamp mode."""
from datetime import datetime

class Countdown:
    def __init__(self, seconds=None, target=None, count_up=False,
                 end_message=None, end_scene=None, steady=False):
        self.total = float(seconds) if seconds is not None else None
        self.target = target; self.count_up = count_up
        self.end_message = end_message; self.end_scene = end_scene
        self.steady = steady
        self.running = False; self._start = None; self._elapsed = 0.0
        self._fired = False; self.events = []

    def _total(self, now):
        if self.target is not None:
            base = self.target.timestamp() if isinstance(self.target, datetime) else self.target
            return max(0.0, base - (self._start if self._start is not None else now))
        return self.total

    def start(self, now):
        self.running = True; self._start = now; self._fired = False
        self.events.append({"type": "started", "at": now})

    def pause(self, now):
        if self.running:
            self._elapsed += self._delta(now); self.running = False
        self.events.append({"type": "paused", "at": now})

    def reset(self):
        self.running = False; self._elapsed = 0.0; self._fired = False
        self.events.append({"type": "reset"})

    def _delta(self, now):
        if self.steady:
            return float(int(now - self._start)) if self._start is not None else 0.0
        return now - self._start if self._start is not None else 0.0

    def remaining(self, now):
        total = self._total(now)
        elapsed = self._elapsed + (self._delta(now) if self.running else 0.0)
        return max(0.0, total - elapsed)

    def tick(self, now):
        if self.running and not self._fired and self.remaining(now) <= 0:
            self._fired = True; self.running = False
            ev = {"type": "zero", "at": now, "message": self.end_message,
                  "scene": self.end_scene}
            self.events.append(ev); return ev
        return None

    def display(self, now, units=("h", "m", "s"), leading_zero=True):
        secs = self.remaining(now)
        if self.count_up:
            secs = self._total(now) - secs
        secs = int(round(secs))
        vals = {"d": secs // 86400, "h": secs // 3600 % 24,
                "m": secs // 60 % 60, "s": secs % 60}
        parts = []
        for i, u in enumerate(units):
            v = vals[u]
            parts.append(f"{v:02d}" if leading_zero or i > 0 else str(v))
        return ":".join(parts)
