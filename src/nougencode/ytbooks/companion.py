"""Companion playlist: glossary/maps/deleted scenes/family tree beside the book."""
from dataclasses import dataclass, field

KINDS = ("glossary", "map", "deleted-scene", "family-tree", "pronunciation",
         "backstory", "inspiration", "author-walkthrough")


@dataclass(frozen=True)
class CompanionItem:
    title: str
    kind: str
    spoiler_through_chapter: int = 0  # 0 = spoiler-free

    def __post_init__(self):
        if type(self.spoiler_through_chapter) is not int or self.spoiler_through_chapter < 0:
            raise ValueError("spoiler chapter must be a nonnegative integer")
        if self.kind not in KINDS:
            raise ValueError(f"kind must be one of {KINDS}")


@dataclass
class CompanionPlaylist:
    book: str
    items: list = field(default_factory=list)

    def add(self, item):
        self.items.append(item)
        return item

    def safe_for(self, reader_progress):
        return [i for i in self.items if i.spoiler_through_chapter <= reader_progress]

    def coverage(self):
        return sorted({i.kind for i in self.items})

    def gaps(self):
        return [k for k in KINDS if k not in self.coverage()]
