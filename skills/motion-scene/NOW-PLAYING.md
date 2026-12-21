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
  duration); poll backoff on failure, slow-poll idle, fast-poll near end.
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
