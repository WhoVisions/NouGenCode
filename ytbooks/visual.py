"""Visual-audiobook scene planner.

House rule overrides the donor's lo-fi still: motion every frame.
A beat with no motion element is rejected, not shipped as a plate.
"""
from dataclasses import dataclass, field

MOTION = ("parallax", "camera-push", "character-loop", "particle", "map-move",
          "kinetic-caption", "b-roll", "3d-map")


@dataclass(frozen=True)
class SceneBeat:
    chapter: int
    narration_seconds: float
    motion: tuple  # at least one MOTION element, every beat
    visual: str

    def __post_init__(self):
        if not self.motion:
            raise ValueError("still plate rejected: every beat needs motion")
        bad = [m for m in self.motion if m not in MOTION]
        if bad:
            raise ValueError(f"unknown motion elements: {bad}")
        if self.narration_seconds <= 0:
            raise ValueError("narration_seconds must be positive")


@dataclass
class VisualAudiobookPlanner:
    book: str
    beats: list = field(default_factory=list)

    def add(self, beat):
        self.beats.append(beat)
        return beat

    def runtime_seconds(self):
        return sum(b.narration_seconds for b in self.beats)

    def motion_coverage(self):
        if not self.beats:
            return 0.0
        return sum(1 for b in self.beats if b.motion) / len(self.beats)

    def chapters_covered(self):
        return sorted({b.chapter for b in self.beats})
