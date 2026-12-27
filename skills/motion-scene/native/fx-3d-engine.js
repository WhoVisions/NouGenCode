/* fx-3d-engine.js — NouGen native 3D overlay engine.
 * Provenance: OBS Forum resource 3d-effect.1692 (exeldro, obs-3d-effect),
 * lane report 2026-12-21. Invariants reversed native; donor not downloaded,
 * installed, or copied. Zero dependencies.
 *
 * One 4x4 projective transform per target:
 *   Projection x Translate x Rotate(X,Y,Z) x Shear(X,Y) x Scale(X,Y,Z)
 * GPU `transform` only — no filter/blur/mask-composite, no VRAM blit.
 *
 * Browser:  <script src="fx-3d-engine.js"></script>
 *           NouGen3D.set('#show', 'cockpit');
 *           NouGen3D.set('#term', {mode:'orthographic', rot:{x:35.26,y:45}});
 *           NouGen3D.fromConfig({targets:{'#chat':'card-tilt','#lower':'flat'}});
 * Node:     const {NouGen3D} = require('./fx-3d-engine.js'); // tests / tooling
 *
 * Param contract (lane spec):
 *   mode  'perspective' (vanishing point via fov) | 'orthographic' (parallel)
 *   fov   1..179 degrees (perspective only)
 *   rot   {x,y,z} degrees, donor range -180..180
 *   pos   {x,y,z} px (z toward viewer)
 *   scale {x,y,z} unitless multiplier (1 = 100%; z kept for matrix parity)
 *   shear {x,y} degrees of skew (oblique correction / HUD slant), -60..60
 * Out-of-range values are clamped and reported, never NaN into the DOM.
 */
'use strict';

const MODES = ['perspective', 'orthographic'];
const DEFAULTS = Object.freeze({
  mode: 'perspective', fov: 60,
  rot: { x: 0, y: 0, z: 0 }, pos: { x: 0, y: 0, z: 0 },
  scale: { x: 1, y: 1, z: 1 }, shear: { x: 0, y: 0 },
});
const LIMITS = {
  fov: [1, 179], rot: [-180, 180], pos: [-4000, 4000],
  scale: [0, 10], shear: [-60, 60],
};
const TARGETS = ['#show', '#term', '#chat', '#lower'];

const PRESETS = Object.freeze({
  flat: {},
  cockpit: { fov: 55, rot: { x: 8, y: -14, z: 0 }, shear: { x: 0, y: 2 } },
  isometric: { mode: 'orthographic', rot: { x: 35.26, y: 45, z: 0 } },
  'isometric-left': { mode: 'orthographic', rot: { x: 35.26, y: -45, z: 0 } },
  'coin-flip': { fov: 70, rot: { x: 0, y: 90, z: 0 } }, // edge-on midpoint; animate y -90->90
  'card-tilt': { fov: 65, rot: { x: 6, y: -10, z: -1 } },
  'idle-float': { fov: 60, rot: { x: 3, y: -5, z: 0 } }, // base pose; sampleAnimation adds drift
  keystone: { fov: 60, rot: { x: -12, y: 0, z: 0 } },
  floor: { fov: 60, rot: { x: 55, y: 0, z: 0 }, pos: { x: 0, y: 60, z: 0 } },
});
const EASINGS = {
  linear: (t) => t,
  smoothstep: (t) => t * t * (3 - 2 * t),
  easeInOut: (t) => (t < 0.5 ? 2 * t * t : 1 - ((-2 * t + 2) ** 2) / 2),
  easeOut: (t) => 1 - (1 - t) ** 3,
};

const clamp = (v, [lo, hi]) => Math.max(lo, Math.min(hi, v));
// null, '' and booleans turn into 0 or 1 under Number(); they are not numbers here.
const num = (v, fallback) => {
  const ok = typeof v === 'number' || (typeof v === 'string' && v.trim() !== '');
  return ok && Number.isFinite(Number(v)) ? Number(v) : fallback;
};
const has = (o, k) => Object.prototype.hasOwnProperty.call(o, k);
function wrapDeg(a) { const w = ((a + 180) % 360 + 360) % 360 - 180; return w === -180 ? 180 : w; }
const clone = (p) => JSON.parse(JSON.stringify(p));

/** Merge preset/partial params over defaults; clamp; return {params, adjustments}. */
function normalize(input) {
  const adjustments = [];
  let src = input == null ? {} : input;
  if (typeof src === 'string') {
    if (!has(PRESETS, src)) throw new Error(`unknown preset "${src}" (${Object.keys(PRESETS).join(', ')})`);
    src = PRESETS[src];
  }
  const p = clone(DEFAULTS);
  if (src.mode !== undefined) {
    if (!MODES.includes(src.mode)) throw new Error(`mode must be ${MODES.join('|')}`);
    p.mode = src.mode;
  }
  const take = (group, key, limit) => {
    const raw = group === null ? src[key] : (src[group] || {})[key];
    if (raw === undefined) return;
    const v = num(raw, NaN);
    if (!Number.isFinite(v)) { adjustments.push(`${group ? group + '.' : ''}${key}: non-numeric ignored`); return; }
    const c = clamp(v, limit);
    if (c !== v) adjustments.push(`${group ? group + '.' : ''}${key}: ${v} clamped to ${c}`);
    if (group === null) p[key] = c; else p[group][key] = c;
  };
  take(null, 'fov', LIMITS.fov);
  for (const a of ['x', 'y', 'z']) { take('rot', a, LIMITS.rot); take('pos', a, LIMITS.pos); take('scale', a, LIMITS.scale); }
  for (const a of ['x', 'y']) take('shear', a, LIMITS.shear);
  return { params: p, adjustments };
}

/** CSS perspective distance (px) for a fov at a reference height. */
function perspectivePx(fov, height = 720) {
  const h = Number.isFinite(height) && height > 0 ? height : 720; // never NaN into the DOM
  return (h / 2) / Math.tan((clamp(fov, LIMITS.fov) * Math.PI / 180) / 2);
}
const r3 = (v) => Math.round(v * 1000) / 1000;

/** GPU transform string. Orthographic omits perspective() = parallel lines. */
function toTransform(input, { height = 720 } = {}) {
  const { params: p } = normalize(input);
  const parts = [];
  if (p.mode === 'perspective') parts.push(`perspective(${r3(perspectivePx(p.fov, height))}px)`);
  parts.push(`translate3d(${r3(p.pos.x)}px, ${r3(p.pos.y)}px, ${r3(p.pos.z)}px)`);
  // CSS applies the last function first: X, then Y, then Z, as matrix4() does.
  parts.push(`rotateZ(${r3(p.rot.z)}deg) rotateY(${r3(p.rot.y)}deg) rotateX(${r3(p.rot.x)}deg)`);
  if (p.shear.x || p.shear.y) parts.push(`skew(${r3(p.shear.x)}deg, ${r3(p.shear.y)}deg)`);
  parts.push(`scale3d(${r3(p.scale.x)}, ${r3(p.scale.y)}, ${r3(p.scale.z)})`);
  return parts.join(' ');
}

/* ---- 4x4 matrix (row-major), Projection x T x R x Shear x Scale ----
 * Same contract the Qt/QMatrix4x4 spec consumes (FX-3D-ENGINE.md).
 * Shear factor = tan(deg); python effect3d.py shear is already a factor. */
const I4 = () => [1,0,0,0, 0,1,0,0, 0,0,1,0, 0,0,0,1];
function mul(a, b) {
  const o = new Array(16).fill(0);
  for (let r = 0; r < 4; r++) for (let c = 0; c < 4; c++)
    for (let k = 0; k < 4; k++) o[r * 4 + c] += a[r * 4 + k] * b[k * 4 + c];
  return o;
}
function matrix4(input, { height = 720 } = {}) {
  const { params: p } = normalize(input);
  const rad = (d) => d * Math.PI / 180;
  const proj = I4();
  if (p.mode === 'perspective') proj[14] = -1 / perspectivePx(p.fov, height); // w = 1 - z/d
  const t = I4(); t[3] = p.pos.x; t[7] = p.pos.y; t[11] = p.pos.z;
  const [cx, sx] = [Math.cos(rad(p.rot.x)), Math.sin(rad(p.rot.x))];
  const [cy, sy] = [Math.cos(rad(p.rot.y)), Math.sin(rad(p.rot.y))];
  const [cz, sz] = [Math.cos(rad(p.rot.z)), Math.sin(rad(p.rot.z))];
  const rx = [1,0,0,0, 0,cx,-sx,0, 0,sx,cx,0, 0,0,0,1];
  const ry = [cy,0,sy,0, 0,1,0,0, -sy,0,cy,0, 0,0,0,1];
  const rz = [cz,-sz,0,0, sz,cz,0,0, 0,0,1,0, 0,0,0,1];
  const sh = I4(); sh[1] = Math.tan(rad(p.shear.x)); sh[4] = Math.tan(rad(p.shear.y));
  const sc = I4(); sc[0] = p.scale.x; sc[5] = p.scale.y; sc[10] = p.scale.z;
  return mul(proj, mul(t, mul(rz, mul(ry, mul(rx, mul(sh, sc))))));
}

/** Shortest-path angle tween between presets/params. t 0..1, deterministic. */
function tween(a, b, t, easing = 'smoothstep') {
  if (!has(EASINGS, easing)) throw new Error(`easing ${Object.keys(EASINGS).join('|')}`);
  const A = normalize(a).params, B = normalize(b).params;
  if (A.mode !== B.mode) throw new Error('cannot tween across modes (perspective<->orthographic)');
  const e = EASINGS[easing](clamp(num(t, 0), [0, 1]));
  const lin = (u, v) => u + (v - u) * e;
  const ang = (u, v) => wrapDeg(u + wrapDeg(v - u) * e);
  return {
    mode: A.mode, fov: lin(A.fov, B.fov),
    rot: { x: ang(A.rot.x, B.rot.x), y: ang(A.rot.y, B.rot.y), z: ang(A.rot.z, B.rot.z) },
    pos: { x: lin(A.pos.x, B.pos.x), y: lin(A.pos.y, B.pos.y), z: lin(A.pos.z, B.pos.z) },
    scale: { x: lin(A.scale.x, B.scale.x), y: lin(A.scale.y, B.scale.y), z: lin(A.scale.z, B.scale.z) },
    shear: { x: lin(A.shear.x, B.shear.x), y: lin(A.shear.y, B.shear.y) },
  };
}

/** Deterministic animation poses; host passes elapsed ms (no wall clock inside). */
function sampleAnimation(name, tMs) {
  const t = Math.max(0, num(tMs, 0));
  if (name === 'idle-float') {
    const s = t / 1000;
    return { ...clone(normalize('idle-float').params),
      rot: { x: 3 + Math.sin(s * 0.9) * 2, y: -5 + Math.sin(s * 0.6) * 3, z: 0 },
      pos: { x: 0, y: Math.sin(s * 1.2) * 6, z: 0 } };
  }
  if (name === 'coin-flip') { // 900ms: flat -> edge-on -> flat, swap at the
    // edge so the panel never shows mirrored; settles flat and holds.
    const k = clamp(t / 900, [0, 1]);
    const y = k < 0.5 ? 90 * (2 * k) ** 2 : -90 * (2 - 2 * k) ** 2;
    const e = EASINGS.easeOut(k);
    return { ...clone(normalize('flat').params), fov: 70,
      rot: { x: 0, y: y + 0, z: 0 },
      scale: { x: 0.6 + 0.4 * e, y: 0.6 + 0.4 * e, z: 1 } };
  }
  throw new Error(`unknown animation "${name}" (idle-float, coin-flip)`);
}

function diagnostics(input) {
  const { params: p, adjustments } = normalize(input);
  const fixes = [...adjustments];
  const backface = ((Math.abs(wrapDeg(p.rot.x)) > 90) !== (Math.abs(wrapDeg(p.rot.y)) > 90))
    !== (Math.tan(p.shear.x * Math.PI / 180) * Math.tan(p.shear.y * Math.PI / 180) > 1);
  if (backface) fixes.push('backface: panel mirrored; keep |rot.x|,|rot.y| <= 90 or accept mirror');
  if (Math.abs(Math.abs(wrapDeg(p.rot.x)) - 90) < 2 || Math.abs(Math.abs(wrapDeg(p.rot.y)) - 90) < 2)
    fixes.push('edge-on: near 90deg collapse; expect a sliver (coin-flip midpoint only)');
  if (p.mode === 'perspective' && p.fov > 120) fixes.push('fov >120: extreme vanishing point; edges stretch');
  if (p.mode === 'orthographic' && p.pos.z !== 0) fixes.push('orthographic: pos.z has no visual depth (parallel projection)');
  if (Math.abs(p.shear.x) > 30 || Math.abs(p.shear.y) > 30) fixes.push('shear >30deg: text legibility drops fast');
  return { params: p, backface, fixes };
}

/* ---- DOM layer (browser / OBS browser source) ---- */
const registry = new Map(); // selector -> {el, params}
function resolveEl(target, doc) {
  if (target && typeof target === 'object' && target.style) return target;
  const d = doc || (typeof document !== 'undefined' ? document : null);
  if (!d) throw new Error('no document: pass an element or run in a browser/OBS source');
  const el = d.querySelector(target);
  if (!el) throw new Error(`target not found: ${target}`);
  return el;
}
function applyTo(el, input, opts = {}) {
  const { params, adjustments } = normalize(input);
  el.style.transform = toTransform(params, opts);
  el.style.transformOrigin = opts.origin || '50% 50%';
  el.style.willChange = 'transform';
  if (opts.backface) el.style.backfaceVisibility = opts.backface;
  return { params, adjustments, transform: el.style.transform };
}
function set(target, input, opts = {}) {
  const el = resolveEl(target, opts.document);
  const out = applyTo(el, input, opts);
  registry.set(typeof target === 'string' ? target : (el.id ? '#' + el.id : 'element'), { el, params: out.params });
  return out;
}
/** fx_3d.json shape: {targets:{'#show':'cockpit',...}} or {preset|params, target}. */
function fromConfig(config, opts = {}) {
  if (!config || typeof config !== 'object') throw new Error('config must be an object (fx_3d.json)');
  let wanted;
  if (config.targets) {
    wanted = Object.entries(config.targets).map(([sel, spec]) => [sel, spec && spec.preset ? spec.preset : spec]);
  } else {
    wanted = [[config.target || '#show', config.preset || config.params || {}]];
  }
  // Every target and pose is checked before the first one is applied, so a bad
  // entry leaves the whole scene as it was.
  for (const [sel, spec] of wanted) { resolveEl(sel, opts.document); normalize(spec); }
  const applied = {};
  for (const [sel, spec] of wanted) applied[sel] = set(sel, spec, opts).transform;
  return applied;
}
async function loadConfig(url = 'fx_3d.json', opts = {}) {
  const f = opts.fetch || (typeof fetch !== 'undefined' ? fetch : null);
  if (!f) throw new Error('no fetch available; pass opts.fetch or use fromConfig');
  const res = await f(url);
  if (!res.ok) throw new Error(`fx_3d.json load failed: HTTP ${res.status}`);
  return fromConfig(await res.json(), opts);
}
/** rAF driver; returns stop(). Host clock only — poses stay deterministic. */
function animate(target, name, opts = {}) {
  const el = resolveEl(target, opts.document);
  const raf = opts.raf || (typeof requestAnimationFrame !== 'undefined' ? requestAnimationFrame : null);
  if (!raf) throw new Error('no requestAnimationFrame; drive sampleAnimation() yourself');
  let start = null, stopped = false;
  const frame = (now) => {
    if (stopped) return;
    if (start === null) start = now;
    applyTo(el, sampleAnimation(name, now - start), opts);
    if (name === 'coin-flip' && now - start >= 900) { stopped = true; return; }
    raf(frame);
  };
  raf(frame);
  return () => { stopped = true; };
}

/* ---- Preset controller (pure descriptor + DOM mount) ---- */
const CONTROLS = Object.freeze([
  { key: 'rot.x', label: 'Rotate X', min: -180, max: 180, step: 0.5 },
  { key: 'rot.y', label: 'Rotate Y', min: -180, max: 180, step: 0.5 },
  { key: 'rot.z', label: 'Rotate Z', min: -180, max: 180, step: 0.5 },
  { key: 'fov', label: 'Field of view', min: 1, max: 179, step: 1 },
  { key: 'shear.x', label: 'Shear X', min: -60, max: 60, step: 0.5 },
  { key: 'shear.y', label: 'Shear Y', min: -60, max: 60, step: 0.5 },
  { key: 'pos.x', label: 'Position X', min: -400, max: 400, step: 1 },
  { key: 'pos.y', label: 'Position Y', min: -400, max: 400, step: 1 },
  { key: 'pos.z', label: 'Position Z', min: -400, max: 400, step: 1 },
  { key: 'scale.x', label: 'Scale X', min: 0, max: 2, step: 0.01 },
  { key: 'scale.y', label: 'Scale Y', min: 0, max: 2, step: 0.01 },
]);
function getPath(p, key) { return key.split('.').reduce((o, k) => o[k], p); }
function paramsFromControls(values, base = {}) {
  const p = clone(normalize(base).params);
  for (const c of CONTROLS) {
    if (values[c.key] === undefined) continue;
    const parts = c.key.split('.');
    let o = p; for (const k of parts.slice(0, -1)) o = o[k];
    o[parts.at(-1)] = num(values[c.key], getPath(p, c.key));
  }
  if (values.mode) p.mode = values.mode;
  return normalize(p).params;
}
function controlsFromParams(input) {
  const p = normalize(input).params;
  const values = { mode: p.mode };
  for (const c of CONTROLS) values[c.key] = getPath(p, c.key);
  return values;
}
/** Mount preset buttons + sliders into root; onChange(params, transform). */
function mountController(root, { target = '#show', onChange = () => {}, document: doc } = {}) {
  const d = doc || (typeof document !== 'undefined' ? document : null);
  if (!d || !root) throw new Error('mountController needs a DOM root');
  resolveEl(target, d); // a missing target adds no controls to root
  let current = normalize('flat').params;
  const emit = () => { const out = set(target, current, { document: d }); onChange(out.params, out.transform); };
  const bar = d.createElement('div'); bar.className = 'fx3d-presets';
  for (const name of Object.keys(PRESETS)) {
    const b = d.createElement('button'); b.type = 'button'; b.textContent = name; b.dataset.preset = name;
    b.addEventListener('click', () => { current = normalize(name).params; sync(); emit(); });
    bar.appendChild(b);
  }
  root.appendChild(bar);
  const inputs = {};
  for (const c of CONTROLS) {
    const row = d.createElement('label'); row.className = 'fx3d-row';
    const span = d.createElement('span'); span.textContent = c.label;
    const input = d.createElement('input');
    input.type = 'range'; input.min = c.min; input.max = c.max; input.step = c.step; input.dataset.key = c.key;
    input.addEventListener('input', () => {
      const values = controlsFromParams(current); values[c.key] = input.value;
      current = paramsFromControls(values, current); emit();
    });
    inputs[c.key] = input; row.appendChild(span); row.appendChild(input); root.appendChild(row);
  }
  function sync() {
    const values = controlsFromParams(current);
    for (const c of CONTROLS) inputs[c.key].value = values[c.key];
  }
  sync(); emit();
  const setParams = (p) => { current = normalize(p).params; sync(); emit(); };
  return { getParams: () => clone(current), setParams, setPreset: (n) => { current = normalize(n).params; sync(); emit(); } };
}

const NouGen3D = {
  MODES, DEFAULTS, PRESETS, EASINGS, TARGETS, CONTROLS,
  normalize, perspectivePx, toTransform, matrix4, tween, sampleAnimation,
  diagnostics, applyTo, set, fromConfig, loadConfig, animate,
  paramsFromControls, controlsFromParams, mountController,
  registry: () => [...registry.keys()],
};
if (typeof window !== 'undefined') window.NouGen3D = NouGen3D;
if (typeof module !== 'undefined' && module.exports) module.exports = { NouGen3D, ...NouGen3D };
