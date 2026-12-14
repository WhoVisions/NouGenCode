"""Audio-reactive frame selection: level -> frame, threshold + hysteresis
+ hold, so syllables do not strobe. Two-frame and N-frame ladder."""
import math

def rms(samples):
    return math.sqrt(sum(s*s for s in samples) / len(samples)) if samples else 0.0

def peak(samples):
    return max((abs(s) for s in samples), default=0.0)

class Reaction:
    def __init__(self, thresholds=(0.2,), hysteresis=0.05, hold=0.12):
        """thresholds ascending: frame index = count of crossed thresholds."""
        self.thresholds = tuple(sorted(thresholds))
        self.hysteresis = hysteresis; self.hold = hold
        self.frame = 0; self._since = -1e18

    def update(self, level, now):
        target = sum(1 for th in self.thresholds if level >= th)
        if target > self.frame:
            self.frame = target; self._since = now
        elif target < self.frame:
            # fall only below threshold-hysteresis and after hold
            th = self.thresholds[self.frame - 1]
            if level < th - self.hysteresis and now - self._since >= self.hold:
                self.frame = target; self._since = now
        return self.frame

class ScaleToSound:
    """Level -> scale envelope follower. Fast attack, slow release,
    clamped, optional inverse + axis selection. Deterministic in
    (level series, dt). Pairs with Reaction frame swap: bounce + talk."""
    def __init__(self, min_scale=1.0, max_scale=1.25, attack=0.02,
                 release=0.25, floor=0.05, inverse=False, axis="both"):
        self.min_scale = min_scale; self.max_scale = max_scale
        self.attack = attack; self.release = release
        self.floor = floor; self.inverse = inverse; self.axis = axis
        self.envelope = 0.0

    def update(self, level, dt):
        target = 0.0 if level < self.floor else min(1.0, (level - self.floor) / max(1e-9, 1.0 - self.floor))
        tau = self.attack if target > self.envelope else self.release
        k = 1.0 - math.exp(-dt / tau) if tau > 0 else 1.0
        self.envelope += (target - self.envelope) * k
        e = 1.0 - self.envelope if self.inverse else self.envelope
        s = self.min_scale + (self.max_scale - self.min_scale) * e
        s = max(min(self.min_scale, self.max_scale),
                min(max(self.min_scale, self.max_scale), s))
        if self.axis == "x": return (s, 1.0)
        if self.axis == "y": return (1.0, s)
        return (s, s)
