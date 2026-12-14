"""Named easing tokens. Pure functions of t in [0,1]. Linear is not a token."""
import math

def clamp01(t): return 0.0 if t < 0 else 1.0 if t > 1 else float(t)

def ease_out_expo(t):
    t = clamp01(t)
    return 1.0 if t >= 1 else 1.0 - 2.0 ** (-10.0 * t)

def ease_out_cubic(t):
    t = clamp01(t); return 1.0 - (1.0 - t) ** 3

def back_out(t, overshoot=1.70158):
    t = clamp01(t); u = t - 1.0
    return 1.0 + (overshoot + 1.0) * u ** 3 + overshoot * u ** 2

def spring(t, stiffness=170.0, damping=14.0, mass=1.0):
    """Damped-spring step response, analytic. Overshoots when underdamped."""
    t = max(0.0, float(t))
    w = math.sqrt(stiffness / mass)
    z = damping / (2.0 * math.sqrt(stiffness * mass))
    if z >= 1.0:
        return 1.0 - math.exp(-w * t) * (1.0 + w * t)
    wd = w * math.sqrt(1.0 - z * z)
    return 1.0 - math.exp(-z * w * t) * (
        math.cos(wd * t) + (z * w / wd) * math.sin(wd * t))

def inertia(t, velocity=1.0, decay=4.0):
    """Distance travelled by a flicked value: v/decay * (1-exp(-decay t))."""
    t = max(0.0, float(t))
    return velocity / decay * (1.0 - math.exp(-decay * t))

TOKENS = {"ease-out-expo": ease_out_expo, "ease-out-cubic": ease_out_cubic,
          "back-out": back_out, "spring": lambda t: spring(t * 1.2)}

def ease(name, t):
    return TOKENS[name](t)

def stagger(index, count, t, span=0.6):
    """Local progress for item `index` of `count` inside global t.
    Items start evenly across [0, span]; each runs for (1-span)."""
    if count <= 1: return clamp01(t)
    start = span * index / (count - 1)
    return clamp01((t - start) / max(1e-9, 1.0 - span))
