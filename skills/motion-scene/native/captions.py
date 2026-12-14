"""Closed-caption invariant: speech results -> captions. Mic gate
(muted/inactive source produces nothing), interim results replace,
final results commit as cues, word/phrase replacement map (the
proper-noun hook), delay offset, line wrap, SRT out — plus the house
karaoke law: slates split at periods, words reveal word-by-word when
spoken, centered slate state at time t. Recognition is a surface;
this owns caption state.
"""
import re
from dataclasses import dataclass, field


@dataclass
class Cue:
    text: str
    start_ms: float
    end_ms: float


@dataclass
class CaptionEngine:
    replacements: dict = field(default_factory=dict)  # phrase -> spoken form
    delay_ms: float = 0.0
    max_chars: int = 42
    max_lines: int = 2
    mic_active: bool = True
    cues: list = field(default_factory=list)
    interim: str = ""
    _interim_start: float = None

    def set_mic_active(self, active):
        self.mic_active = bool(active)
        if not self.mic_active:
            self.interim = ""
            self._interim_start = None

    def _apply_replacements(self, text):
        # Longest phrase first so multi-word names win over single words.
        for phrase in sorted(self.replacements, key=len, reverse=True):
            text = re.sub(r"\b" + re.escape(phrase) + r"\b",
                          self.replacements[phrase], text,
                          flags=re.IGNORECASE)
        return text

    def feed(self, text, is_final, now_ms):
        """One recognition result. Returns committed Cue or None.
        Gate closed -> nothing, interim or final."""
        if not self.mic_active:
            return None
        text = self._apply_replacements(text.strip())
        if not text:
            return None
        if not is_final:
            if self._interim_start is None:
                self._interim_start = now_ms
            self.interim = text          # interim replaces, never appends
            return None
        start = self._interim_start if self._interim_start is not None \
            else now_ms
        cue = Cue(text=text, start_ms=start + self.delay_ms,
                  end_ms=now_ms + self.delay_ms)
        if cue.end_ms <= cue.start_ms:
            cue.end_ms = cue.start_ms + 1
        self.cues.append(cue)
        self.interim = ""
        self._interim_start = None
        return cue

    def wrap(self, text):
        """Greedy wrap to max_chars x max_lines; overflow keeps the
        last lines (live caption behavior: newest words stay visible)."""
        lines, cur = [], ""
        for word in text.split():
            if cur and len(cur) + 1 + len(word) > self.max_chars:
                lines.append(cur)
                cur = word
            else:
                cur = f"{cur} {word}".strip()
        if cur:
            lines.append(cur)
        return lines[-self.max_lines:]

    def display(self, now_ms):
        """Wrapped lines on screen at now_ms: live interim wins,
        else the cue covering now (delay already applied)."""
        if self.interim:
            return self.wrap(self.interim)
        for cue in reversed(self.cues):
            if cue.start_ms <= now_ms <= cue.end_ms:
                return self.wrap(cue.text)
        return []

    def srt(self):
        out = []
        for i, cue in enumerate(self.cues, 1):
            out.append(f"{i}\n{_srt_time(cue.start_ms)} --> "
                       f"{_srt_time(cue.end_ms)}\n"
                       + "\n".join(self.wrap(cue.text)) + "\n")
        return "\n".join(out)


def _srt_time(ms):
    ms = max(0, int(round(ms)))
    h, ms = divmod(ms, 3_600_000)
    m, ms = divmod(ms, 60_000)
    s, ms = divmod(ms, 1000)
    return f"{h:02d}:{m:02d}:{s:02d},{ms:03d}"


def split_slates(text):
    """House law: periods end slates. Returns slate strings with
    their terminating period kept."""
    parts = re.findall(r"[^.]+(?:\.|$)", text)
    return [p.strip() for p in parts if p.strip()]


def karaoke_cue(text, start_ms, end_ms):
    """Word reveal schedule: slates split at periods, each slate gets
    a share of the cue proportional to its word count, words reveal
    evenly across their slate (word-by-word when spoken)."""
    slates = split_slates(text)
    total_words = sum(len(s.split()) for s in slates) or 1
    duration = max(0.0, end_ms - start_ms)
    out, cursor = [], start_ms
    for slate in slates:
        words = slate.split()
        slate_dur = duration * len(words) / total_words
        step = slate_dur / len(words) if words else 0
        out.append({
            "text": slate,
            "start_ms": cursor,
            "end_ms": cursor + slate_dur,
            "words": [{"word": w, "reveal_ms": cursor + i * step}
                      for i, w in enumerate(words)],
        })
        cursor += slate_dur
    return out


def slate_state(text, start_ms, end_ms, now_ms):
    """Centered slate state at now_ms: current slate, words revealed
    so far vs pending. None outside the cue window."""
    if now_ms < start_ms or now_ms > end_ms:
        return None
    slates = karaoke_cue(text, start_ms, end_ms)
    for i, slate in enumerate(slates):
        if slate["start_ms"] <= now_ms <= slate["end_ms"] or \
                i == len(slates) - 1:
            revealed = [w["word"] for w in slate["words"]
                        if w["reveal_ms"] <= now_ms]
            pending = [w["word"] for w in slate["words"]
                       if w["reveal_ms"] > now_ms]
            return {"slate": slate["text"], "revealed": revealed,
                    "pending": pending, "align": "center"}
    return None
