"""Streamlabs invariants native: alert queue, labels/goals state, chat
moderation decisions, giveaway draw, multistream target math.
Everything is data — surfaces render alerts and execute actions."""
import random, re
from dataclasses import dataclass, field

KINDS = ("follow", "sub", "tip", "raid", "cheer", "host")
_PRIORITY = {"raid": 50, "host": 45, "tip": 40, "sub": 30,
             "cheer": 20, "follow": 10}
_DEFAULT_DURATION = {"follow": 4.0, "sub": 6.0, "tip": 8.0,
                     "raid": 10.0, "cheer": 6.0, "host": 8.0}

@dataclass
class StreamEvent:
    kind: str
    user: str
    amount: float = 0.0        # dollars, bits, viewers, months — by kind
    message: str = ""
    ts: float = 0.0
    def __post_init__(self):
        if self.kind not in KINDS:
            raise ValueError("unknown event kind %r" % self.kind)
    @property
    def priority(self):
        # kind base + amount weight (log-ish cap so a whale outranks
        # a raid, a $1 tip does not)
        return _PRIORITY[self.kind] + min(30.0, self.amount ** 0.5 * 2)

class AlertQueue:
    """One alert on screen at a time; pending sorted by priority.
    Spam follows inside coalesce_window merge into one alert."""
    def __init__(self, durations=None, gap=0.5, coalesce_window=10.0):
        self.durations = dict(_DEFAULT_DURATION, **(durations or {}))
        self.gap = gap
        self.coalesce_window = coalesce_window
        self.pending = []      # list of [event, count]
        self.current = None    # (event, count, start, end)
        self._next_free = 0.0

    def push(self, event):
        if event.kind == "follow":
            for entry in self.pending:
                if (entry[0].kind == "follow"
                        and event.ts - entry[0].ts <= self.coalesce_window):
                    entry[1] += 1
                    entry[0].ts = event.ts
                    return "coalesced"
        self.pending.append([event, 1])
        self.pending.sort(key=lambda e: -e[0].priority)
        return "queued"

    def state_at(self, now):
        if self.current and now >= self.current[3]:
            self._next_free = self.current[3] + self.gap
            self.current = None
        if self.current is None and self.pending and now >= self._next_free:
            event, count = self.pending.pop(0)
            start = max(now, self._next_free)
            self.current = (event, count, start,
                            start + self.durations[event.kind])
        if self.current is None:
            return {"alert": None, "pending": len(self.pending)}
        event, count, start, end = self.current
        return {"alert": event, "count": count,
                "progress": min(1.0, max(0.0, (now - start) / (end - start))),
                "ends_at": end, "pending": len(self.pending)}

class Labels:
    """Latest/top/session state + goal bar, fed by the same events."""
    def __init__(self, goal_kind="tip", goal_target=100.0):
        self.latest = {}                 # kind -> user
        self.top_tipper = None           # (user, total)
        self.totals = {k: 0.0 for k in KINDS}
        self.counts = {k: 0 for k in KINDS}
        self._tip_by_user = {}
        self.goal_kind = goal_kind
        self.goal_target = goal_target

    def feed(self, event):
        self.latest[event.kind] = event.user
        self.counts[event.kind] += 1
        self.totals[event.kind] += event.amount
        if event.kind == "tip":
            total = self._tip_by_user.get(event.user, 0.0) + event.amount
            self._tip_by_user[event.user] = total
            if self.top_tipper is None or total > self.top_tipper[1]:
                self.top_tipper = (event.user, total)

    @property
    def latest_follower(self): return self.latest.get("follow")
    @property
    def latest_tipper(self): return self.latest.get("tip")
    @property
    def latest_subscriber(self): return self.latest.get("sub")

    def goal_progress(self):
        current = self.totals[self.goal_kind]
        return {"kind": self.goal_kind, "current": current,
                "target": self.goal_target,
                "fraction": min(1.0, current / self.goal_target)
                            if self.goal_target else 1.0,
                "reached": current >= self.goal_target}

_LINK = re.compile(r"(https?://|www\.|\b\w+\.(com|net|org|io|gg|tv)\b)",
                   re.IGNORECASE)

class Moderation:
    """Chat filter as decision data: allow / delete / timeout."""
    def __init__(self, banned_words=(), block_links=True,
                 caps_ratio=0.7, caps_min_len=10, timeout_seconds=600):
        self.banned = [w.lower() for w in banned_words]
        self.block_links = block_links
        self.caps_ratio = caps_ratio
        self.caps_min_len = caps_min_len
        self.timeout_seconds = timeout_seconds

    def check(self, user, text, is_mod=False, is_sub=False):
        if is_mod:
            return {"action": "allow", "reason": "mod"}
        low = text.lower()
        for w in self.banned:
            if re.search(r"\b%s\b" % re.escape(w), low):
                return {"action": "timeout", "reason": "banned_word",
                        "seconds": self.timeout_seconds}
        if self.block_links and not is_sub and _LINK.search(text):
            return {"action": "delete", "reason": "link"}
        letters = [c for c in text if c.isalpha()]
        if len(letters) >= self.caps_min_len:
            ratio = sum(c.isupper() for c in letters) / len(letters)
            if ratio >= self.caps_ratio:
                return {"action": "delete", "reason": "caps",
                        "ratio": round(ratio, 3)}
        return {"action": "allow", "reason": "clean"}

class Giveaway:
    """Keyword entry, dedupe per user, seeded deterministic draw."""
    def __init__(self, keyword="!enter", seed=0):
        self.keyword = keyword.lower()
        self.seed = seed
        self.entrants = []               # insertion order, deduped
        self._seen = set()
        self.winners = []

    def enter(self, user, text):
        if self.keyword not in text.lower().split():
            return False
        if user in self._seen:
            return False
        self._seen.add(user)
        self.entrants.append(user)
        return True

    def draw(self, count=1):
        pool = [u for u in self.entrants if u not in self.winners]
        rng = random.Random(self.seed + len(self.winners))
        rng.shuffle(pool)
        picked = pool[:count]
        self.winners.extend(picked)
        return picked

@dataclass
class StreamTarget:
    platform: str
    bitrate_kbps: float
    audio_kbps: float = 160.0
    @property
    def total_kbps(self):
        return self.bitrate_kbps + self.audio_kbps

def multistream(targets, uplink_mbps):
    """Total uplink demand across platforms + headroom verdict."""
    total_mbps = sum(t.total_kbps for t in targets) / 1000.0
    return {"targets": [t.platform for t in targets],
            "total_mbps": round(total_mbps, 3),
            "uplink_mbps": uplink_mbps,
            "headroom_mbps": round(uplink_mbps - total_mbps, 3),
            "utilization": round(total_mbps / uplink_mbps, 3)
                           if uplink_mbps else float("inf"),
            "fits": total_mbps <= uplink_mbps,
            "comfortable": total_mbps <= 0.7 * uplink_mbps}
