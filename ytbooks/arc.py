"""ARC / beta-reader recruiter ledger.

Recruit from proven readers first; feedback taken = loudest advocate.
Captain approves every send — ledger drafts, never sends.
"""
from dataclasses import dataclass, field

STAGES = ("candidate", "invited", "accepted", "reading", "feedback-in", "review-posted")


@dataclass
class Reader:
    name: str
    source: str  # prior-book | book-club | list | booktuber
    stage: str = "candidate"
    feedback_used: bool = False


@dataclass
class ARCRecruiter:
    book: str
    readers: list = field(default_factory=list)

    def add(self, name, source):
        if any(r.name == name for r in self.readers):
            raise ValueError(f"duplicate reader: {name}")
        r = Reader(name, source)
        self.readers.append(r)
        return r

    def advance(self, name, stage):
        if stage not in STAGES:
            raise ValueError(f"stage must be one of {STAGES}")
        r = next(r for r in self.readers if r.name == name)
        if STAGES.index(stage) < STAGES.index(r.stage):
            raise ValueError("stages only move forward")
        r.stage = stage
        return r

    def advocates(self):
        return [r.name for r in self.readers if r.feedback_used]

    def funnel_counts(self):
        return {s: sum(1 for r in self.readers if r.stage == s) for s in STAGES}
