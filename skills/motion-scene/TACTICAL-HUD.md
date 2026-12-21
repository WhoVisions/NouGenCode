# Tactical Neon HUD — native

Provenance: donor muse-tactical-neon.html supplied by Dave
2026-12-20 as reference; invariants reversed native, donor not
copied/installed, zero external dependencies. Identity Mister Who /
Hotel Visions. Companion to hero overlay + web clipper (stream HUD
surface for NouGenStream).

`native/tactical_hud.py`: HudSpec/Panel/Metric, validate() honesty
gates (provenance required, ESTIMATED labeled, empty refused,
bloom 0.4–1.7, ≤4 panels), cache_savings() labeled math,
render_html() deterministic self-contained page: orbiting conic
panel beams, corner brackets, hash-strip header, metric grids,
saved meter, chips/feed, LIVE footer with mirrored audio bars
(SIM default, mic click-only), snap lower-third 4.2s, bloom slider.

Tests: native/tests/test_tactical_hud.py — 12/12.
