# Now Playing Overlay — native reversal

Provenance: Dave donor 2026-12-20 — YouTube `8JNmYnb5SZc` transcript +
nutty.gg named as reference only; github.com/spotify
named by Dave as the official Spotify API/SDK reference route. Nothing installed, subscribed, or scraped;
invariants reversed into dependency-free native code.

## Invariants kept
OBS browser source; album art + title + artist + progress bar; auto-appear
on play, hide on stop; Spotify any-device playback; YouTube Music via local
desktop companion bridge; Apple Music via MusicKit; `hide_art` and
`auto_hide_s` (donor `&hideAlbumArt` / `&duration=N`) as typed spec fields,
not URL string surgery; CSS skinning; 1200×350 default, scales.

## Native upgrades / security (donor flow rejected)
- Donor asks user to paste client ID + **client secret** into a website and
  bakes identity into a unique widget URL. **Never here.**
- OAuth 2.0 Authorization Code + **PKCE (S256)**, minimal scopes
  (`user-read-currently-playing`, `user-read-playback-state`), `state`
  ≥16 chars, exact redirect-URI allowlist.
- Provider tokens live server-side only (Keymaker/vault), refresh rotation
  server-side; browser source polls our `/now-playing/state` endpoint and
  holds only a revocable opaque widget token, stored hashed (SHA-256),
  rotatable without touching provider credentials. No secret, access token,
  or refresh token in any URL, page, or chat.
- YouTube Music: local companion bridge payload, no third-party account
  link. Apple Music: MusicKit user token server-side only.
- Progress interpolated locally between polls (freeze on pause, clamp at
  duration); poll backoff on failure (hidden after three misses),
  slow-poll idle, fast-poll near end.
- Track text via `textContent` (no HTML injection from metadata); art
  https-only; empty title refused — no fake track.
- Skins: `tactical` (neon HUD, PR #49 palette) and `hero` (overlay PR #48
  gold karaoke accent). Same shorts/stream system.

## Wiring (next, needs Dave's provider app)
1. Official route only: Spotify Web API (github.com/spotify SDKs as
   reference; native code stays dependency-free). Dave creates Spotify dev app, registers exact redirect URI.
2. Client ID via secure connector flow (no secret needed with PKCE public
   client; if confidential client chosen, secret goes to Keymaker only).
3. Server endpoint exchanges code, stores tokens in vault, serves state.
4. OBS browser source → local overlay URL + widget token; rotate anytime.

## Amendment 2026-12-20 — spotify-ui topic + spotify/ios-sdk
Provenance: github.com/topics/spotify-ui (33 public repos, mostly UI
clones; sampled francoborrelli/spotify-react-web-client and
Chaitanya-Shahare/ytspot, both MIT — invariants only, zero code copied,
nothing installed) + official github.com/spotify/ios-sdk (App Remote;
no SDK binary/code used; Spotify Developer Terms govern any wiring).
Rejected: full clone/sidebar/library/search surfaces (overlay is
read-only), playback commands, ad-stripping, token-in-redirect-URL.
Native adds (23/23 tests): player-bar state badges (explicit, shuffle,
repeat off/context/track, liked, context, device), up-next, elapsed /
remaining times, EQ bars animated only while playing, art-derived
accent with contrast clamp (`pick_accent`), long-title marquee,
synced-lyric line picker (`current_lyric`, unsorted refused),
prefers-reduced-motion. App Remote invariants: subscribe-to-player-state
transport preferred over poll when available, explicit connection
lifecycle (disconnect on background, reconnect on active), playback
restrictions (can_skip_next/can_seek), user-capabilities Premium gate
(unknown = False). Controls remain state only — overlay never commands
playback; scopes stay read-only (app-remote-control NOT requested).

## Amendment 2026-12-20 — crmne/spotifast
MIT Rust native client, invariants only (no code/install/librespot/
Soloist). Adopted: Connect-push refresh coalescing (>=1s apart, fold
into one follow-up while read pending, position/volume pushes never
refresh, self-device pushes ignored, polling fallback), lyrics
fallback Spotify -> LRCLIB -> cached (stale beats blank), device
ranking (active, frequent, recent), no-account DEMO track labeled,
compact `mini` skin. Wiring rules: separate library vs playback
approvals, loopback redirect `http://127.0.0.1:<port>/login`, client
ID only (PKCE), tokens in protected storage/Keymaker, Premium gate
for playback (browse/read may work free — never promise). Rejected:
local playback engine, EQ/visualizers/MilkDrop, Winamp skins, library
editing — overlay stays read-only state. 27/27 tests.

## Confidence flags + Android auth + Ads agentic (2026-12-20)
Provenance: spotify/confidence-sdk-android (Apache-2.0),
spotify/android-auth, spotify/ads-agentic-tools — README invariants
reversed native, no code copied, nothing installed.
- feature_flags.py: OpenFeature-shaped typed Details (value/variant/
  reason/error), struct dot-notation, deterministic bucket split,
  targeting, prefetch cache FetchAndActivate vs ActivateAndFetchAsync,
  storage Empty/Fresh/Stale (unknown=stale), exposure apply dedupe,
  event tracking, visitor-id default/custom/disabled, debug stored-vs-
  active snapshot with no side effects, local-resolver URL gate,
  secret never in repr/URL. Overlay A/B: skin variants per viewer.
- spotify_auth.py: declared redirect receiver (https autoVerify,
  http loopback only), Custom Tabs never WebView, auth/store flavor
  fallback, PKCE S256 + state, tokens atomic 0600 (on Windows the
  file takes its folder's access list, so the store stays under the
  user profile), refresh skew;
  ads preflight vs OpenAPI paths + attribution gate, campaign
  draft-by-default, launch approval + budget cap. No spend automated.
Tests: test_flags_auth.py 20/20 (suite total 47/47 with now-playing).

## Web API TS SDK (2026-12-20)
Provenance: spotify/spotify-web-api-ts-sdk README, reversed native.
web_api_client.py: factories user-PKCE / client-credentials
(server-only gate, secret never client-side) / access-token postback
(mixed auth), auto-refresh + 401 refresh-retry, 429 Retry-After,
SdkConfig hooks fetch/before/after/deserializer/validator/error/
caching, typed read endpoints, pagination. Transport injected.

## Confidence Rust + Python (2026-12-20)
Provenance: spotify/confidence-sdk-rust + confidence-sdk-python
(both Apache-2.0), README invariants reversed native, no code/install.
Rust: provider registered once on singleton (replace explicit),
named clients, immutable EvaluationContext builder (targeting key +
scalar custom fields), per-evaluation context override that never
mutates shared provider context (server-safe), typed bool/string/
int/float/object detail getters, coded errors (FLAG_NOT_FOUND /
TYPE_MISMATCH / PROVIDER_NOT_READY / PROPERTY_NOT_FOUND), region
normalization EU/US/GLOBAL. Python: ProviderConfig timeout budget
100–30000ms (default 10000), custom resolve URL gate, injected
logger with secret/context fields dropped, anonymous latency/status
telemetry. Native upgrades: telemetry OFF by default (donor default
on rejected), no debug logging of context/secret, maintenance-mode
remote SDK path superseded by local-resolver cache already native.

## Confidence AI Plugins + JS SDK (2026-12-20)
Provenance: spotify/confidence-ai-plugins + confidence-sdk-js
(Apache-2.0), README invariants only, nothing installed.
Plugins: migration plan-first (flag/code mapping, Optimizely access
phase first, execute needs approval), MCP flags vs docs split
(docs read-only, flag writes approval-gated), agent telemetry
kill-switch CONFIDENCE_TELEMETRY=false / CI, fixed snake_case error
codes only. JS: server-resolved FlagBundle forwarded to browser —
pure evaluate, dot-notation, type-mismatch coded, should_apply /
assignment origin, no secret client-side; CSP connect-src builder;
injected fetch + readiness wait; provider secret gate server-only.
Rejected: session recording (consent-gated, not native), web
clientSecret, plugin installs/MCP account creation.

## spotify.github.io + Lelonio/Square (2026-12-20)
Provenance: spotify/spotify.github.io (Apache-2.0, showcase site for
hand-picked open-source projects, Jekyll + Actions, GraphQL data into
generated YAML not committed) + Lelonio/Square (GPL-3.0 unofficial
Spotify Premium/YouTube Music client) — invariants only, zero code.
showcase.py: curated hand-picked entries are source of truth, generated
stats merge but never create/override, stale stats labeled, static
deterministic escaped render, refresh token by env-var name only.
player_surface.py: two sources one surface (switch preserves
queue/position), Liquid-Glass skin params + lite/OLED, quality badge
real-format only, sleep timer 5-60/end-of-song fade, effect presets as
state, synced lyric picker with translation/romanization/per-output
delay, Wrapped history rollup, credits line.
REJECTED: private endpoints/protocol re-implementation (donor's own
disclaimer), librespot/Soloist engines, downloads, library editing.
Suite 74/74.
