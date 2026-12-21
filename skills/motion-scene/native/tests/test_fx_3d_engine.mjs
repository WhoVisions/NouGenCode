// Run: node --test skills/motion-scene/native/tests/test_fx_3d_engine.mjs
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { createRequire } from 'node:module';
const { NouGen3D: F } = createRequire(import.meta.url)('../fx-3d-engine.js');

test('presets named in lane spec exist', () => {
  for (const n of ['flat', 'cockpit', 'isometric', 'coin-flip', 'card-tilt', 'idle-float'])
    assert.ok(n in F.PRESETS, n);
});
test('isometric = orthographic rotX 35.26 rotY ±45', () => {
  const iso = F.normalize('isometric').params;
  assert.equal(iso.mode, 'orthographic'); assert.equal(iso.rot.x, 35.26); assert.equal(iso.rot.y, 45);
  assert.equal(F.normalize('isometric-left').params.rot.y, -45);
});
test('flat is identity transform (perspective only)', () => {
  assert.match(F.toTransform('flat'), /^perspective\([\d.]+px\) translate3d\(0px, 0px, 0px\) rotateX\(0deg\)/);
});
test('orthographic omits perspective() — parallel lines', () => {
  assert.ok(!F.toTransform('isometric').includes('perspective('));
  assert.ok(F.toTransform('cockpit').includes('perspective('));
});
test('transform order Projection>T>R>Shear>Scale, GPU only', () => {
  const s = F.toTransform({ rot: { x: 10, y: 20, z: 5 }, shear: { x: 4, y: -2 }, scale: { x: 1.2, y: 0.9, z: 1 }, pos: { x: 3, y: 4, z: 5 } });
  const idx = ['perspective(', 'translate3d(', 'rotateX(', 'skewX(', 'scale3d('].map((k) => s.indexOf(k));
  assert.deepEqual(idx, [...idx].sort((a, b) => a - b));
  assert.ok(!/blur|filter|mask/.test(s));
});
test('fov clamps 1..179 and reports adjustment', () => {
  const { params, adjustments } = F.normalize({ fov: 400 });
  assert.equal(params.fov, 179); assert.match(adjustments.join(), /fov: 400 clamped/);
  assert.equal(F.normalize({ fov: 0 }).params.fov, 1);
});
test('rot clamps donor -180..180, shear -60..60, scale >=0', () => {
  const p = F.normalize({ rot: { y: 999 }, shear: { x: -999 }, scale: { x: -1 } }).params;
  assert.equal(p.rot.y, 180); assert.equal(p.shear.x, -60); assert.equal(p.scale.x, 0);
});
test('non-numeric ignored, bad mode/preset throw', () => {
  assert.equal(F.normalize({ fov: 'wide' }).params.fov, 60);
  assert.throws(() => F.normalize({ mode: 'fisheye' }), /mode/);
  assert.throws(() => F.normalize('nope'), /unknown preset/);
});
test('perspectivePx: wider fov = closer vanishing point', () => {
  assert.ok(F.perspectivePx(120) < F.perspectivePx(60));
  assert.ok(Math.abs(F.perspectivePx(90, 720) - 360) < 1e-9);
});
test('matrix4 identity for flat orthographic', () => {
  assert.deepEqual(F.matrix4({ mode: 'orthographic' }),
    [1,0,0,0, 0,1,0,0, 0,0,1,0, 0,0,0,1]);
});
test('matrix4 perspective sets w row; ortho does not', () => {
  assert.ok(F.matrix4('flat')[14] < 0);
  assert.equal(F.matrix4('isometric')[14], 0);
});
test('matrix4 scale/shear land in right cells', () => {
  const m = F.matrix4({ mode: 'orthographic', scale: { x: 2, y: 3, z: 1 }, shear: { x: 45, y: 0 } });
  assert.equal(m[5], 3); assert.ok(Math.abs(m[1] - 3) < 1e-9); // tan45 * scaleY
});
test('tween midpoint + shortest path across ±180 seam', () => {
  assert.equal(F.tween('flat', { rot: { y: 90 } }, 0.5, 'linear').rot.y, 45);
  const seam = F.tween({ rot: { z: 170 } }, { rot: { z: -170 } }, 0.5, 'linear');
  assert.equal(Math.abs(seam.rot.z), 180);
});
test('tween across modes throws', () => {
  assert.throws(() => F.tween('flat', 'isometric', 0.5), /across modes/);
});
test('idle-float deterministic, drifts with t', () => {
  assert.deepEqual(F.sampleAnimation('idle-float', 1000), F.sampleAnimation('idle-float', 1000));
  assert.notDeepEqual(F.sampleAnimation('idle-float', 0).rot, F.sampleAnimation('idle-float', 1000).rot);
});
test('coin-flip settles flat at 900ms, edge-on near midpoint', () => {
  const end = F.sampleAnimation('coin-flip', 900);
  assert.equal(end.rot.y, 0); assert.equal(end.scale.x, 1);
  assert.ok(Math.abs(Math.abs(F.sampleAnimation('coin-flip', 450).rot.y) - 90) < 25);
  assert.throws(() => F.sampleAnimation('spin', 0), /unknown animation/);
});
test('diagnostics: backface, edge-on, ortho pos.z, clean flat', () => {
  assert.equal(F.diagnostics({ rot: { y: 135 } }).backface, true);
  assert.match(F.diagnostics('coin-flip').fixes.join(), /edge-on/);
  assert.match(F.diagnostics({ mode: 'orthographic', pos: { z: 50 } }).fixes.join(), /pos\.z/);
  assert.deepEqual(F.diagnostics('flat').fixes, []);
});
test('set/fromConfig apply to fake DOM targets #show #term #chat #lower', () => {
  const els = {}; for (const s of F.TARGETS) els[s] = { id: s.slice(1), style: {} };
  const doc = { querySelector: (s) => els[s] || null };
  const applied = F.fromConfig({ targets: { '#show': 'cockpit', '#term': 'isometric', '#chat': { preset: 'card-tilt' }, '#lower': 'flat' } }, { document: doc });
  assert.deepEqual(Object.keys(applied), F.TARGETS);
  assert.match(els['#show'].style.transform, /rotateY\(-14deg\)/);
  assert.equal(els['#term'].style.willChange, 'transform');
  assert.throws(() => F.set('#missing', 'flat', { document: doc }), /not found/);
});
test('fromConfig single-target shape + bad config throws', () => {
  const el = { id: 'show', style: {} };
  const doc = { querySelector: () => el };
  F.fromConfig({ preset: 'cockpit' }, { document: doc });
  assert.match(el.style.transform, /perspective/);
  assert.throws(() => F.fromConfig(null), /config/);
});
test('loadConfig fetches fx_3d.json via injected fetch', async () => {
  const el = { id: 'show', style: {} };
  const doc = { querySelector: () => el };
  const fetch = async (url) => ({ ok: true, status: 200, json: async () => ({ targets: { '#show': 'card-tilt' } }) });
  await F.loadConfig('fx_3d.json', { document: doc, fetch });
  assert.match(el.style.transform, /rotateZ\(-1deg\)/);
  await assert.rejects(() => F.loadConfig('x', { fetch: async () => ({ ok: false, status: 404 }) }), /404/);
});
test('controls round-trip params', () => {
  const values = F.controlsFromParams('cockpit');
  assert.equal(values['rot.y'], -14); assert.equal(values.mode, 'perspective');
  const p = F.paramsFromControls({ ...values, 'rot.y': '30', mode: 'orthographic' });
  assert.equal(p.rot.y, 30); assert.equal(p.mode, 'orthographic');
  assert.ok(F.CONTROLS.length >= 10);
});
test('mountController builds preset buttons + sliders (fake DOM)', () => {
  const mk = () => ({ children: [], style: {}, dataset: {}, listeners: {},
    appendChild(c) { this.children.push(c); },
    addEventListener(ev, fn) { this.listeners[ev] = fn; } });
  const doc = { createElement: mk, querySelector: () => target };
  const target = mk(); target.id = 'show';
  const root = mk();
  let last = null;
  const ctl = F.mountController(root, { target: '#show', document: doc, onChange: (p, t) => { last = t; } });
  assert.equal(root.children[0].children.length, Object.keys(F.PRESETS).length);
  assert.equal(root.children.length, 1 + F.CONTROLS.length);
  ctl.setPreset('isometric');
  assert.equal(ctl.getParams().mode, 'orthographic');
  assert.ok(!last.includes('perspective('));
});
test('animate drives sampleAnimation via injected rAF, coin-flip stops', () => {
  const el = { id: 'show', style: {} };
  const doc = { querySelector: () => el };
  const queue = []; const raf = (fn) => queue.push(fn);
  F.animate('#show', 'coin-flip', { document: doc, raf });
  let now = 0;
  while (queue.length && now < 5000) { const fn = queue.shift(); fn(now); now += 100; }
  assert.match(el.style.transform, /rotateY\(0deg\)/);
});
