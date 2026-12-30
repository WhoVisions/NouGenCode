"""30-day experiment tracker with packaging iteration.

Donor gate: below 1,000 views the idea is not judged — packaging is.
Iterate thumbnail/title variants until the gate, then read feedback.
"""
from dataclasses import dataclass, field

VIEW_GATE = 1000


@dataclass
class PackagingVariant:
    title: str
    thumbnail: str
    views: int = 0
    comments: int = 0


@dataclass
class ExperimentTracker:
    concept: str
    days: int = 30
    variants: list = field(default_factory=list)

    def add_variant(self, title, thumbnail, views=0, comments=0):
        v = PackagingVariant(title, thumbnail, views, comments)
        self.variants.append(v)
        return v

    def best(self):
        return max(self.variants, key=lambda v: v.views) if self.variants else None

    def verdict(self):
        b = self.best()
        if b is None:
            return "no variants yet"
        if b.views < VIEW_GATE:
            return (f"packaging, not idea: best variant {b.views} views < {VIEW_GATE} gate; "
                    "iterate thumbnail/title before judging the concept")
        return (f"gate cleared at {b.views} views; read the {b.comments} comments "
                "as concept feedback")

    def concept_test(self, loglines_with_votes):
        """Two-sentence logline validation: pick the one readers repeat back."""
        if not loglines_with_votes:
            raise ValueError("no loglines to test")
        return max(loglines_with_votes, key=lambda kv: kv[1])[0]
