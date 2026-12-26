"""Native Spotify auth + agentic-ads guardrails.

Provenance: spotify/android-auth + spotify/ads-agentic-tools READMEs,
invariants reversed native 2026-12-20. No donor code/install/plugin.
Auth: declared redirect receiver, Custom Tabs (never WebView), flavor
fallback, PKCE S256, tokens 0600 atomic, refresh-before-call.
Ads: OpenAPI preflight, attribution gate, draft-by-default, spend gate.
"""
from __future__ import annotations
import math
import base64, hashlib, os, secrets, tempfile, time
from dataclasses import dataclass, field
from urllib.parse import urlencode, urlparse

READ_SCOPES = ("user-read-currently-playing", "user-read-playback-state")

@dataclass(frozen=True)
class RedirectReceiver:
    """App must declare its own receiver (android-auth v5 invariant)."""
    scheme: str; host: str; path: str = "/callback"
    auto_verify: bool = False
    port: int | None = None             # loopback: the port the app listens on
    def __post_init__(self):
        if not self.scheme or not self.host:
            raise ValueError("redirect scheme+host must be declared")
        # Schemes ignore case, so "HTTP" must meet the same rules as "http".
        object.__setattr__(self, "scheme", self.scheme.lower())
        if self.scheme == "https" and not self.auto_verify:
            raise ValueError("https redirect needs autoVerify app-links")
        # Spotify refuses "localhost"; http is allowed for a loopback IP only.
        if self.scheme == "http" and self.host not in ("127.0.0.1", "::1"):
            raise ValueError("http redirect only loopback: 127.0.0.1 or ::1")
        if self.port is not None and not 1 <= self.port <= 65535:
            raise ValueError("redirect port must be 1..65535")
    @property
    def uri(self):
        host = f"[{self.host}]" if ":" in self.host else self.host
        port = f":{self.port}" if self.port is not None else ""
        return f"{self.scheme}://{host}{port}{self.path}"
    def matches(self, uri: str) -> bool:
        try:
            p = urlparse(uri)
            got = (p.scheme, p.hostname, p.port, p.path)
        except ValueError:              # malformed host or port
            return False
        return got == (self.scheme, self.host, self.port, self.path)

def auth_surface(app_installed: bool, flavor: str = "auth") -> str:
    """Flavor fallback: auth->browser/custom-tab, store->play store.
    Never WebView (Google/Facebook login refuse it)."""
    if app_installed: return "spotify_app"
    if flavor == "store": return "play_store"
    if flavor == "auth": return "custom_tab"
    raise ValueError(flavor)

@dataclass
class PkceFlow:
    client_id: str                      # public metadata, shareable
    redirect: RedirectReceiver
    scopes: tuple = READ_SCOPES
    _verifier: str = field(default="", repr=False)
    _state: str = field(default="", repr=False)
    def authorize_url(self) -> str:
        self._verifier = secrets.token_urlsafe(64)
        self._state = secrets.token_urlsafe(24)
        challenge = base64.urlsafe_b64encode(
            hashlib.sha256(self._verifier.encode()).digest()).rstrip(b"=").decode()
        q = urlencode({"response_type": "code", "client_id": self.client_id,
                       "redirect_uri": self.redirect.uri,
                       "scope": " ".join(self.scopes), "state": self._state,
                       "code_challenge_method": "S256",
                       "code_challenge": challenge})
        return f"https://accounts.spotify.com/authorize?{q}"
    def check_callback(self, uri: str) -> str:
        if not self.redirect.matches(uri): raise ValueError("redirect mismatch")
        from urllib.parse import parse_qs
        qs = parse_qs(urlparse(uri).query)
        if qs.get("state", [None])[0] != self._state:
            raise ValueError("state mismatch")
        code = qs.get("code", [None])[0]
        if not code: raise ValueError("no code")
        return code
    @property
    def verifier(self): return self._verifier  # memory only, never persisted

def store_tokens_atomic(path: str, payload: bytes) -> None:
    """Atomic replace, owner-only, never printed (ads-agentic invariant).

    POSIX: the file is created 0600. Windows has no mode bits, so the file
    takes the access list of its folder: keep the token store under the
    user's own profile there, never in a shared folder.
    """
    d = os.path.dirname(path) or "."
    fd, tmp = tempfile.mkstemp(dir=d)
    try:
        # mkstemp already creates the file 0600; os.fchmod is missing on Windows.
        with os.fdopen(fd, "wb") as f: f.write(payload)
        os.replace(tmp, path)
    except BaseException:
        try: os.unlink(tmp)
        except OSError: pass
        raise

@dataclass
class TokenSet:
    access: str = field(repr=False, default="")
    refresh: str = field(repr=False, default="")
    expires_at: float = 0.0
    def needs_refresh(self, now: float|None=None, skew_s: float = 60) -> bool:
        return (time.time() if now is None else now) >= self.expires_at - skew_s

# --- agentic ads guardrails (draft-by-default, no spend without yes) ---
@dataclass
class AdsRequest:
    method: str; path: str; body: dict = field(default_factory=dict)
    attribution: dict = field(default_factory=dict)

def preflight(req: AdsRequest, spec_paths: dict) -> list[str]:
    """Validate against OpenAPI spec paths before sending; attribution gate."""
    errs = []
    if req.path not in spec_paths: errs.append(f"path not in spec: {req.path}")
    elif req.method.lower() not in spec_paths[req.path]:
        errs.append(f"method not in spec: {req.method} {req.path}")
    if not req.attribution.get("client_id"):
        errs.append("attribution client_id header required")
    return errs

@dataclass
class CampaignDraft:
    name: str; daily_budget: float; currency: str = "USD"
    targeting: dict = field(default_factory=dict)
    status: str = "draft"               # staged, never auto-launched
    def launch(self, approved: bool, budget_cap: float):
        if approved is not True: raise PermissionError("launch needs explicit approval")
        if not (math.isfinite(self.daily_budget) and math.isfinite(budget_cap)) \
                or self.daily_budget <= 0 or self.daily_budget > budget_cap:
            raise ValueError("budget outside cap")
        if not self.targeting: raise ValueError("targeting required")
        self.status = "launched"; return self
