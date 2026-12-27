// Run: node --test skills/motion-scene/native/tests/test_fx_3d_engine.mjs
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { createRequire } from 'node:module';
import { fileURLToPath } from 'node:url';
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
  assert.match(F.toTransform('flat'), /^perspective\([\d.]+px\) translate3d\(0px, 0px, 0px\) rotateZ\(0deg\) rotateY\(0deg\) rotateX\(0deg\)/);
});
test('orthographic omits perspective() — parallel lines', () => {
  assert.ok(!F.toTransform('isometric').includes('perspective('));
  assert.ok(F.toTransform('cockpit').includes('perspective('));
});
test('transform order Projection>T>R>Shear>Scale, GPU only', () => {
  const s = F.toTransform({ rot: { x: 10, y: 20, z: 5 }, shear: { x: 4, y: -2 }, scale: { x: 1.2, y: 0.9, z: 1 }, pos: { x: 3, y: 4, z: 5 } });
  const idx = ['perspective(', 'translate3d(', 'rotateZ(', 'rotateY(', 'rotateX(', 'skew(', 'scale3d('].map((k) => s.indexOf(k));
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

// What a browser does with the string: multiply the functions left to right.
function cssMatrix(css) {
  const I = () => [1,0,0,0, 0,1,0,0, 0,0,1,0, 0,0,0,1];
  const mul = (a, b) => I().map((_, i) => [0, 1, 2, 3].reduce((s, k) => s + a[(i >> 2) * 4 + k] * b[k * 4 + (i % 4)], 0));
  const rot = (i, j) => ([d]) => { const m = I(), r = d * Math.PI / 180;
    m[i * 5] = m[j * 5] = Math.cos(r); m[i * 4 + j] = -Math.sin(r); m[j * 4 + i] = Math.sin(r); return m; };
  const put = (o) => Object.assign(I(), o), tan = (d) => Math.tan(d * Math.PI / 180);
  const fn = {
    perspective: ([d]) => put({ 14: -1 / d }), translate3d: ([x, y, z]) => put({ 3: x, 7: y, 11: z }),
    rotateX: rot(1, 2), rotateY: rot(2, 0), rotateZ: rot(0, 1),
    skew: ([x, y]) => put({ 1: tan(x), 4: tan(y) }), scale3d: ([x, y, z]) => put({ 0: x, 5: y, 10: z }),
  };
  return [...css.matchAll(/(\w+)\(([^)]*)\)/g)].reduce((m, [, f, a]) => mul(m, fn[f](a.split(',').map(parseFloat))), I());
}
const POSES = [
  { rot: { x: 30, y: 40, z: 50 } },
  { mode: 'orthographic', rot: { x: 35, y: 45, z: -20 }, shear: { x: 20, y: 30 }, scale: { x: 1.2, y: 0.7 } },
  { fov: 70, rot: { x: -30, y: 10, z: 120 }, shear: { x: -15, y: 25 }, pos: { z: -60 } },
  { rot: { x: 15, y: -20, z: 15 }, pos: { x: 100, y: -70, z: 120 } }, // CSS moves first, then divides by depth
];
test('the CSS string is the same transform as matrix4()', () => {
  for (const p of [...POSES, ...Object.keys(F.PRESETS)]) {
    const css = cssMatrix(F.toTransform(p)), m = F.matrix4(p);
    css.forEach((v, i) => assert.ok(Math.abs(v - m[i]) < 1e-3, `${JSON.stringify(p)} cell ${i}: ${v} vs ${m[i]}`));
  }
});
test('the browser and Python cores put the corners in the same place', async (t) => {
  const { spawnSync } = await import('node:child_process');
  const [w, h] = [1280, 720];
  const tan = (d) => Math.tan((d || 0) * Math.PI / 180);
  const args = POSES.map((p) => ({ mode: p.mode || 'perspective', fov_deg: p.fov || 60,
    rotation_x: p.rot.x, rotation_y: p.rot.y, rotation_z: p.rot.z,
    position_x: p.pos?.x || 0, position_y: p.pos?.y || 0, position_z: p.pos?.z || 0,
    scale_x: (p.scale?.x ?? 1) * 100, scale_y: (p.scale?.y ?? 1) * 100, shear_x: tan(p.shear?.x), shear_y: tan(p.shear?.y) }));
  const code = 'import sys,json;sys.path.insert(0,sys.argv[1]);from effect3d import *;'
    + 'print(json.dumps([corners(Effect3D(**a),1280,720) for a in json.loads(sys.argv[2])]))';
  // fileURLToPath, not .pathname: on Windows .pathname is "/C:/...", which is not a path Python can use.
  const dir = fileURLToPath(new URL('..', import.meta.url));
  // NOUGEN_PYTHON names the interpreter (the pytest wrapper passes its own). With it set, a missing
  // interpreter fails the test. Without it, python3 then python is tried, and only then is this skipped.
  const named = process.env.NOUGEN_PYTHON;
  let run = null;
  for (const exe of named ? [named] : ['python3', 'python']) {
    const tried = spawnSync(exe, ['-B', '-c', code, dir, JSON.stringify(args)], { encoding: 'utf8' });
    if (!tried.error) { run = tried; break; }
  }
  if (!run) {
    assert.ok(!named, `NOUGEN_PYTHON=${named} did not start`);
    return t.skip('needs python3 or python on PATH');
  }
  assert.equal(run.status, 0, run.stderr);
  JSON.parse(run.stdout).forEach((want, n) => {
    const m = F.matrix4(POSES[n], { height: h });
    [[-1, -1], [1, -1], [1, 1], [-1, 1]].forEach(([sx, sy], i) => {
      const [x, y] = [sx * w / 2, sy * h / 2], at = (r) => m[r * 4] * x + m[r * 4 + 1] * y + m[r * 4 + 3];
      assert.ok(Math.abs(w / 2 + at(0) / at(3) - want[i][0]) < 1e-6, `pose ${n} corner ${i}`);
      assert.ok(Math.abs(h / 2 + at(1) / at(3) - want[i][1]) < 1e-6, `pose ${n} corner ${i}`);
    });
  });
});
test('bad input never becomes a silent zero, a NaN or a built-in name', () => {
  for (const bad of [null, '', ' ', true, [], NaN]) {
    const { params, adjustments } = F.normalize({ scale: { x: bad } });
    assert.equal(params.scale.x, 1); assert.equal(adjustments.length, 1);
  }
  assert.equal(F.normalize({ rot: { x: '12' } }).params.rot.x, 12);
  for (const name of ['toString', 'constructor', '__proto__']) {
    assert.throws(() => F.normalize(name), /unknown preset/); assert.throws(() => F.tween('flat', 'floor', 0.5, name), /easing/);
  }
  for (const height of [NaN, 0, -5]) assert.ok(!/NaN|-|Infinity/.test(F.toTransform('flat', { height })));
});
test('backface: turned over twice faces front again', () => {
  const back = (x, y, shear = {}) => F.diagnostics({ rot: { x, y }, shear }).backface;
  assert.deepEqual([back(0, 120), back(120, 0), back(180, 180), back(0, 0, { x: 50, y: 50 })], [true, true, false, true]);
});
test('controller: a mode change survives the next slider move', () => {
  const made = [];
  const el = () => { const e = { style: {}, dataset: {}, on: {}, appendChild() {}, addEventListener(k, f) { this.on[k] = f; } }; made.push(e); return e; };
  const show = el(), doc = { createElement: el, querySelector: () => show };
  const ctl = F.mountController(el(), { document: doc });
  ctl.setParams({ ...ctl.getParams(), mode: 'orthographic' });
  const slider = made.find((e) => e.dataset.key && e.on.input); slider.value = slider.max; slider.on.input();
  assert.equal(ctl.getParams().mode, 'orthographic'); assert.ok(!show.style.transform.includes('perspective('));
});
test('fromConfig: a bad later entry changes no earlier target', () => {
  const show = { style: {} };
  const doc = { querySelector: (s) => (s === '#show' ? show : null) };
  for (const bad of [{ '#missing': 'flat' }, { '#show ': 'no-such-preset' }]) {
    assert.throws(() => F.fromConfig({ targets: { '#show': 'cockpit', ...bad } }, { document: doc }));
    assert.deepEqual(show.style, {});
  }
  assert.ok(F.fromConfig({ targets: { '#show': 'cockpit' } }, { document: doc })['#show']);
});
test('controller: a missing target adds nothing to the root', () => {
  let added = 0;
  const el = () => ({ style: {}, dataset: {}, appendChild() { added++; }, addEventListener() {} });
  const doc = { createElement: el, querySelector: () => null };
  assert.throws(() => F.mountController(el(), { target: '#gone', document: doc }), /target not found/);
  assert.equal(added, 0);
});
