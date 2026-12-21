# FX-3D Engine — native spec

Provenance: OBS Forum resource `3d-effect.1692` (exeldro, `obs-3d-effect`),
lane report 2026-12-21. Invariants reversed native; donor not downloaded,
installed, or copied. Companion to `3D-EFFECT.md` (Python core, PR #53).

The whole effect is one 4×4 projective transform per target:
`Projection × Translate × Rotate(X,Y,Z) × Shear(X,Y) × Scale(X,Y,Z)`.
GPU `transform` only — no filter/blur, no mask-composite, no VRAM blit.

## Files

- `native/fx-3d-engine.js` — zero-dep engine (browser global `NouGen3D`,
  CommonJS in Node). Drop into `~/.nougen/stream/overlays/` beside overlays.
- `native/fx-3d-controller.html` — interactive preset controller (OBS
  browser source or plain page): targets `#show #term #chat #lower`,
  preset buttons, sliders, mode toggle, coin-flip/idle-float, live
  `fx_3d.json` output + diagnostics line.
- `native/tests/test_fx_3d_engine.mjs` — 23 tests (`node --test …`).
  With `effect3d.py`'s 26: **49/49** on this PR.

## Param contract

| param | values | notes |
|---|---|---|
| `mode` | `perspective` \| `orthographic` | vanishing point via fov / parallel lines |
| `fov` | 1–179° | perspective only; distance = (h/2)/tan(fov/2) |
| `rot` | `{x,y,z}` −180..180° | donor range |
| `pos` | `{x,y,z}` px | z toward viewer; no depth in orthographic (diagnosed) |
| `scale` | `{x,y,z}` multiplier | 1 = 100% (Python core uses donor %; z = matrix parity) |
| `shear` | `{x,y}` −60..60° skew | oblique correction / HUD slant (Python: factor = tan°) |

Out-of-range clamps and reports in `adjustments` — never NaN into the DOM.
Bad mode/preset/animation throws with the valid list.

Presets: `flat`, `cockpit`, `isometric` (orthographic, rotX 35.26°,
rotY +45°), `isometric-left` (−45°), `coin-flip` (edge-on pose),
`card-tilt`, `idle-float`, `keystone`, `floor`. Native motion replaces the
donor's external Move plugin: `tween(a,b,t,easing)` (shortest-path angles
across ±180, cross-mode tween refused) and deterministic
`sampleAnimation('idle-float'|'coin-flip', tMs)` — host passes elapsed ms,
no wall clock inside; coin-flip swaps at edge-on so the panel never mirrors.

## API

```js
NouGen3D.set('#show', 'cockpit');
NouGen3D.set('#term', { mode: 'orthographic', rot: { x: 35.26, y: 45 } });
NouGen3D.fromConfig({ targets: { '#chat': 'card-tilt', '#lower': 'flat' } });
await NouGen3D.loadConfig('fx_3d.json');       // same shape, fetched
const stop = NouGen3D.animate('#show', 'idle-float');
NouGen3D.mountController(el, { target: '#show', onChange });
NouGen3D.toTransform(params)  // CSS string, Projection>T>R>Shear>Scale
NouGen3D.matrix4(params)      // row-major 4×4, same contract as below
NouGen3D.diagnostics(params)  // backface / edge-on / fov / shear fix list
```

`fx_3d.json`: `{ "targets": { "#show": "cockpit", "#term": {…params…} } }`
or single `{ "target": "#show", "preset": "cockpit" }`.

## Video sources — QMatrix4x4 spec (for the Qt Quick composer lane)

Spec only; no message sent. Attach the matrix to the source's GPU quad
(`QSGTransformNode`) — zero extra FBO/VRAM. Build in this order
(column-vector convention, matching `matrix4()` row-major output transposed
for Qt's column-major `data()`):

```cpp
QMatrix4x4 m;
if (mode == Perspective) m.perspective(fov, aspect, nearPlane, farPlane);
// orthographic: m.ortho(...) or identity projection for parallel lines
m.translate(pos.x, pos.y, pos.z);
m.rotate(rot.z, 0, 0, 1); m.rotate(rot.y, 0, 1, 0); m.rotate(rot.x, 1, 0, 0);
QMatrix4x4 shear; shear(0,1) = tan(shearX); shear(1,0) = tan(shearY);
m *= shear;
m.scale(scale.x, scale.y, scale.z);
node->setMatrix(m);
```

Parity checks the composer lane can run against this repo: flat+orthographic
= identity; isometric `matrix4()[14] == 0` (no perspective w row);
perspective flat `matrix4()[14] == -1/perspectivePx(fov, height)`.
Caveat: CSS `perspective()` is a viewer-distance term, Qt `perspective()`
is a frustum — same fov/rot/shear/scale inputs, projection term differs by
host; do not copy the CSS pixel distance into the frustum near/far.
