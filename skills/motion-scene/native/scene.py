"""Reflex core: CONFIG -> deterministic frame state at t.
Eight instruments as state-at-t functions. JSON-serializable output."""
import math, random
from dataclasses import dataclass, field, asdict
from .easing import ease, spring, stagger, clamp01

@dataclass
class Config:
    kicker: str = "NOUGEN NEWS"
    title: str = "EIGHT TROPHIES"
    subline: str = "GTA VI TAKES GAME OF THE YEAR"
    chips: tuple = ("31 CATEGORIES", "VERIFIED LIVE", "GAME AWARDS")
    colors: dict = field(default_factory=lambda: {
        "bg": "#050505", "accent": "#7C3AED", "accent2": "#A855F7",
        "hot": "#39FF14", "ink": "#F5F0FF", "dim": "#6B7280"})
    fonts: dict = field(default_factory=lambda: {
        "display": "Noto Sans", "secondary": "Noto Sans", "mono": "Noto Sans Mono"})
    duration_ms: int = 6000
    particle_count: int = 130
    seed: int = 7

def _rng(seed, i):
    return random.Random(seed * 100003 + i)

def text_animator(text, t, start=0.05, span=0.45):
    chars = []
    local = clamp01((t - start) / span) if span else 1.0
    for i, ch in enumerate(text):
        lt = stagger(i, len(text), local, span=0.7)
        s = spring(lt * 1.1)
        chars.append({"ch": ch, "scale": round(s, 4),
                      "y": round((1 - s) * 40, 3),
                      "opacity": round(clamp01(lt * 3), 4)})
    return chars

def trim_paths(t, start=0.1, span=0.5):
    p = ease("ease-out-expo", clamp01((t - start) / span))
    return {"ring": round(p, 4), "mark": round(clamp01(p * 1.2 - 0.1), 4),
            "hud_line": round(clamp01(p * 1.4 - 0.3), 4),
            "dashoffset": round(1.0 - p, 4)}

def repeater(t, copies=12):
    return [{"angle": round(360.0 / copies * i + t * 30, 3),
             "pulse": round(0.5 + 0.5 * math.sin(t * 6.28318 * 2 + i), 4),
             "scale": round(ease("back-out", clamp01(t * 2 - i * 0.03)), 4)}
            for i in range(copies)]

def track_matte(text, t, start=0.35, span=0.35):
    p = ease("ease-out-expo", clamp01((t - start) / span))
    return {"text": text, "window_x": 0.0, "travel": round((1 - p) * 100, 3),
            "revealed": round(p, 4)}

def bloom_params(levels=4, base=0.6):
    return [{"radius": 2 ** i, "opacity": round(base / (4 ** i), 5)}
            for i in range(levels)]

def expressions(t, seed=7):
    rng = _rng(seed, 99)
    phase = rng.random() * 6.28318
    return {"wiggle": round(math.sin(t * 40 + phase) * 0.5, 4),
            "loop_pulse": round(0.5 + 0.5 * math.sin(t * 6.28318 * 3), 4),
            "spring": round(spring(t * 1.2), 4),
            "scan_sweep_x": round((t * 1.4) % 1.2 - 0.1, 4)}

def particles(config, t):
    out = []
    for i in range(config.particle_count):
        rng = _rng(config.seed, i)
        x0, y0, depth, speed = rng.random(), rng.random(), rng.random(), rng.random()
        out.append({"x": round((x0 + t * 0.02 * (0.3 + speed)) % 1.0, 4),
                    "y": round((y0 - t * 0.01 * depth) % 1.0, 4),
                    "depth": round(depth, 4),
                    "opacity": round(0.15 + 0.85 * depth, 4),
                    "blur": round((1 - depth) * 3, 3)})
    return out

def frame_state(config, t):
    t = clamp01(t)
    return {
        "t": t, "time_s": round(t * config.duration_ms / 1000.0, 4),
        "config": asdict(config),
        "kicker": text_animator(config.kicker, t, 0.02, 0.3),
        "title": text_animator(config.title, t, 0.08, 0.45),
        "subline": track_matte(config.subline, t),
        "chips": [{"label": c,
                   "progress": round(ease("back-out", stagger(i, len(config.chips), clamp01((t-0.45)/0.4), 0.6)), 4)}
                  for i, c in enumerate(config.chips)],
        "trim_paths": trim_paths(t),
        "repeater": repeater(t),
        "bloom": bloom_params(),
        "expressions": expressions(t, config.seed),
        "adjustment": {"grain_seed": config.seed, "chromatic_px": 1.5,
                       "scanline": 0.18, "vignette": 0.45},
        "rings": {"outer_deg": round(t * 40, 3), "inner_deg": round(-t * 65, 3)},
        "particles": particles(config, t),
        "easing_tokens": ["ease-out-expo", "back-out", "spring"],
    }
