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

Amendment (Dave, 2026-12-20): github.com/topics/spotify-ui (33 repos,
mostly UI clones; sampled francoborrelli/spotify-react-web-client MIT and
Chaitanya-Shahare/ytspot MIT — invariants only, no code copied) +
official spotify/ios-sdk (App Remote: subscribe to player state/context,
playback options/restrictions, library state, user capabilities,
disconnect-on-background; no SDK binary/code used, Developer Terms apply).
Native adds: context/device/shuffle/repeat/liked/explicit, up-next,
elapsed/remaining, EQ only while playing, art-accent contrast clamp,
long-title marquee, synced-lyric line picker, subscribe-vs-poll transport
+ connection lifecycle. Read-only overlay: controls are state badges,
never playback commands.

Spotifast amendment (Dave, 2026-12-20): crmne/spotifast, MIT, Rust native
client — invariants only, no code/install/librespot. Adds Connect-push
refresh coalescing, lyrics fallback+cache, device ranking, demo mode,
compact mini skin. Separate library/playback approvals + loopback
redirect + protected-storage token keeping adopted as wiring rules.
"""
from __future__ import annotations
import base64, hashlib, json, secrets
from dataclasses import dataclass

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
    # spotify-ui player-bar + iOS App Remote player-state invariants
    explicit: bool = False; context: str = ""; device: str = ""
    shuffle: bool | None = None; repeat: str = "off"  # off|context|track
    liked: bool | None = None; up_next: str = ""
    can_skip_next: bool = True; can_seek: bool = True
    def validate(self):
        if self.provider not in PROVIDERS: raise ValueError("unknown provider")
        if not self.title.strip(): raise ValueError("title required — no fake track")
        if self.duration_ms < 0 or self.progress_ms < 0: raise ValueError("negative time")
        if self.art_url and not self.art_url.startswith("https://"):
            raise ValueError("art must be https")
        if self.repeat not in ("off","context","track"):
            raise ValueError("repeat mode")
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
            item.get("duration_ms") or 0, raw.get("progress_ms") or 0,  # Spotify may send null
            bool(raw.get("is_playing")), fetched_at_ms,
            explicit=bool(item.get("explicit")),
            context=(raw.get("context") or {}).get("type",""),
            device=(raw.get("device") or {}).get("name",""),
            shuffle=raw.get("shuffle_state"),
            repeat=raw.get("repeat_state","off") or "off",
            up_next=raw.get("up_next",""),
            can_skip_next=not (raw.get("actions") or {}).get("disallows",{}).get("skipping_next",False),
            can_seek=not (raw.get("actions") or {}).get("disallows",{}).get("seeking",False)).validate()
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
    show_badges: bool = True; show_times: bool = True; show_up_next: bool = True
    def validate(self):
        if not (0 <= self.auto_hide_s <= 3600): raise ValueError("auto_hide range")
        if self.width < 320 or self.height < 120: raise ValueError("too small")
        if not (1000 <= self.poll_ms <= 30000): raise ValueError("poll range")
        if self.skin not in ("tactical","hero","mini"): raise ValueError("skin")
        return self

# --- Secure OAuth design (design + pure helpers; network/vault injected) ---
def pkce_pair(verifier: str | None = None) -> tuple[str,str]:
    v = verifier or secrets.token_urlsafe(64)
    c = base64.urlsafe_b64encode(hashlib.sha256(v.encode()).digest()).rstrip(b"=").decode()
    return v, c

def authorize_params(provider: str, client_id: str, redirect_uri: str,
                     allowlist: tuple[str,...], state: str, challenge: str) -> dict:
    """No client_secret anywhere client-side. Exact redirect match only."""
    if isinstance(allowlist, str): allowlist = (allowlist,)   # "in" on text would match any part of it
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

def fmt_time(ms: int) -> str:
    ms=max(0,int(ms)); s=ms//1000
    return f"{s//60}:{s%60:02d}" if s<3600 else f"{s//3600}:{s%3600//60:02d}:{s%60:02d}"
def remaining_ms(track: Track, now_ms: int) -> int:
    return max(0, track.duration_ms - track.progress_at(now_ms)) if track.duration_ms else 0
def badges(track: Track) -> tuple[str,...]:
    """Player-bar state as read-only badges (spotify-ui invariant)."""
    out=[]
    if track.explicit: out.append("E")
    if track.shuffle: out.append("SHUFFLE")
    if track.repeat!="off": out.append("REPEAT "+track.repeat.upper())
    if track.liked: out.append("LIKED")
    if track.context: out.append(track.context.upper())
    if track.device: out.append(track.device)
    return tuple(out)
def pick_accent(rgb: tuple[int,int,int], fallback: str="#39FF14") -> str:
    """Art-derived accent (clone invariant) clamped for dark-bg contrast."""
    if len(rgb)!=3 or any(not 0<=c<=255 for c in rgb): return fallback
    r,g,b=rgb; lum=(0.2126*r+0.7152*g+0.0722*b)/255
    if lum<0.35:  # lift toward white until readable, hue preserved-ish
        k=(0.35-lum)/max(1e-9,1-lum); r,g,b=[round(c+(255-c)*k) for c in rgb]
    return f"#{r:02X}{g:02X}{b:02X}"
def marquee_needed(title: str, max_chars: int=28) -> bool:
    return len(title.strip())>max_chars
def current_lyric(lines: list[tuple[int,str]], progress_ms: int) -> str:
    """Synced-lyrics invariant: last line at/before progress; '' before first.
    Lines must be time-sorted; unsorted input refused, never guessed."""
    if any(lines[i][0]>lines[i+1][0] for i in range(len(lines)-1)):
        raise ValueError("lyric lines unsorted")
    cur=""
    for t,text in lines:
        if t<=progress_ms: cur=text
        else: break
    return cur
# iOS App Remote invariants: subscribe (push) beats poll; lifecycle explicit.
TRANSPORTS=("poll","subscribe")
def transport_for(provider: str, app_remote: bool=False) -> str:
    return "subscribe" if (provider=="spotify" and app_remote) else "poll"
_LIFECYCLE={"disconnected":{"connecting"},"connecting":{"connected","disconnected"},
 "connected":{"background","disconnected"},"background":{"connecting","disconnected"}}
def lifecycle_ok(a: str, b: str) -> bool:
    """disconnect on background, reconnect on active (ios-sdk courtesy rule)."""
    return b in _LIFECYCLE.get(a,set())
def can_play_on_demand(capabilities: dict) -> bool:
    """User-capabilities invariant: Premium gate, unknown = False."""
    return bool(capabilities.get("can_play_on_demand"))

# --- Spotifast invariants (crmne/spotifast MIT, reversed native) ---
class RefreshCoalescer:
    """Connect push -> refresh, coalesced: >=1s apart, never while a read is
    pending (fold into ONE follow-up), position ticks never refresh,
    self-device pushes ignored, volume-only needs no extra request."""
    def __init__(self, min_gap_ms: int=1000):
        self.min_gap_ms=min_gap_ms; self.last_ms=-10**9
        self.pending=False; self.followup=False
    def on_push(self, now_ms: int, kind: str, self_device: bool=False) -> str:
        if kind in ("position","volume"): return "ignore"
        if self_device: return "ignore"
        if self.pending or now_ms-self.last_ms<self.min_gap_ms:
            self.followup=True; return "fold"
        self.pending=True; self.last_ms=now_ms; return "refresh"
    def read_done(self, now_ms: int) -> str:
        self.pending=False
        if self.followup and now_ms-self.last_ms>=self.min_gap_ms:
            self.followup=False; self.pending=True; self.last_ms=now_ms
            return "refresh"
        return "idle" if not self.followup else "wait"
def lyric_source(spotify_ok: bool, lrclib_ok: bool, cached: bool) -> str:
    """Lyrics fallback chain; stale cache beats blank during outage."""
    if spotify_ok: return "spotify"
    if lrclib_ok: return "lrclib"
    return "cache" if cached else "none"
def rank_devices(devices: list[dict]) -> list[dict]:
    """Frequent/recent outputs rise; active first. Pure, stable."""
    return sorted(devices, key=lambda d:(not d.get("active"),
        -d.get("uses",0), -d.get("last_used_ms",0), d.get("name","")))
def demo_track() -> Track:
    """No-account demo invariant — labeled DEMO, never passed as real."""
    return Track("spotify","DEMO — no account connected","NouGen",
                 duration_ms=180000, progress_ms=42000).validate()

_MINI_CSS = ("#np{gap:12px;padding:12px}img{width:96px;height:96px}#t{font-size:28px}#a{font-size:20px}"
             "#src{font-size:12px}#meta,#times{font-size:14px}#bar{height:6px;margin-top:8px}")

def render_html(spec: WidgetSpec, endpoint: str = "/now-playing/state") -> str:
    """Self-contained OBS browser source. Polls OUR endpoint (widget token
    header/cookie server-side session), never provider APIs, never secrets.
    Deterministic; all track text inserted via textContent in JS."""
    spec.validate()
    cfg = json.dumps({"endpoint":endpoint,"poll":spec.poll_ms,
                      "autoHide":spec.auto_hide_s,"badges":spec.show_badges,
                      "times":spec.show_times,"upNext":spec.show_up_next}).replace("<", "\\u003c")
    # ^ inline-script safe: an endpoint containing "</script>" cannot end the tag early.
    accent = "#39FF14" if spec.skin=="tactical" else "#FFD24A"
    return f"""<!doctype html><meta charset=utf-8><title>Now Playing</title>
<style>body{{margin:0;background:transparent;font-family:ui-monospace,monospace}}
#np{{display:flex;gap:18px;align-items:center;width:{spec.width}px;height:{spec.height}px;
 background:rgba(2,7,4,.88);border:1px solid {accent};color:#E8FFE8;
 padding:22px;box-sizing:border-box;opacity:0;transition:opacity .45s}}
#np.on{{opacity:1}}img{{width:280px;height:280px;object-fit:cover;border:1px solid #B26BFF}}
#t{{font-size:54px;font-weight:700;line-height:1.05}}#a{{font-size:34px;color:#B26BFF}}
#bar{{height:10px;background:#123;margin-top:20px}}#fill{{height:100%;background:{accent};width:0}}
#src{{font-size:18px;letter-spacing:.25em;color:{accent}}}
#meta{{font-size:22px;color:#9fd8a8}}#times{{font-size:24px;color:#E8FFE8}}
.eq{{display:inline-flex;gap:3px;vertical-align:middle;margin-left:14px}}
.eq i{{width:5px;height:14px;background:{accent};animation:eq .7s ease-in-out infinite alternate}}
.eq i:nth-child(2){{animation-delay:.18s}}.eq i:nth-child(3){{animation-delay:.36s}}
.paused .eq i{{animation-play-state:paused;height:5px}}
@keyframes eq{{from{{transform:scaleY(.3)}}to{{transform:scaleY(1)}}}}
.marquee{{white-space:nowrap;overflow:hidden;animation:mq 9s linear infinite alternate}}
@keyframes mq{{from{{text-indent:0}}to{{text-indent:-35%}}}}
@media (prefers-reduced-motion:reduce){{.eq i,.marquee{{animation:none}}}}
{_MINI_CSS if spec.skin=="mini" else ""}</style>
<div id=np>{'' if spec.hide_art else '<img id=art alt="">'}
<div style=flex:1><div><span id=src>NOW PLAYING</span><span class=eq><i></i><i></i><i></i></span></div><div id=t></div><div id=a></div><div id=meta></div><div id=times></div>
<div id=bar><div id=fill></div></div></div></div>
<script>const C={cfg};let cur=null,shown=0,miss=0;
const $=id=>document.getElementById(id);
function draw(){{const el=$('np');if(!cur)return;
el.classList.toggle('on',!(C.autoHide&&(Date.now()-shown)/1000>=C.autoHide));
const fmt=ms=>{{const s=Math.floor(Math.max(0,ms)/1000);return Math.floor(s/60)+':'+String(s%60).padStart(2,'0')}};
let prog=cur.progress_ms+(cur.playing?Math.max(0,Date.now()-cur.fetched_at_ms):0);
if(cur.duration_ms)prog=Math.min(prog,cur.duration_ms);
$('times').textContent=C.times&&cur.duration_ms?fmt(prog)+' / -'+fmt(cur.duration_ms-prog):'';
$('fill').style.width=cur.duration_ms?100*prog/cur.duration_ms+'%':'0%'}}
function hide(){{cur=null;const el=$('np');el.classList.remove('on');delete el.dataset.k}}
function show(){{const el=$('np'),k=cur.title+'|'+cur.artist;
if(el.dataset.k!==k){{shown=Date.now();el.dataset.k=k;
$('t').textContent=cur.title;$('a').textContent=cur.artist;
$('t').classList.toggle('marquee',cur.title.length>28)}}
$('src').textContent='NOW PLAYING · '+cur.provider.replace('_',' ').toUpperCase();
const bd=[];if(C.badges){{if(cur.explicit)bd.push('E');if(cur.shuffle)bd.push('SHUFFLE');
if(cur.repeat&&cur.repeat!=='off')bd.push('REPEAT '+cur.repeat.toUpperCase());
if(cur.liked)bd.push('LIKED');if(cur.context)bd.push(cur.context.toUpperCase());
if(cur.device)bd.push(cur.device)}}if(C.upNext&&cur.up_next)bd.push('NEXT: '+cur.up_next);
$('meta').textContent=bd.join(' · ');
el.classList.toggle('paused',!cur.playing);
const art=$('art');if(art&&(art.dataset.u||'')!==(cur.art_url||'')){{art.dataset.u=cur.art_url||'';
if(cur.art_url)art.src=cur.art_url;else art.removeAttribute('src');art.style.visibility=cur.art_url?'':'hidden'}}
draw()}}
async function tick(){{let next=C.poll;
try{{const r=await fetch(C.endpoint,{{credentials:'same-origin'}});if(!r.ok)throw new Error(r.status);
const s=r.status===204?null:await r.json();miss=0;
if(s&&s.title){{cur=s;show();
const left=s.playing&&s.duration_ms?s.duration_ms-s.progress_ms:0;
if(left>0)next=Math.max(1000,Math.min(next,left+300))}}
else{{hide();next=C.poll*2}}}}
catch(e){{miss++;if(miss>=3)hide();next=Math.min(60000,C.poll*2**Math.min(miss,5))}}
setTimeout(tick,next)}}
setInterval(draw,500);tick();</script>"""
