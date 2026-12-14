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
