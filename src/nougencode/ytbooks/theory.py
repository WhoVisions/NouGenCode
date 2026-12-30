"""Reader-theory ledger: predictions logged, scored when canon lands.

Author keeps ultimate control: a correct prediction is data, not a veto.
"""
from dataclasses import dataclass, field


@dataclass
class Theory:
    reader: str
    claim: str
    chapter_basis: int
    status: str = "open"  # open | confirmed | refuted | author-changed


@dataclass
class TheoryLedger:
    theories: list = field(default_factory=list)

    def add(self, reader, claim, chapter_basis):
        t = Theory(reader, claim, chapter_basis)
        self.theories.append(t)
        return t

    def resolve(self, index, status):
        if status not in ("confirmed", "refuted", "author-changed"):
            raise ValueError("status must resolve the theory")
        self.theories[index].status = status
        return self.theories[index]

    def leaderboard(self):
        scores = {}
        for t in self.theories:
            if t.status == "confirmed":
                scores[t.reader] = scores.get(t.reader, 0) + 1
        return sorted(scores.items(), key=lambda kv: -kv[1])

    def open_count(self):
        return sum(1 for t in self.theories if t.status == "open")
