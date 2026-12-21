"""Native player-surface invariants — no donor code/deps.

Donor (Dave, 2026-12-20): Lelonio/Square (GPL-3.0) unofficial Spotify
Premium / YouTube Music Android client, Liquid Glass. Invariants only,
zero code copied. REJECTED outright: private-endpoint/protocol
re-implementation (donor's own disclaimer: terms they do not offer),
librespot/Soloist playback engines, downloads/offline ripping, library
editing. Overlay stays read-only state over official routes.
"""
from __future__ import annotations
from dataclasses import dataclass, field

SOURCES = ("spotify", "youtube_music")

@dataclass
class SourceSwitch:
    """Two sources, one surface; switch preserves queue+position."""
    source: str = "spotify"; queue: tuple = (); position_ms: int = 0
    def switch(self, to):
        if to not in SOURCES: raise ValueError("unknown source")
        return SourceSwitch(to, self.queue, self.position_ms)

@dataclass
class GlassSkin:
    """Liquid-glass params as typed spec + lite mode + OLED black."""
    blur: float = 12.0; refraction: float = 0.5
    tint: str = "#7c3aed"; frost: float = 0.4
    lite: bool = False; oled_black: bool = False
    def validate(self):
        if not (0 <= self.blur <= 40): raise ValueError("blur range")
        if not (0 <= self.refraction <= 1 and 0 <= self.frost <= 1):
            raise ValueError("refraction/frost 0..1")
        return self
    def effective_blur(self):
        return 0.0 if self.lite else self.blur  # slower phones

def quality_badge(fmt, bitrate_kbps=None, downloaded=False):
    """Badge shows real format; bitrate only when file-real (download)."""
    if fmt not in ("FLAC","OGG","AAC","MP3"): raise ValueError("unknown format")
    return f"{fmt} {bitrate_kbps}kbps" if downloaded and bitrate_kbps else fmt

def sleep_timer(minutes=None, end_of_song=False):
    """5..60 min or end-of-song, fade before stop."""
    if end_of_song: return {"mode":"end_of_song","fade_s":5}
    if minutes is None or not (5 <= minutes <= 60):
        raise ValueError("sleep timer 5..60 or end_of_song")
    return {"mode":"minutes","minutes":minutes,"fade_s":5}

EFFECT_PRESETS = {"slowed_reverb":{"speed":0.85,"pitch":0.9,"reverb":0.6},
                  "karaoke":{"vocal":0.2}, "nightcore":{"speed":1.25,"pitch":1.15}}
def effect_preset(name):
    if name not in EFFECT_PRESETS: raise ValueError("unknown preset")
    return dict(EFFECT_PRESETS[name])  # state only; overlay never processes audio

@dataclass
class LyricLine:
    at_ms: int; text: str; translation: str = ""; romanization: str = ""
def lyric_at(lines, now_ms, output_delay_ms=0):
    """Word/line synced pick with per-output (Bluetooth) delay offset."""
    t = now_ms - output_delay_ms
    cur = None
    for ln in lines:
        if ln.at_ms <= t: cur = ln
        else: break
    return cur

def wrapped_stats(history):
    """Listening-history rollup (donor Wrapped): top artist/track, minutes."""
    if not history: return {"plays":0,"minutes":0,"top_artist":"","top_track":""}
    from collections import Counter
    a = Counter(h["artist"] for h in history); t = Counter(h["title"] for h in history)
    return {"plays":len(history),
            "minutes":sum(h.get("ms",0) for h in history)//60000,
            "top_artist":a.most_common(1)[0][0],
            "top_track":t.most_common(1)[0][0]}

def credits_line(credits):
    parts = [f"{k}: {', '.join(v)}" for k,v in credits.items() if v]
    return " · ".join(parts)
