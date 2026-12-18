"""LocalVocal invariant: live captions + translation from a local
Whisper-class model, no cloud. Recognition/translation models are
surfaces; this owns the decisions around them as pure code: which
model fits the hardware and latency budget, where speech segments
start/end (VAD), how overlapping decode chunks merge without the
repetition bug, and how translation targets route (Kreyol 'ht' is a
first-class target). Output feeds captions.CaptionEngine.
"""
import re
from dataclasses import dataclass, field

from .captions import CaptionEngine

# ---------------------------------------------------------------- models

@dataclass(frozen=True)
class Model:
    name: str
    params_m: int        # millions of parameters
    disk_mb: int         # ggml-class quantized weights on disk
    relative_speed: float  # vs large = 1x (published Whisper ladder)
    cpu_rtf: float       # est. processing seconds per audio second, CPU
    multilingual: bool = True

    def realtime_factor(self, hardware="cpu"):
        """Estimated processing time / audio duration on hardware.
        < 1.0 means faster than realtime."""
        return self.cpu_rtf / HARDWARE_MULTIPLIER[_hardware(hardware)]

    def latency_ms(self, hardware="cpu", chunk_ms=1000.0):
        """Estimated decode latency for one chunk of audio."""
        return chunk_ms * self.realtime_factor(hardware)


HARDWARE_MULTIPLIER = {"cpu": 1.0, "amd": 3.0, "cuda": 8.0}

MODELS = (
    Model("tiny",   39,   75, 32.0, 0.08),
    Model("base",   74,  142, 16.0, 0.16),
    Model("small", 244,  466,  6.0, 0.40),
    Model("medium", 769, 1500, 2.0, 1.20),
    Model("large", 1550, 2900, 1.0, 2.50),
)
MODEL_LADDER = {m.name: m for m in MODELS}


def _hardware(hardware):
    hw = str(hardware).lower()
    if hw not in HARDWARE_MULTIPLIER:
        raise ValueError(
            f"hardware must be one of {tuple(HARDWARE_MULTIPLIER)}")
    return hw


def _quality_floor(language_count):
    """Smallest ladder index worth running: tiny is weak multilingual,
    so more languages raise the floor."""
    if language_count <= 1:
        return 0
    if language_count <= 10:
        return 1   # base
    return 2       # small


def pick_model(hardware="cpu", latency_budget_ms=500.0, language_count=1,
               chunk_ms=1000.0):
    """Largest model whose estimated chunk latency fits the budget,
    at or above the language quality floor. If nothing at/above the
    floor fits, the floor model is returned (best available under a
    budget nothing satisfies) — check .latency_ms() to see the miss."""
    hw = _hardware(hardware)
    floor = _quality_floor(language_count)
    candidates = MODELS[floor:]
    fitting = [m for m in candidates
               if m.latency_ms(hw, chunk_ms) <= latency_budget_ms]
    return fitting[-1] if fitting else candidates[0]

# ------------------------------------------------------------------- VAD

def vad_segments(levels, frame_ms=30.0, threshold=0.2, hangover_ms=300.0,
                 min_segment_ms=250.0, max_segment_ms=15000.0):
    """Speech segments from a level series (one level per frame).
    Frames at/above threshold are speech; silence gaps up to
    hangover_ms are bridged (words inside a sentence), longer silence
    splits. Segments shorter than min_segment_ms are dropped as
    blips; segments longer than max_segment_ms are force-split so a
    decode chunk stays bounded. Returns [{start_ms,end_ms,
    duration_ms}] with end exclusive."""
    if frame_ms <= 0:
        raise ValueError("frame_ms must be positive")
    speech = [i for i, lv in enumerate(levels) if lv >= threshold]
    if not speech:
        return []
    raw, start, prev = [], speech[0], speech[0]
    for i in speech[1:]:
        gap_ms = (i - prev - 1) * frame_ms   # silence between frames
        if gap_ms > hangover_ms:
            raw.append((start, prev))
            start = i
        prev = i
    raw.append((start, prev))

    segments = []
    for first, last in raw:
        seg_start = first * frame_ms
        seg_end = (last + 1) * frame_ms
        if seg_end - seg_start < min_segment_ms:
            continue
        while seg_end - seg_start > max_segment_ms:
            cut = seg_start + max_segment_ms
            segments.append((seg_start, cut))
            seg_start = cut
        segments.append((seg_start, seg_end))
    return [{"start_ms": s, "end_ms": e, "duration_ms": e - s}
            for s, e in segments]

# ------------------------------------------------------------- dedupe

def _norm(word):
    return re.sub(r"[^\w']", "", word.lower())


def collapse_repetitions(text, max_phrase=4, min_repeats=3):
    """Kill the Whisper repetition loop: a phrase of 1..max_phrase
    words repeated min_repeats+ times back-to-back collapses to one
    occurrence. Shorter repeats ('very very') survive."""
    words = text.split()
    changed = True
    while changed:
        changed = False
        for n in range(1, max_phrase + 1):
            i = 0
            while i + n * min_repeats <= len(words):
                phrase = [_norm(w) for w in words[i:i + n]]
                repeats = 1
                j = i + n
                while j + n <= len(words) and \
                        [_norm(w) for w in words[j:j + n]] == phrase:
                    repeats += 1
                    j += n
                if repeats >= min_repeats:
                    words = words[:i + n] + words[j:]
                    changed = True
                else:
                    i += 1
    return " ".join(words)


def merge_two(left, right):
    """Merge two overlapping transcript chunks by the longest
    suffix-of-left / prefix-of-right word overlap (case/punctuation
    insensitive). A right chunk fully inside left's suffix adds
    nothing."""
    lw, rw = left.split(), right.split()
    if not lw:
        return right.strip()
    if not rw:
        return left.strip()
    ln = [_norm(w) for w in lw]
    rn = [_norm(w) for w in rw]
    best = 0
    for k in range(1, min(len(lw), len(rw)) + 1):
        if ln[-k:] == rn[:k]:
            best = k
    return " ".join(lw + rw[best:])


def merge_chunks(chunks):
    """Fold a stream of overlapping decode chunks into one transcript:
    repetition-collapse each chunk, then overlap-merge in order."""
    merged = ""
    for chunk in chunks:
        chunk = collapse_repetitions(chunk.strip())
        if chunk:
            merged = merge_two(merged, chunk)
    return merged

# ---------------------------------------------------------- translation

LANGUAGES = {
    "en": "English", "ht": "Haitian Kreyol", "es": "Spanish",
    "fr": "French", "pt": "Portuguese", "de": "German",
    "it": "Italian", "nl": "Dutch", "ja": "Japanese",
    "ko": "Korean", "zh": "Chinese", "ar": "Arabic",
    "ru": "Russian", "hi": "Hindi",
}
_LANGUAGE_ALIASES = {
    "english": "en", "kreyol": "ht", "creole": "ht",
    "haitian": "ht", "haitian creole": "ht", "spanish": "es",
    "french": "fr", "portuguese": "pt",
}


def language_code(lang):
    code = _LANGUAGE_ALIASES.get(str(lang).strip().lower(),
                                  str(lang).strip().lower())
    if code not in LANGUAGES:
        raise ValueError(f"unsupported language: {lang!r} "
                         f"(supported: {sorted(LANGUAGES)})")
    return code


def route_translation(source, targets, text=None, translator=None):
    """Route one source language to each target. Same language is
    passthrough; anything else is a translate leg. If text and a
    translator callable (text, source, target) -> str are given, legs
    carry the resulting text; passthrough legs carry text unchanged.
    Duplicate targets collapse, order preserved."""
    src = language_code(source)
    routes, seen = [], set()
    for target in targets:
        tgt = language_code(target)
        if tgt in seen:
            continue
        seen.add(tgt)
        route = {"source": src, "target": tgt,
                 "mode": "passthrough" if tgt == src else "translate"}
        if text is not None:
            route["text"] = text if tgt == src or translator is None \
                else translator(text, src, tgt)
        routes.append(route)
    return routes

# ------------------------------------------------------------- pipeline

@dataclass
class VocalPipeline:
    """Local captions+translation pipeline config. Feeds
    captions.CaptionEngine; recognition/translation are surfaces."""
    hardware: str = "cpu"
    latency_budget_ms: float = 500.0
    source_lang: str = "en"
    target_langs: tuple = ("en", "ht")
    chunk_ms: float = 1000.0
    overlap_ms: float = 200.0
    vad_threshold: float = 0.2
    hangover_ms: float = 300.0
    replacements: dict = field(default_factory=dict)
    delay_ms: float = 0.0
    engine: CaptionEngine = field(default=None, repr=False)

    def __post_init__(self):
        _hardware(self.hardware)
        self.source_lang = language_code(self.source_lang)
        self.target_langs = tuple(language_code(t)
                                  for t in self.target_langs)
        if self.engine is None:
            self.engine = CaptionEngine(replacements=self.replacements,
                                        delay_ms=self.delay_ms)

    def model(self):
        return pick_model(self.hardware, self.latency_budget_ms,
                          language_count=len(set(self.target_langs)
                                             | {self.source_lang}),
                          chunk_ms=self.chunk_ms)

    def segments(self, levels, frame_ms=30.0):
        return vad_segments(levels, frame_ms=frame_ms,
                            threshold=self.vad_threshold,
                            hangover_ms=self.hangover_ms)

    def routes(self, text=None, translator=None):
        return route_translation(self.source_lang, self.target_langs,
                                 text=text, translator=translator)

    def feed_chunks(self, chunks, now_ms, is_final=True):
        """Merge overlapping decode chunks, commit the merged text to
        the caption engine, return (merged_text, cue_or_None)."""
        merged = merge_chunks(chunks)
        cue = self.engine.feed(merged, is_final, now_ms) if merged \
            else None
        return merged, cue
