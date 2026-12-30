"""Evergreen video library index: content that works while you sleep.

Reader-focused, ideal-reader tagged; writer-process content flagged separate.
"""
from dataclasses import dataclass, field


@dataclass(frozen=True)
class LibraryEntry:
    title: str
    audience: str  # reader | writer
    ideal_reader_tag: str
    evergreen: bool = True

    def __post_init__(self):
        if self.audience not in ("reader", "writer"):
            raise ValueError("audience is reader or writer")


@dataclass
class EvergreenLibrary:
    entries: list = field(default_factory=list)

    def add(self, entry):
        self.entries.append(entry)
        return entry

    def reader_share(self):
        if not self.entries:
            return 0.0
        return sum(1 for e in self.entries if e.audience == "reader") / len(self.entries)

    def for_ideal_reader(self, tag):
        return [e for e in self.entries if e.ideal_reader_tag == tag and e.evergreen]

    def gaps(self, wanted_tags):
        have = {e.ideal_reader_tag for e in self.entries}
        return [t for t in wanted_tags if t not in have]
