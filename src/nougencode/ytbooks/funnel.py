"""Preview and owned-channel offer planning. Never collects personal data."""
from dataclasses import dataclass

KINDS = ("worksheet", "next-chapter", "deleted-scene", "sneak-peek", "map")
DELIVERY = ("email", "shard-tenant")


@dataclass(frozen=True)
class LeadMagnet:
    title: str
    kind: str
    delivery: str

    def __post_init__(self):
        if not isinstance(self.title, str) or not self.title.strip():
            raise ValueError("lead magnet needs a title")
        if self.kind not in KINDS or self.delivery not in DELIVERY:
            raise ValueError("unknown offer kind or owned delivery channel")


@dataclass(frozen=True)
class ChapterPreviewFunnel:
    book: str
    preview_chapters: tuple
    magnet: LeadMagnet

    def __post_init__(self):
        chapters = tuple(self.preview_chapters)
        if not chapters or any(type(c) is not int for c in chapters):
            raise ValueError("preview needs integer chapter numbers")
        if sorted(chapters) != list(range(1, len(chapters) + 1)):
            raise ValueError("preview chapters must start at 1 and be contiguous")
        object.__setattr__(self, "preview_chapters", tuple(sorted(chapters)))

    def cta(self):
        offer = (f"Read chapter {self.preview_chapters[-1] + 1} free"
                 if self.magnet.kind == "next-chapter"
                 else f"Get '{self.magnet.title}' ({self.magnet.kind})")
        return f"{offer}: opt in via {self.magnet.delivery}."

    def capture(self, email):
        # Do not ingest, echo, persist or send addresses in a planning kernel.
        raise RuntimeError("capture disabled: use a separate approved, verified consent adapter")

    def conversion(self, preview_viewers, verified_opt_ins, *, cohort_ref):
        """Aggregate distinct viewers/verified opt-ins for the SAME cohort.

        A reference is provenance, not verification of the supplied numbers.
        No identity is accepted here, and absent denominators are unknown.
        """
        if not isinstance(cohort_ref, str) or not cohort_ref.strip():
            raise ValueError("cohort evidence reference required")
        if (type(preview_viewers) is not int or type(verified_opt_ins) is not int
                or not 0 <= verified_opt_ins <= preview_viewers):
            raise ValueError("invalid distinct-viewer/verified-opt-in counts")
        return verified_opt_ins / preview_viewers if preview_viewers else None
