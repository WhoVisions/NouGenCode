"""Native Spotify Web API client shape.

Provenance: spotify/spotify-web-api-ts-sdk README invariants reversed
native 2026-12-20. No donor code/install. Factories by auth mode,
extensibility hooks, auto-refresh, typed endpoints, 429 handling.
Transport injected; no network here.
"""
from __future__ import annotations
import math, time
from dataclasses import dataclass, field, replace
from email.utils import parsedate_to_datetime
from typing import Any, Callable
from urllib.parse import urlparse
from spotify_auth import TokenSet, READ_SCOPES

MAX_RETRY_WAIT_S = 5   # longest Retry-After waited out here

def _retry_wait(headers) -> float:
    """Seconds from Retry-After: a number or an HTTP date, in any letter case. Unreadable means do not retry."""
    raw = next((v for k, v in dict(headers or {}).items() if str(k).lower() == "retry-after"), None)
    if raw is None: return 1.0
    try: wait = float(raw)
    except (TypeError, ValueError):
        try: wait = parsedate_to_datetime(str(raw)).timestamp() - time.time()
        except (TypeError, ValueError): return math.inf
    return max(0.0, wait) if math.isfinite(wait) else math.inf

@dataclass
class SdkConfig:
    fetch: Callable|None = None            # (url, init) -> (status, headers, json)
    before_request: Callable = lambda url, init: None
    after_request: Callable = lambda url, init, resp: None
    deserializer: Callable = lambda status, body: body
    validator: Callable = lambda status, body: None   # raise to reject
    error_handler: Callable = lambda err: (_ for _ in ()).throw(err)
    caching: dict = field(default_factory=dict)       # in-memory default

class ApiError(Exception):
    def __init__(self, status, message=""): super().__init__(message or str(status)); self.status=status

@dataclass
class WebApiClient:
    client_id: str
    mode: str                              # user_pkce | client_credentials | access_token
    tokens: TokenSet = field(default_factory=TokenSet)
    scopes: tuple = READ_SCOPES
    config: SdkConfig = field(default_factory=SdkConfig)
    refresh_fn: Callable|None = None
    _secret: str = field(default="", repr=False)

    @classmethod
    def with_user_authorization(cls, client_id, redirect_uri, scopes=READ_SCOPES, **kw):
        p = urlparse(redirect_uri)
        # Compare the parsed host: "http://127.0.0.1.example.com" is not loopback.
        # Spotify refuses "localhost"; http is allowed for a loopback IP only.
        if not (p.scheme == "https" and p.hostname
                or p.scheme == "http" and p.hostname in ("127.0.0.1", "::1") and p.port):
            raise ValueError("redirect must be https, or a loopback IP with a port")
        return cls(client_id, "user_pkce", scopes=tuple(scopes), **kw)
    @classmethod
    def with_client_credentials(cls, client_id, secret, *, server_side: bool, **kw):
        if not server_side:
            raise PermissionError("client secret never in browser/client code")
        return cls(client_id, "client_credentials", _secret=secret, **kw)
    @classmethod
    def with_access_token(cls, client_id, token: TokenSet, **kw):
        """Mixed auth: client PKCE, token posted back to own server."""
        return cls(client_id, "access_token", tokens=token, **kw)

    def _ensure_fresh(self):
        if self.tokens.needs_refresh() and self.tokens.refresh and self.refresh_fn:
            self._refresh()
    def _refresh(self):
        new = self.refresh_fn(self.tokens)
        # Spotify may leave refresh_token out, which means the old one still works.
        self.tokens = new if new.refresh else replace(new, refresh=self.tokens.refresh)

    def request(self, method: str, path: str, params: dict|None=None,
                _retried: bool=False) -> Any:
        if self.config.fetch is None: raise RuntimeError("no transport wired")
        self._ensure_fresh()
        url = "https://api.spotify.com/v1" + path
        if params:
            from urllib.parse import urlencode; url += "?" + urlencode(params)
        init = {"method": method,
                "headers": {"Authorization": f"Bearer {self.tokens.access}"}}
        self.config.before_request(url, init)
        status, headers, body = self.config.fetch(url, init)
        self.config.after_request(url, init, (status, headers, body))
        if status == 429 and not _retried:
            wait = _retry_wait(headers)
            # Retrying early only gets refused again, so a long wait goes to the caller.
            if wait <= MAX_RETRY_WAIT_S:
                time.sleep(wait)
                return self.request(method, path, params, _retried=True)
        if status == 401 and self.tokens.refresh and self.refresh_fn and not _retried:
            self._refresh()
            return self.request(method, path, params, _retried=True)
        try:
            self.config.validator(status, body)
            if status >= 400: raise ApiError(status, str(body)[:200])
        except Exception as e:
            return self.config.error_handler(e)
        return self.config.deserializer(status, body)

    # typed endpoints (read-only surface for overlay)
    def currently_playing(self): return self.request("GET", "/me/player/currently-playing")
    def playback_state(self): return self.request("GET", "/me/player")
    def queue(self): return self.request("GET", "/me/player/queue")
    def profile(self): return self.request("GET", "/me")
    def search(self, q: str, types=("track",), limit: int=20):
        if not q.strip(): raise ValueError("query required")
        return self.request("GET", "/search",
                            {"q": q, "type": ",".join(types), "limit": min(limit,50)})
    def paginate(self, first: dict, key: str="items"):
        """Yield items across next-links via injected transport."""
        page = first
        while page:
            yield from page.get(key, [])
            nxt = page.get("next")
            if not nxt: return
            page = self.request("GET", nxt.replace("https://api.spotify.com/v1",""))
