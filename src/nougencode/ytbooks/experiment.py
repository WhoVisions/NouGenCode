"""Packaging experiment: exploratory gate, not causal proof or promotion."""
from dataclasses import dataclass, field
from math import isfinite

VIEW_GATE = 1000


@dataclass
class PackagingVariant:
    title: str
    thumbnail: str
    views: int = 0
    comments: int = 0
    impressions: int | None = None
    impression_clicks: int | None = None
    average_view_fraction: float | None = None
    cohort_ref: str | None = None

    def __post_init__(self):
        for name in ("views", "comments", "impressions", "impression_clicks"):
            v = getattr(self, name)
            if v is None and name in ("impressions", "impression_clicks"):
                continue
            if type(v) is not int or v < 0:
                raise ValueError("counts must be nonnegative integers")
        if self.impression_clicks is not None and (self.impressions is None or self.impression_clicks > self.impressions):
            raise ValueError("clicks need a valid impressions denominator")
        f = self.average_view_fraction
        if f is not None and (not isfinite(f) or not 0 <= f <= 1):
            raise ValueError("average view fraction must be in [0, 1]")

    @property
    def ctr(self):
        if not self.impressions or self.impression_clicks is None:
            return None
        return self.impression_clicks / self.impressions


@dataclass
class ExperimentTracker:
    concept: str
    days: int = 30
    variants: list = field(default_factory=list)

    def add_variant(self, title, thumbnail, views=0, comments=0, **measurements):
        v = PackagingVariant(title, thumbnail, views, comments, **measurements)
        self.variants.append(v)
        return v

    def best(self):
        return max(self.variants, key=lambda v: v.views) if self.variants else None

    def verdict(self):
        b = self.best()
        if b is None:
            return "no variants yet"
        if b.views < VIEW_GATE:
            return (f"exploratory sample: highest-view variant {b.views} < {VIEW_GATE}; "
                    "test packaging and distribution, not a concept verdict")
        return (f"exploratory gate cleared at {b.views} views; compare matched cohorts, "
                f"CTR, retention, verified opt-ins and {b.comments} comments; no causal verdict")

    def concept_test(self, loglines_with_votes):
        """Exploratory preference vote, not evidence of reader comprehension."""
        if not loglines_with_votes:
            raise ValueError("no loglines to test")
        return max(loglines_with_votes, key=lambda kv: kv[1])[0]
