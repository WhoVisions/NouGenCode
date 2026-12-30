"""Chapter-preview funnel: preview -> lead magnet -> owned list.

Invariant: platform discovery is rented; the email/owned list is the asset.
Every preview must end with exactly one owned-list capture offer.
"""
from dataclasses import dataclass, field


@dataclass(frozen=True)
class LeadMagnet:
    title: str
    kind: str  # worksheet | next-chapter | deleted-scene | sneak-peek | map
    delivery: str  # owned channel, e.g. "email", "shard-tenant"

    def __post_init__(self):
        if self.delivery in ("youtube", "platform", "comments"):
            raise ValueError("lead magnet must deliver on an owned channel, not the platform")


@dataclass
class ChapterPreviewFunnel:
    book: str
    preview_chapters: list
    magnet: LeadMagnet
    signups: list = field(default_factory=list)

    def __post_init__(self):
        if not self.preview_chapters:
            raise ValueError("preview needs at least one chapter")
        if sorted(self.preview_chapters) != list(range(1, len(self.preview_chapters) + 1)):
            raise ValueError("preview chapters must start at 1 and be contiguous")

    def cta(self):
        return (f"Read chapter {self.preview_chapters[-1] + 1} free: "
                f"join the list, get '{self.magnet.title}' ({self.magnet.kind}) "
                f"via {self.magnet.delivery}.")

    def capture(self, email):
        email = email.strip().lower()
        if "@" not in email or "." not in email.split("@")[-1]:
            raise ValueError(f"not an email: {email!r}")
        if email in self.signups:
            return False
        self.signups.append(email)
        return True

    def conversion(self, preview_views):
        if preview_views <= 0:
            return 0.0
        return len(self.signups) / preview_views
