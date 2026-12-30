"""Spoiler-segmented book club: discussion ranges keyed to chapter progress."""
from dataclasses import dataclass


@dataclass(frozen=True)
class ChapterRange:
    start: int
    end: int

    def __post_init__(self):
        if self.start < 1 or self.end < self.start:
            raise ValueError("invalid chapter range")

    def label(self):
        return f"Chapters {self.start}-{self.end} (spoilers through {self.end})"

    def contains(self, chapter):
        return self.start <= chapter <= self.end


class SpoilerClub:
    def __init__(self, total_chapters, segment=15):
        if total_chapters < 1 or segment < 1:
            raise ValueError("total_chapters and segment must be positive")
        self.total = total_chapters
        self.ranges = []
        start = 1
        while start <= total_chapters:
            self.ranges.append(ChapterRange(start, min(start + segment - 1, total_chapters)))
            start += segment

    def safe_room(self, reader_progress):
        """Latest discussion a reader at this chapter can enter spoiler-free."""
        if reader_progress < 1:
            return None
        eligible = [r for r in self.ranges if r.end <= reader_progress]
        return eligible[-1] if eligible else None

    def validate_no_overlap(self):
        for a, b in zip(self.ranges, self.ranges[1:]):
            if b.start != a.end + 1:
                return False
        return self.ranges[-1].end == self.total
