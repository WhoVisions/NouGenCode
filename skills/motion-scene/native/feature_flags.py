"""Native feature flags / experiments.

Provenance: spotify/confidence-sdk-android (Apache-2.0) README invariants
reversed native 2026-12-20. No donor code, SDK, or backend dependency.
OpenFeature-shaped: typed details, evaluation context, provider cache.
Secret is held only for a future resolver wiring; never repr/logged/URL.
"""
from __future__ import annotations
import hashlib, time, uuid
from dataclasses import dataclass, field
from enum import Enum
from typing import Any, Callable

class Reason(str, Enum):
    TARGETING="TARGETING_MATCH"; SPLIT="SPLIT"; DEFAULT="DEFAULT"
    ERROR="ERROR"; STALE="STALE"; DISABLED="DISABLED"; CACHED="CACHED"

@dataclass(frozen=True)
class Details:
    flag: str; value: Any; variant: str|None=None
    reason: Reason=Reason.DEFAULT; error: str|None=None

@dataclass
class Flag:
    name: str
    variants: dict[str, Any]                 # variant -> struct/value
    weights: dict[str, float] = field(default_factory=dict)  # rollout split
    enabled: bool = True
    targeting: dict[str, Any] = field(default_factory=dict)  # ctx key -> required
    default_variant: str|None = None

def bucket(flag: str, targeting_key: str) -> float:
    """Deterministic 0..100 bucket; same user+flag = same variant forever."""
    h = hashlib.sha256(f"{flag}\0{targeting_key}".encode()).hexdigest()
    return int(h[:8], 16) / 0xFFFFFFFF * 100.0

def pick_variant(flag: Flag, targeting_key: str) -> str|None:
    if not flag.variants: return None
    if not flag.weights:
        return flag.default_variant or next(iter(flag.variants))
    b, acc = bucket(flag.name, targeting_key), 0.0
    for variant, w in flag.weights.items():
        acc += w
        if b < acc: return variant
    return flag.default_variant or next(reversed(flag.weights))

def dig(value: Any, path: str) -> Any:
    """Dot-notation into struct values: flag.message, flag.ui.color."""
    for part in path.split("."):
        if not isinstance(value, dict) or part not in value:
            raise KeyError(path)
        value = value[part]
    return value

class StorageStatus(str, Enum):
    EMPTY="EMPTY"; FRESH="FRESH"; STALE="STALE"

@dataclass
class FlagProvider:
    """Prefetch+cache provider. fetch: () -> dict[name, Flag] (resolver)."""
    fetch: Callable[[], dict[str, Flag]]|None = None
    client_secret: str = field(default="", repr=False)
    region: str = "EUROPE"
    resolve_base_url: str|None = None
    visitor_id_enabled: bool = True
    visitor_id_key: str = "visitor_id"
    _stored: dict[str, Flag] = field(default_factory=dict, repr=False)
    _active: dict[str, Flag] = field(default_factory=dict, repr=False)
    _fetched_at: float|None = None
    _context: dict[str, Any] = field(default_factory=dict)
    _visitor_id: str|None = None
    exposures: list[dict] = field(default_factory=list)
    events: list[dict] = field(default_factory=list)
    _exposed: set = field(default_factory=set, repr=False)
    ready: bool = False

    def __post_init__(self):
        if self.resolve_base_url:
            u = self.resolve_base_url.rstrip("/")
            if not (u.startswith("https://") or u.startswith("http://127.0.0.1")
                    or u.startswith("http://localhost")):
                raise ValueError("resolve_base_url must be https or loopback")
            self.resolve_base_url = u
    @property
    def resolve_url(self): return f"{self.resolve_base_url}/v1/flags:resolve" if self.resolve_base_url else None
    @property
    def apply_url(self): return f"{self.resolve_base_url}/v1/flags:apply" if self.resolve_base_url else None

    def set_context(self, context: dict, targeting_key: str|None=None):
        self._context = dict(context)
        if targeting_key: self._context["targeting_key"] = targeting_key
        if self.visitor_id_key not in self._context and self.visitor_id_enabled:
            self._visitor_id = self._visitor_id or str(uuid.uuid4())
            self._context[self.visitor_id_key] = self._visitor_id
        return self._context

    def storage_status(self, max_age_s: float, now: float|None=None) -> StorageStatus:
        if not self._stored: return StorageStatus.EMPTY
        if self._fetched_at is None: return StorageStatus.STALE  # unknown = stale
        age = (now or time.time()) - self._fetched_at
        return StorageStatus.FRESH if age <= max_age_s else StorageStatus.STALE

    def strategy_for(self, max_age_s: float, now: float|None=None) -> str:
        return ("ActivateAndFetchAsync" if self.storage_status(max_age_s, now)
                is StorageStatus.FRESH else "FetchAndActivate")

    def _do_fetch(self):
        if self.fetch is None: raise RuntimeError("no resolver fetch wired")
        self._stored = dict(self.fetch()); self._fetched_at = time.time()

    def initialise(self, strategy: str = "FetchAndActivate"):
        if strategy == "FetchAndActivate":
            self._do_fetch(); self._active = dict(self._stored)
        elif strategy == "ActivateAndFetchAsync":
            self._active = dict(self._stored)      # stale/defaults now
            try: self._do_fetch()                  # stored for next session
            except Exception: pass                  # offline: cache still serves
        else: raise ValueError(strategy)
        self.ready = True
        return self

    def activate_stored(self): self._active = dict(self._stored); return self

    def evaluate(self, name: str, default: Any, expected: type|None=None) -> Details:
        """name may be flag or flag.property.path (struct dot-notation)."""
        base, _, path = name.partition(".")
        if not self.ready:
            return Details(name, default, reason=Reason.ERROR, error="provider not ready")
        flag = self._active.get(base)
        if flag is None:
            return Details(name, default, reason=Reason.ERROR, error="flag not found")
        if not flag.enabled:
            return Details(name, default, reason=Reason.DISABLED)
        for k, req in flag.targeting.items():
            if self._context.get(k) != req:
                return Details(name, default, reason=Reason.DEFAULT)
        tk = str(self._context.get("targeting_key")
                 or self._context.get(self.visitor_id_key) or "anonymous")
        variant = pick_variant(flag, tk)
        value = flag.variants.get(variant)
        try:
            if path: value = dig(value, path)
        except KeyError:
            return Details(name, default, variant, Reason.ERROR, "property not found")
        if expected is not None and not isinstance(value, expected) \
                or (expected is bool) != isinstance(value, bool) and expected in (int, float):
            return Details(name, default, variant, Reason.ERROR, "type mismatch")
        reason = Reason.SPLIT if flag.weights else Reason.TARGETING
        self._apply(base, variant, tk)
        return Details(name, value, variant, reason)

    def _apply(self, flag: str, variant: str|None, tk: str):
        """Exposure/apply: once per flag+variant+target per session."""
        key = (flag, variant, tk)
        if key in self._exposed: return
        self._exposed.add(key)
        self.exposures.append({"flag": flag, "variant": variant,
                               "targeting_key": tk, "at": time.time()})

    def track(self, event: str, **props):
        if not event: raise ValueError("event name required")
        self.events.append({"event": event, "props": props, "at": time.time()})

    def debug_snapshot(self) -> dict:
        """Stored vs active, no fetch/evaluate/activate/exposure side effects."""
        names = set(self._stored) | set(self._active)
        return {n: {"stored": n in self._stored, "active": n in self._active,
                    "is_activated": n in self._active,
                    "variants": list((self._active.get(n) or self._stored[n]).variants)}
                for n in sorted(names)}
