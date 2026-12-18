// Sequential, resumable CDP renderer (Windows/Linux). One page, __setProgress(t), CDP screenshots.
// Usage: node render.mjs [--vertical] [--stills] [--no-video]
// Env: CHROME_BIN = path to chrome / chrome-headless-shell (defaults to common Windows + Playwright locations)
import { spawn, spawnSync } from "node:child_process";
import { existsSync, mkdirSync, writeFileSync, readdirSync } from "node:fs";
import { dirname, join } from "node:path";
import { fileURLToPath, pathToFileURL } from "node:url";
import os from "node:os";

const here = dirname(fileURLToPath(import.meta.url));
const vertical = process.argv.includes("--vertical");
const stillsOnly = process.argv.includes("--stills");
const noVideo = process.argv.includes("--no-video");
const W = vertical ? 1080 : 1920, H = vertical ? 1920 : 1080;
const scene = vertical ? "scene_v.html" : "scene.html";
const outDir = join(here, vertical ? "out_cdp_v" : "out_cdp");
const FPS = 24, DURATION_S = 6, FRAMES = FPS * DURATION_S;
mkdirSync(join(outDir, "frames"), { recursive: true });
if (vertical && !existsSync(join(here, scene))) throw new Error("scene_v.html missing: run `python make_vertical.py` first");

function findChrome() {
  if (process.env.CHROME_BIN) return process.env.CHROME_BIN;
  const cands = [];
  const pw = join(os.homedir(), "AppData", "Local", "ms-playwright");
  if (existsSync(pw)) for (const d of readdirSync(pw).sort().reverse()) {
    if (d.startsWith("chromium-")) cands.push(join(pw, d, "chrome-win", "chrome.exe"));
    if (d.startsWith("chromium-")) cands.push(join(pw, d, "chrome-linux", "chrome"));
  }
  cands.push("C:\\Program Files\\Google\\Chrome\\Application\\chrome.exe",
             "C:\\Program Files (x86)\\Microsoft\\Edge\\Application\\msedge.exe");
  const hit = cands.find(existsSync);
  if (!hit) throw new Error("no Chrome found; set CHROME_BIN");
  return hit;
}

const PORT = 9333 + (vertical ? 1 : 0);
const profile = join(os.tmpdir(), `motionscene-chrome-${PORT}`);
const chrome = spawn(findChrome(), [
  "--headless=new", "--no-sandbox", "--disable-gpu", "--hide-scrollbars",
  `--window-size=${W},${H}`, "--force-device-scale-factor=1",
  `--remote-debugging-port=${PORT}`, `--user-data-dir=${profile}`, "about:blank",
], { stdio: "ignore" });

const sleep = ms => new Promise(r => setTimeout(r, ms));
async function wsUrl() {
  for (let i = 0; i < 60; i++) {
    try {
      const list = await (await fetch(`http://127.0.0.1:${PORT}/json/list`, { signal: AbortSignal.timeout(1000) })).json();
      const page = list.find(t => t.type === "page");
      if (page) return page.webSocketDebuggerUrl;
    } catch {}
    await sleep(500);
  }
  throw new Error("chrome debugging endpoint never came up");
}

let ws;
function shutdown(code) { try { ws?.close(); } catch {} chrome.kill(); process.exit(code); }

try {
  ws = new WebSocket(await wsUrl());
  await new Promise((resolve, reject) => {
    const timer = setTimeout(() => reject(new Error("chrome WebSocket open timed out")), 5000);
    ws.addEventListener("open", () => { clearTimeout(timer); resolve(); }, { once: true });
    ws.addEventListener("error", () => {
      clearTimeout(timer); reject(new Error("chrome WebSocket failed to open"));
    }, { once: true });
  });
  let id = 0; const pending = new Map(); const jsErrors = [];
  ws.addEventListener("message", ev => {
    const m = JSON.parse(ev.data);
    if (m.id && pending.has(m.id)) { pending.get(m.id)(m); pending.delete(m.id); }
    if (m.method === "Runtime.exceptionThrown")
      jsErrors.push(m.params.exceptionDetails?.exception?.description || "exception");
    if (m.method === "Log.entryAdded" && m.params.entry.level === "error")
      jsErrors.push(m.params.entry.text);
  });
  const send = (method, params = {}) => new Promise(res => {
    const i = ++id; pending.set(i, res);
    ws.send(JSON.stringify({ id: i, method, params }));
  });
  const evaluate = async expr => {
    const r = await send("Runtime.evaluate", { expression: expr, awaitPromise: true, returnByValue: true });
    if (r.result?.exceptionDetails) throw new Error(JSON.stringify(r.result.exceptionDetails));
    return r.result?.result?.value;
  };
  await send("Page.enable"); await send("Runtime.enable"); await send("Log.enable");
  await send("Emulation.setDeviceMetricsOverride", { width: W, height: H, deviceScaleFactor: 1, mobile: false });
  await send("Page.navigate", { url: pathToFileURL(join(here, scene)).href + "?clean&t=0" });
  for (let i = 0; i < 40 && !(await evaluate("window.__ready===true")); i++) await sleep(250);
  const fonts = await evaluate("window.__fontsReady()");
  console.log("fonts:", JSON.stringify(fonts));
  if (!fonts.display || !fonts.secondary || !fonts.mono) throw new Error("intended font families did not load");

  async function shot(t, path) {
    for (let attempt = 1; attempt <= 3; attempt++) {
      try {
        await evaluate(`window.__setProgress(${t})`);
        await evaluate("document.fonts.ready.then(()=>true)");
        await sleep(60);
        const r = await send("Page.captureScreenshot", { format: "png", captureBeyondViewport: false });
        const data = r.result?.data;
        if (!data) throw new Error("empty screenshot");
        writeFileSync(path, Buffer.from(data, "base64"));
        return;
      } catch (e) { if (attempt === 3) throw e; await sleep(800); }
    }
  }
  for (const t of [0.35, 0.65, 0.9]) {
    const p = join(outDir, `still-t${t}.png`); await shot(t, p); console.log("still", p);
  }
  if (!stillsOnly) {
    let done = 0, skipped = 0;
    for (let f = 0; f < FRAMES; f++) {
      const p = join(outDir, "frames", `frame-${String(f).padStart(4, "0")}.png`);
      if (existsSync(p)) { skipped++; continue; }
      await shot(f / (FRAMES - 1), p); done++;
      if (f % 24 === 0) console.log(`frame ${f}/${FRAMES}`);
    }
    console.log(`frames rendered ${done}, skipped existing ${skipped}, total ${FRAMES}`);
    if (!noVideo) {
      const mp4 = join(outDir, "scene.mp4");
      const r = spawnSync("ffmpeg", ["-y", "-loglevel", "error", "-framerate", String(FPS),
        "-i", join(outDir, "frames", "frame-%04d.png"), "-c:v", "libx264", "-pix_fmt", "yuv420p",
        "-crf", "16", "-movflags", "+faststart", mp4], { stdio: "inherit" });
      if (r.status !== 0) throw new Error("ffmpeg failed");
      console.log("wrote", mp4);
    }
  }
  console.log("JS errors:", jsErrors.length ? jsErrors : "none");
  shutdown(jsErrors.length ? 1 : 0);
} catch (e) { console.error(e.message); shutdown(1); }
