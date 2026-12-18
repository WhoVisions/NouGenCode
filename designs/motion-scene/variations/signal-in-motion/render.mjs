// Resumable sequential headless renderer. One page, deterministic __setProgress(t).
// Adopted 2026-12-14 from Dave reference-render.py (Playwright lane, kept as
// reference, not runnable here: no ~/.cache/ms-playwright, no playwright module).
// Working lane stays Remotion chrome-headless-shell via CDP. Add and amend.
// Usage: node render.mjs [--stills-only] [--force] [--out name.mp4] [--fps 24] [--scene index.html]
import { spawn, execFileSync } from "node:child_process";
import { createHash } from "node:crypto";
import { copyFileSync, existsSync, mkdirSync, readFileSync, writeFileSync, statSync } from "node:fs";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";

const ROOT = dirname(fileURLToPath(import.meta.url));
const CHROME_CANDIDATES = [process.env.CHROME, "/home/hatch/workspace/nougen-news/remotion/node_modules/.remotion/chrome-headless-shell/158.0.8127.2-remotion-v3/linux64/chrome-headless-shell-linux64/chrome-headless-shell"].filter(Boolean);
const CHROME = CHROME_CANDIDATES.find(p => existsSync(p)) || process.env.CHROME || "google-chrome";
const PORT = Number(process.env.RENDER_PORT || 9333);
const argv = process.argv.slice(2);
const argVal = (name, dflt) => { const i = argv.indexOf(name); return i >= 0 && argv[i + 1] ? argv[i + 1] : dflt; };
const force = argv.includes("--force");
const stillsOnly = argv.includes("--stills-only");
const outName = argVal("--out", "universal-scene.mp4");
const sceneName = argVal("--scene", "index.html");
const fpsArg = argVal("--fps", null);
mkdirSync(join(ROOT, "stills"), { recursive: true });
mkdirSync(join(ROOT, "frames"), { recursive: true });

const sleep = ms => new Promise(r => setTimeout(r, ms));
const md5 = path => createHash("md5").update(readFileSync(path)).digest("hex");
async function retry(fn, label, tries = 3) {
  let last;
  for (let i = 0; i < tries; i++) {
    try { return await fn(); } catch (e) { last = e; console.log(`retry ${label} ${i + 1}: ${e.message}`); await sleep(800 * (i + 1)); }
  }
  throw last;
}

const chrome = spawn(CHROME, [
  "--headless=new", "--disable-gpu", "--no-sandbox", "--hide-scrollbars",
  "--force-color-profile=srgb", "--disable-dev-shm-usage",
  `--remote-debugging-port=${PORT}`, "--window-size=1920,1080",
  `--user-data-dir=${join(ROOT, ".chrome-profile")}`, "about:blank"
], { stdio: "ignore" });

const result = { stills: [], fonts: {}, determinism: null, js_errors: [] };
try {
  const targets = await retry(async () => {
    const r = await fetch(`http://127.0.0.1:${PORT}/json/list`);
    if (!r.ok) throw new Error("cdp list " + r.status);
    const j = await r.json();
    if (!j.length) throw new Error("no targets");
    return j;
  }, "cdp-connect", 20);
  const ws = new WebSocket(targets[0].webSocketDebuggerUrl);
  await new Promise((res, rej) => { ws.onopen = res; ws.onerror = rej; });
  let id = 0; const pending = new Map(); const jsErrors = result.js_errors;
  ws.onmessage = ev => {
    const m = JSON.parse(ev.data);
    if (m.id && pending.has(m.id)) { pending.get(m.id)(m); pending.delete(m.id); }
    if (m.method === "Runtime.exceptionThrown") jsErrors.push(m.params.exceptionDetails.text);
    if (m.method === "Runtime.consoleAPICalled" && m.params.type === "error")
      jsErrors.push(m.params.args.map(a => a.value || a.description || "").join(" "));
    if (m.method === "Log.entryAdded" && m.params.entry.level === "error")
      jsErrors.push(m.params.entry.text);
  };
  const send = (method, params = {}) => new Promise(res => {
    const mid = ++id; pending.set(mid, res);
    ws.send(JSON.stringify({ id: mid, method, params }));
  });
  const evaluate = async expr => {
    const r = await send("Runtime.evaluate", { expression: expr, awaitPromise: true, returnByValue: true, timeout: 30000 });
    if (r.result?.exceptionDetails) throw new Error(r.result.exceptionDetails.text);
    return r.result?.result?.value;
  };
  await send("Page.enable"); await send("Runtime.enable"); await send("Log.enable");
  await send("Emulation.setDeviceMetricsOverride", { width: 1920, height: 1080, deviceScaleFactor: 1, mobile: false });
  await send("Page.navigate", { url: "file://" + join(ROOT, sceneName) + "?clean&t=0" });
  await sleep(1200);
  await evaluate("document.fonts.ready.then(() => true)");
  // Reference compatibility: Dave renderer reads window.__config, scene exposes __CONFIG.
  const config = await evaluate("window.__config || window.__CONFIG");
  if (!config) throw new Error("no window.__config or window.__CONFIG");
  const fps = fpsArg ? Number(fpsArg) : (config.fps || 24);
  // Font check per role, reference style, plus scene __fontsReady when present.
  if (await evaluate("typeof window.__fontsReady === 'function'"))
    await retry(() => evaluate("window.__fontsReady()"), "fonts");
  for (const role of Object.keys(config.fonts || {})) {
    const fam = config.fonts[role];
    const loaded = await evaluate(`document.fonts.check('700 40px "${fam}"')`);
    result.fonts[role] = { family: fam, loaded: Boolean(loaded) };
  }
  console.log("fonts:", JSON.stringify(result.fonts));
  if (!Object.values(result.fonts).every(v => v.loaded)) throw new Error("font verification failed");
  const totalFrames = Math.round(config.durationMs / 1000 * fps);
  console.log(`config durationMs=${config.durationMs} fps=${fps} frames=${totalFrames}`);

  // Always capture, retry 3, fonts ready and double rAF before every screenshot.
  async function capture(t, path) {
    await retry(async () => {
      await evaluate("document.fonts.ready.then(() => true)");
      await evaluate(`window.__setProgress(${t})`);
      await evaluate("new Promise(r => requestAnimationFrame(() => requestAnimationFrame(r)))");
      await sleep(120);
      const r = await send("Page.captureScreenshot", { format: "png", captureBeyondViewport: false });
      const data = r.result?.data;
      if (!data) throw new Error("empty screenshot");
      writeFileSync(path, Buffer.from(data, "base64"));
    }, "shot " + path, 3);
    console.log("wrote", path);
  }
  // Resumable: skip existing frames unless --force.
  async function shot(t, path) {
    if (!force && existsSync(path) && statSync(path).size > 10000) { console.log("skip", path); return; }
    await capture(t, path);
  }
  for (const t of [0.35, 0.65, 0.9]) {
    // Reference still naming still-t35.png, legacy still-t0.35.png kept as copy.
    const p = join(ROOT, "stills", `still-t${String(Math.round(t * 100)).padStart(2, "0")}.png`);
    const legacy = join(ROOT, "stills", `still-t${t}.png`);
    await shot(t, p);
    if (existsSync(p)) copyFileSync(p, legacy);
    result.stills.push({ t, path: p, legacy_path: legacy, ok: existsSync(p), md5: existsSync(p) ? md5(p) : null });
    console.log("still", t, existsSync(p) ? "ok" : "FAILED");
  }
  // Determinism: same t twice, with an away shot between, must hash identically.
  const det = join(ROOT, "frames", "determinism-check.png");
  await capture(0.65, det);
  const hash1 = md5(det);
  await capture(0.2, join(ROOT, "frames", "determinism-away.png"));
  await capture(0.65, det);
  const hash2 = md5(det);
  result.determinism = { t: 0.65, hash1, hash2, match: hash1 === hash2 };
  console.log(`determinism t=0.65: ${hash1} vs ${hash2} -> ${hash1 === hash2 ? "MATCH" : "MISMATCH"}`);

  if (!stillsOnly) {
    for (let f = 0; f < totalFrames; f++) {
      const t = totalFrames === 1 ? 0 : f / (totalFrames - 1);
      await shot(t, join(ROOT, "frames", `frame-${String(f).padStart(4, "0")}.png`));
      if (f % 24 === 0) console.log(`frame ${f}/${totalFrames}`);
    }
    const out = join(ROOT, outName);
    execFileSync("ffmpeg", ["-y", "-framerate", String(fps),
      "-i", join(ROOT, "frames", "frame-%04d.png"),
      "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "17",
      "-preset", "medium", "-movflags", "+faststart", out], { stdio: "inherit" });
    result.video = { path: out, frames: totalFrames, fps, md5: md5(out) };
    console.log("video:", JSON.stringify(result.video));
  }
  ws.close();
} finally {
  chrome.kill("SIGTERM");
  writeFileSync(join(ROOT, "render-report.json"), JSON.stringify(result, null, 1));
  console.log("JS errors:", result.js_errors.length, result.js_errors.slice(0, 5));
}
if (result.js_errors.length || (result.determinism && !result.determinism.match)) process.exitCode = 2;
