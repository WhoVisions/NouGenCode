"""Native Now Playing overlay — reversed invariants, no donor code/deps.

Donor (Dave, 2026-12-20): YouTube 8JNmYnb5SZc transcript — OBS browser-source
music widget (Spotify / YouTube Music / Apple Music), album art + title +
progress, auto-appear on play, hide-art / auto-hide-duration options, CSS
customisation, any-device playback for Spotify.

Native upgrades over donor: secrets NEVER in widget URL (donor flow pastes
client secret into a web page and bakes identity into a unique URL). Here:
OAuth 2.0 Authorization Code + PKCE, minimal scope, state+nonce, exact
redirect allowlist, tokens server-side in vault/Keymaker only, OBS source
gets a revocable opaque widget token (stored hashed), progress interpolated
locally between polls, provider-normalised track model, tactical-HUD skin.
"""
from __future__ import annotations
import base64, hashlib, html, json, secrets
from dataclasses import dataclass, field

PROVIDERS = ("spotify", "youtube_music", "apple_music")
# Minimal scopes: read current playback only. Never request library/write.
SCOPES = {"spotify": ("user-read-currently-playing", "user-read-playback-state"),
          "youtube_music": (),   # local desktop-app companion bridge, no OAuth
          "apple_music": ()}     # MusicKit user token, server-side only

@dataclass
class Track:
    provider: str; title: str; artist: str
    album: str = ""; art_url: str = ""
    duration_ms: int = 0; progress_ms: int = 0; playing: bool = True
    fetched_at_ms: int = 0
    def validate(self):
        if self.provider not in PROVIDERS: raise ValueError("unknown provider")
        if not self.title.strip(): raise ValueError("title required — no fake track")
        if self.duration_ms < 0 or self.progress_ms < 0: raise ValueError("negative time")
        if self.art_url and not self.art_url.startswith("https://"):
            raise ValueError("art must be https")
        return self
    def progress_at(self, now_ms: int) -> int:
        """Interpolate between polls; freeze when paused; clamp to duration."""
        p = self.progress_ms + (now_ms - self.fetched_at_ms if self.playing else 0)
        return max(0, min(p, self.duration_ms or p))
    def fraction_at(self, now_ms: int) -> float:
        return self.progress_at(now_ms) / self.duration_ms if self.duration_ms else 0.0

def normalize(provider: str, raw: dict, fetched_at_ms: int = 0) -> Track | None:
    """Provider payload -> Track. None = nothing playing (widget hides)."""
    if not raw: return None
    if provider == "spotify":
        item = raw.get("item") or {}
        if not item: return None
        imgs = (item.get("album") or {}).get("images") or []
        return Track(provider, item.get("name",""),
            ", ".join(a.get("name","") for a in item.get("artists",[])),
            (item.get("album") or {}).get("name",""),
            imgs[0]["url"] if imgs else "",
            item.get("duration_ms",0), raw.get("progress_ms",0),
            bool(raw.get("is_playing")), fetched_at_ms).validate()
    if provider == "youtube_music":  # desktop companion bridge payload
        if not raw.get("title"): return None
        return Track(provider, raw["title"], raw.get("artist",""),
            raw.get("album",""), raw.get("art_url",""),
            int(raw.get("duration_ms",0)), int(raw.get("progress_ms",0)),
            bool(raw.get("playing", True)), fetched_at_ms).validate()
    if provider == "apple_music":  # MusicKit nowPlayingItem shape
        a = raw.get("attributes") or raw
        if not a.get("name"): return None
        art = ((a.get("artwork") or {}).get("url","")
               .replace("{w}","600").replace("{h}","600"))
        return Track(provider, a["name"], a.get("artistName",""),
            a.get("albumName",""), art,
            int(a.get("durationInMillis",0)), int(raw.get("progress_ms",0)),
            bool(raw.get("playing", True)), fetched_at_ms).validate()
    raise ValueError("unknown provider")

@dataclass
class WidgetSpec:
    hide_art: bool = False
    auto_hide_s: int = 0          # 0 = stay while playing (donor: &duration=N)
    width: int = 1200; height: int = 350   # donor recommended OBS size
    poll_ms: int = 3000
    skin: str = "tactical"        # tactical HUD neon/purple | hero overlay
    def validate(self):
        if not (0 <= self.auto_hide_s <= 3600): raise ValueError("auto_hide range")
        if self.width < 320 or self.height < 120: raise ValueError("too small")
        if not (1000 <= self.poll_ms <= 30000): raise ValueError("poll range")
        if self.skin not in ("tactical","hero"): raise ValueError("skin")
        return self

# --- Secure OAuth design (design + pure helpers; network/vault injected) ---
def pkce_pair(verifier: str | None = None) -> tuple[str,str]:
    v = verifier or secrets.token_urlsafe(64)
    c = base64.urlsafe_b64encode(hashlib.sha256(v.encode()).digest()).rstrip(b"=").decode()
    return v, c

def authorize_params(provider: str, client_id: str, redirect_uri: str,
                     allowlist: tuple[str,...], state: str, challenge: str) -> dict:
    """No client_secret anywhere client-side. Exact redirect match only."""
    if redirect_uri not in allowlist: raise ValueError("redirect not allowlisted")
    if len(state) < 16: raise ValueError("state too short")
    return {"response_type":"code","client_id":client_id,
            "redirect_uri":redirect_uri,"scope":" ".join(SCOPES[provider]),
            "state":state,"code_challenge":challenge,
            "code_challenge_method":"S256"}

def widget_token() -> tuple[str,str]:
    """OBS URL carries only this opaque revocable token; store hash only.
    Rotating it never touches provider credentials."""
    t = secrets.token_urlsafe(32)
    return t, hashlib.sha256(t.encode()).hexdigest()

def token_ok(presented: str, stored_hash: str) -> bool:
    return secrets.compare_digest(hashlib.sha256(presented.encode()).hexdigest(), stored_hash)

def poll_delay_ms(track: Track | None, spec: WidgetSpec, failures: int = 0) -> int:
    """Backoff on failure; slow-poll when idle/paused; fast near track end."""
    if failures: return min(60000, spec.poll_ms * 2**failures)
    if track is None or not track.playing: return max(spec.poll_ms, 10000)
    remaining = track.duration_ms - track.progress_ms
    return 1000 if 0 < remaining < 5000 else spec.poll_ms

def visible(track: Track | None, spec: WidgetSpec, shown_for_s: float) -> bool:
    if track is None: return False
    if spec.auto_hide_s and shown_for_s >= spec.auto_hide_s: return False
    return True

def render_html(spec: WidgetSpec, endpoint: str = "/now-playing/state") -> str:
    """Self-contained OBS browser source. Polls OUR endpoint (widget token
    header/cookie server-side session), never provider APIs, never secrets.
    Deterministic; all track text inserted via textContent in JS."""
    spec.validate()
    cfg = json.dumps({"endpoint":endpoint,"poll":spec.poll_ms,
                      "hideArt":spec.hide_art,"autoHide":spec.auto_hide_s})
    accent = "#39FF14" if spec.skin=="tactical" else "#FFD24A"
    return f"""<!doctype html><meta charset=utf-8><title>Now Playing</title>
<style>body{{margin:0;background:transparent;font-family:ui-monospace,monospace}}
#np{{display:flex;gap:18px;align-items:center;width:{spec.width}px;height:{spec.height}px;
 background:rgba(2,7,4,.88);border:1px solid {accent};color:#E8FFE8;
 padding:22px;box-sizing:border-box;opacity:0;transition:opacity .45s}}
#np.on{{opacity:1}}img{{width:280px;height:280px;object-fit:cover;border:1px solid #B26BFF}}
#t{{font-size:54px;font-weight:700;line-height:1.05}}#a{{font-size:34px;color:#B26BFF}}
#bar{{height:10px;background:#123;margin-top:20px}}#fill{{height:100%;background:{accent};width:0}}
#src{{font-size:18px;letter-spacing:.25em;color:{accent}}}</style>
<div id=np>{'' if spec.hide_art else '<img id=art alt="">'}
<div style=flex:1><div id=src>NOW PLAYING</div><div id=t></div><div id=a></div>
<div id=bar><div id=fill></div></div></div></div>
<script>const C={cfg};let cur=null,shown=0;
async function tick(){{try{{const r=await fetch(C.endpoint,{{credentials:'same-origin'}});
cur=r.ok?await r.json():null}}catch(e){{cur=null}}
const el=document.getElementById('np');
if(!cur||!cur.title){{el.classList.remove('on');shown=0;return}}
if(el.dataset.k!==cur.title+cur.artist){{shown=Date.now();
el.dataset.k=cur.title+cur.artist;
document.getElementById('t').textContent=cur.title;
document.getElementById('a').textContent=cur.artist;
document.getElementById('src').textContent='NOW PLAYING · '+cur.provider.replace('_',' ').toUpperCase();
const art=document.getElementById('art');if(art&&cur.art_url)art.src=cur.art_url}}
el.classList.toggle('on',!(C.autoHide&&(Date.now()-shown)/1000>=C.autoHide));
if(cur.duration_ms)document.getElementById('fill').style.width=
 Math.min(100,100*(cur.progress_ms+(cur.playing?Date.now()-cur.fetched_at_ms:0))/cur.duration_ms)+'%'}}
setInterval(tick,C.poll);tick();</script>"""
