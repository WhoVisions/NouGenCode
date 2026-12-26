"""Native feature flags / experiments.

Provenance: spotify/confidence-sdk-android (Apache-2.0) README invariants
reversed native 2026-12-20. No donor code, SDK, or backend dependency.
OpenFeature-shaped: typed details, evaluation context, provider cache.
Secret is held only for a future resolver wiring; never repr/logged/URL.
"""
from __future__ import annotations
from urllib.parse import urlparse
import hashlib, time, uuid
from dataclasses import dataclass, field
from enum import Enum
from typing import Any, Callable

_PRIVATE_FIELDS = ("secret","token","password","authorization","api_key","apikey","cookie","context","targeting_key")

def _check_resolver_url(u: str) -> None:
    """https, or http to this machine. Compares the parsed host: "http://127.0.0.1.example.com" is elsewhere."""
    p = urlparse(u)
    if p.username is not None or p.password is not None or not p.hostname \
            or not (p.scheme == "https" or p.scheme == "http" and p.hostname in ("127.0.0.1", "::1", "localhost")):
        raise ValueError("resolve_base_url must be https or loopback")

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
            _check_resolver_url(u)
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

    def evaluate(self, name: str, default: Any, expected: type|None=None,
                 context: dict|None=None) -> Details:
        """name may be flag or flag.property.path (struct dot-notation)."""
        base, _, path = name.partition(".")
        if not self.ready:
            return Details(name, default, reason=Reason.ERROR, error="provider not ready")
        flag = self._active.get(base)
        if flag is None:
            return Details(name, default, reason=Reason.ERROR, error="flag not found")
        if not flag.enabled:
            return Details(name, default, reason=Reason.DISABLED)
        ctx = self._context if context is None else context
        for k, req in flag.targeting.items():
            if ctx.get(k) != req:
                return Details(name, default, reason=Reason.DEFAULT)
        tk = str(ctx.get("targeting_key") or ctx.get(self.visitor_id_key) or "anonymous")
        variant = pick_variant(flag, tk)
        value = flag.variants.get(variant)
        try:
            if path: value = dig(value, path)
        except KeyError:
            return Details(name, default, variant, Reason.ERROR, "property not found")
        if expected is not None and (not isinstance(value, expected)
                                     or isinstance(value, bool) and expected is not bool):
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

# --- confidence-sdk-rust amendment (Apache-2.0, invariants only) ---
# Distinct from Android cache-first: provider registered once on a
# singleton, clients created from it, context passed per evaluation
# (server-safe, never mutates shared state), typed detail getters,
# schema/default type mismatch as a coded error, and a remote mode
# that fetches on every evaluation vs local-resolver cached mode.
from dataclasses import replace as _replace

class ErrorCode(str, Enum):
    FLAG_NOT_FOUND="FLAG_NOT_FOUND"; TYPE_MISMATCH="TYPE_MISMATCH"
    PROVIDER_NOT_READY="PROVIDER_NOT_READY"; PROPERTY_NOT_FOUND="PROPERTY_NOT_FOUND"
    RESOLVER_ERROR="RESOLVER_ERROR"

_REGIONS={"EU","US","EUROPE","USA","GLOBAL"}
def normalize_region(region: str) -> str:
    r=str(region).strip().upper()
    if r not in _REGIONS: raise ValueError(f"unknown region {region!r}")
    return {"EUROPE":"EU","USA":"US"}.get(r,r)

@dataclass(frozen=True)
class EvaluationContext:
    targeting_key: str|None=None
    fields: tuple=()  # tuple[(k,v)] immutable builder
    def with_targeting_key(self, key: str):
        if not key: raise ValueError("targeting_key required")
        return _replace(self, targeting_key=str(key))
    def with_custom_field(self, key: str, value: Any):
        if not key or not isinstance(value,(str,int,float,bool)) or isinstance(value,float) and value!=value:
            raise ValueError("custom field needs scalar value")
        kept=tuple((k,v) for k,v in self.fields if k!=key)
        return _replace(self, fields=kept+((key,value),))
    def as_dict(self) -> dict:
        d=dict(self.fields)
        if self.targeting_key: d["targeting_key"]=self.targeting_key
        return d

class FlagClient:
    """OpenFeature-shaped client; context override is per-call only."""
    def __init__(self, provider: "FlagProvider", name: str="default"):
        self.provider, self.name = provider, name
    def _eval(self, name, default, context=None, expected=None):
        p=self.provider
        if context is not None:
            merged=dict(p._context); merged.update(context.as_dict() if isinstance(context,EvaluationContext) else dict(context))
            return p.evaluate(name, default, expected, merged)   # the shared context is never touched
        return p.evaluate(name, default, expected)
    def get_details(self, name, default, context=None, expected=None):
        exp=expected or (type(default) if default is not None else None)
        d=self._eval(name, default, context, exp)
        code=None
        if d.error=="flag not found": code=ErrorCode.FLAG_NOT_FOUND
        elif d.error=="type mismatch": code=ErrorCode.TYPE_MISMATCH
        elif d.error=="provider not ready": code=ErrorCode.PROVIDER_NOT_READY
        elif d.error=="property not found": code=ErrorCode.PROPERTY_NOT_FOUND
        return _replace(d, error=code.value if code else d.error)
    def get_value(self, name, default, context=None):
        return self.get_details(name, default, context).value
    def get_bool_details(self, name, default=False, context=None):
        return self.get_details(name, bool(default), context)
    def get_string_details(self, name, default="", context=None):
        return self.get_details(name, str(default), context)
    def get_int_details(self, name, default=0, context=None):
        return self.get_details(name, int(default), context)
    def get_float_details(self, name, default=0.0, context=None):
        return self.get_details(name, float(default), context, (int,float))
    def get_object_details(self, name, default=None, context=None):
        return self.get_details(name, dict(default or {}), context)

class OpenFeatureRegistry:
    """Singleton-shaped registry: set provider once; replace is explicit."""
    _instance=None
    def __init__(self): self._provider=None; self._clients={}
    @classmethod
    def singleton(cls):
        if cls._instance is None: cls._instance=cls()
        return cls._instance
    @classmethod
    def reset_for_tests(cls): cls._instance=None
    def set_provider(self, provider, replace: bool=False):
        if self._provider is not None and not replace:
            raise RuntimeError("provider already set; pass replace=True")
        provider.region=normalize_region(provider.region)
        self._provider=provider; return provider
    def create_client(self, name: str="default") -> FlagClient:
        if self._provider is None: raise RuntimeError("no provider set")
        return self._clients.setdefault(name, FlagClient(self._provider, name))

# --- confidence-sdk-python amendment (Apache-2.0, invariants only) ---
# Distinct: explicit timeout budget, injected logger, telemetry
# opt-out, attributes-dict context, maintenance-mode -> local resolver.
# Native upgrades: telemetry OFF by default (donor default on rejected),
# logger never receives secret/context values, timeout bounded.
@dataclass
class ProviderConfig:
    region: str="GLOBAL"; timeout_ms: int=10000
    resolve_base_url: str|None=None; disable_telemetry: bool=True
    logger: Any=None
    def __post_init__(self):
        self.region=normalize_region(self.region)
        if not (100 <= int(self.timeout_ms) <= 30000):
            raise ValueError("timeout_ms must be 100..30000")
        if self.resolve_base_url:
            u=self.resolve_base_url.rstrip("/")
            _check_resolver_url(u)
            self.resolve_base_url=u
    @property
    def resolve_url(self):
        return f"{self.resolve_base_url}/v1/flags:resolve" if self.resolve_base_url else None
    def log(self, level: str, event: str, **fields):
        """Structured log; secret/context-shaped fields dropped."""
        safe={k:v for k,v in fields.items()
              if not any(w in k.lower().replace("-","_") for w in _PRIVATE_FIELDS)}
        if self.logger is not None:
            getattr(self.logger, level, self.logger.info)(f"{event} {safe}")
        return safe

@dataclass
class Telemetry:
    """Anonymous resolve latency/status only; disabled unless opted in."""
    enabled: bool=False; samples: list=field(default_factory=list)
    def record(self, latency_ms: float, status: str):
        if not self.enabled: return None
        if status not in ("ok","error","timeout"): raise ValueError(status)
        s={"latency_ms": round(float(latency_ms),3), "status": status}
        self.samples.append(s); return s
    def summary(self) -> dict:
        if not self.samples: return {"count":0}
        lat=[s["latency_ms"] for s in self.samples]
        return {"count":len(lat),"avg_ms":round(sum(lat)/len(lat),3),
                "errors":sum(s["status"]!="ok" for s in self.samples)}

# --- confidence-ai-plugins + confidence-sdk-js amendments ---
# Plugins (Apache-2.0): plan-first migrations, MCP flags/docs split,
# telemetry kill-switch. JS (Apache-2.0): server-resolved FlagBundle
# forwarded to browser (pure evaluate, no secret client-side), CSP
# connect-src, injected fetch, readiness wait. Session recording and
# web clientSecret rejected: consent + server-side secret only.
import re as _re
_MIGRATION_SOURCES={"posthog","eppo","statsig","optimizely"}
@dataclass
class MigrationPlan:
    source: str; flag_map: dict; code_map: dict=field(default_factory=dict)
    access_map: dict=field(default_factory=dict); executed: bool=False
    def __post_init__(self):
        if self.source.lower() not in _MIGRATION_SOURCES:
            raise ValueError(f"unknown migration source {self.source}")
        if not self.flag_map: raise ValueError("plan needs flag mapping")
    @property
    def phases(self):
        p=["flags","code"]
        return (["access"]+p) if self.source.lower()=="optimizely" else p
    def execute(self, approved: bool=False) -> dict:
        if not approved: raise PermissionError("migration plan needs approval before execute")
        self.executed=True
        return {"source":self.source,"phases":self.phases,
                "flags_migrated":len(self.flag_map),"code_sites":len(self.code_map)}
def telemetry_allowed(env: dict) -> bool:
    return env.get("CONFIDENCE_TELEMETRY","").lower()!="false" and "CI" not in env
def agent_telemetry_event(skill, step, completion, counters=None, error=None) -> dict:
    if completion not in ("starting","in_progress","completing","done"):
        raise ValueError(completion)
    if error and not _re.fullmatch(r"[a-z0-9_]+", error):
        raise ValueError("error must be fixed snake_case code, never a message")
    return {"skill":skill,"step":step,"completion":completion,
            "counters":dict(counters or {}),"error":error}
MCP_ENDPOINTS={"flags":"https://mcp.confidence.dev/mcp/flags",
               "docs":"https://mcp.confidence.dev/mcp/docs"}
def mcp_call_allowed(server: str, write: bool, approved: bool=False) -> bool:
    if server not in MCP_ENDPOINTS: raise ValueError(server)
    if server=="docs" and write: return False
    return approved if write else True

def _reason(raw: Any) -> Reason:
    """Accept a reason by name ("TARGETING") or by value ("TARGETING_MATCH")."""
    if raw in Reason.__members__: return Reason[raw]
    try: return Reason(raw)
    except ValueError: return Reason.DEFAULT

@dataclass(frozen=True)
class FlagBundle:
    """Plain-JSON resolved bundle; evaluate is pure, secret-free."""
    flags: dict  # name -> {value,variant,reason,should_apply,assignment_origin}
    def evaluate(self, name: str, default: Any) -> Details:
        base,_,path=name.partition(".")
        entry=self.flags.get(base)
        if entry is None:
            return Details(name,default,reason=Reason.ERROR,error=ErrorCode.FLAG_NOT_FOUND.value)
        value=entry.get("value")
        try:
            if path: value=dig(value,path)
        except KeyError:
            return Details(name,default,entry.get("variant"),Reason.ERROR,ErrorCode.PROPERTY_NOT_FOUND.value)
        if default is not None and type(value) is not type(default) \
                and not (isinstance(value,(int,float)) and isinstance(default,(int,float))
                         and not isinstance(value,bool) and not isinstance(default,bool)):
            return Details(name,default,entry.get("variant"),Reason.ERROR,ErrorCode.TYPE_MISMATCH.value)
        return Details(name,value,entry.get("variant"),_reason(entry.get("reason","DEFAULT")))
    def should_apply(self, name: str) -> bool:
        return bool(self.flags.get(name.partition(".")[0],{}).get("should_apply"))

def csp_connect_src(region: str="GLOBAL", custom_base: str|None=None) -> str:
    normalize_region(region)  # validates; raises on an unknown region
    hosts=["'self'","https://*.confidence.dev"]
    if custom_base:
        # One plain https origin or path: a space or ";" would add sources or directives of its own.
        if not _re.fullmatch(r"https://(\*\.)?[A-Za-z0-9.-]+(:\d+)?(/[A-Za-z0-9._~/-]*)?", custom_base):
            raise ValueError("custom base must be https")
        hosts.append(custom_base.rstrip("/"))
    return "connect-src "+" ".join(hosts)
def provider_secret_gate(environment: str, has_secret: bool) -> bool:
    """Secret server-side only; web bundle carries resolved values."""
    if environment not in ("server","web"): raise ValueError(environment)
    return has_secret if environment=="server" else not has_secret
