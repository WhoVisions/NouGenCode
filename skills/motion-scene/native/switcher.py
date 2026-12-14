"""Source rotation: time interval, hotkey/index, media-ended, seeded
random, dead-source fallback. Transitions are descriptors (data)."""
import random

class Switcher:
    def __init__(self, sources, interval=None, mode="time", seed=0,
                 transition="fade", transition_ms=300, fallback=None):
        self.sources = list(sources); self.interval = interval
        self.mode = mode; self.transition = transition
        self.transition_ms = transition_ms; self.fallback = fallback
        self.index = 0; self._last = 0.0; self._rng = random.Random(seed)
        self.dead = set()

    @property
    def current(self):
        if self.index in self.dead and self.fallback is not None:
            return self.fallback
        return self.sources[self.index] if self.sources else self.fallback

    def _advance(self, step=1):
        if not self.sources: return self.current
        prev = self.current
        for _ in range(len(self.sources)):
            self.index = (self.index + step) % len(self.sources)
            if self.index not in self.dead: break
        return {"from": prev, "to": self.current,
                "transition": self.transition, "ms": self.transition_ms}

    def tick(self, now):
        if self.mode == "time" and self.interval and now - self._last >= self.interval:
            self._last = now; return self._advance()
        return None

    def hotkey(self, index=None):
        if index is None: return self._advance()
        prev = self.current; self.index = index % len(self.sources)
        return {"from": prev, "to": self.current,
                "transition": self.transition, "ms": self.transition_ms}

    def media_ended(self):
        if self.mode == "random":
            prev = self.current
            choices = [i for i in range(len(self.sources)) if i not in self.dead]
            if choices: self.index = self._rng.choice(choices)
            return {"from": prev, "to": self.current,
                    "transition": self.transition, "ms": self.transition_ms}
        return self._advance()

    def mark_dead(self, index):
        self.dead.add(index)
        return self.current
