// Resumable sequential headless renderer. One page, deterministic __setProgress(t).
// Usage: node render.mjs [--stills-only] [--force]
import { spawn, execFileSync } from "node:child_process";
import { existsSync, mkdirSync, writeFileSync, statSync } from "node:fs";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";

const ROOT = dirname(fileURLToPath(import.meta.url));
const CHROME_CANDIDATES = [process.env.CHROME, "/home/hatch/workspace/nougen-news/remotion/node_modules/.remotion/chrome-headless-shell/158.0.8127.2-remotion-v3/linux64/chrome-headless-shell-linux64/chrome-headless-shell"].filter(Boolean);
const CHROME = CHROME_CANDIDATES.find(p => existsSync(p)) || process.env.CHROME || "google-chrome";
const PORT = 9341;
const force = process.argv.includes("--force");
const stillsOnly = process.argv.includes("--stills-only");
mkdirSync(join(ROOT, "stills"), { recursive: true });
mkdirSync(join(ROOT, "frames"), { recursive: true });

const sleep = ms => new Promise(r => setTimeout(r, ms));
async function retry(fn, label, tries = 3) {
  let last;
  for (let i = 0; i < tries; i++) {
    try { return await fn(); } catch (e) { last = e; console.log(`retry ${label} ${i + 1}: ${e.message}`); await sleep(800 * (i + 1)); }
  }
  throw last;
}

const chrome = spawn(CHROME, [
  "--headless=new", "--disable-gpu", "--no-sandbox", "--hide-scrollbars",
  `--remote-debugging-port=${PORT}`, "--window-size=1920,1080",
  `--user-data-dir=${join(ROOT, ".chrome-profile")}`, "about:blank"
], { stdio: "ignore" });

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
  let id = 0; const pending = new Map(); const jsErrors = [];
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
  await send("Page.navigate", { url: "file://" + join(ROOT, "index.html") + "?clean" });
  await sleep(1200);
  const fonts = await retry(() => evaluate("window.__fontsReady()"), "fonts");
  console.log("fonts loaded:", JSON.stringify(fonts));
  if (!Object.values(fonts).every(Boolean)) throw new Error("font verification failed");
  const config = await evaluate("window.__CONFIG");
  const totalFrames = Math.round(config.durationMs / 1000 * config.fps);
  console.log(`config durationMs=${config.durationMs} fps=${config.fps} frames=${totalFrames}`);

  async function shot(t, path) {
    if (!force && existsSync(path) && statSync(path).size > 10000) { console.log("skip", path); return; }
    await retry(async () => {
      await evaluate(`window.__setProgress(${t})`);
      await sleep(60);
      const r = await send("Page.captureScreenshot", { format: "png", captureBeyondViewport: false });
      const data = r.result?.data;
      if (!data) throw new Error("empty screenshot");
      writeFileSync(path, Buffer.from(data, "base64"));
    }, "shot " + path);
    console.log("wrote", path);
  }
  for (const t of [0.35, 0.65, 0.9]) await shot(t, join(ROOT, "stills", `still-t${t}.png`));
  if (!stillsOnly) {
    for (let f = 0; f < totalFrames; f++) {
      const t = totalFrames === 1 ? 0 : f / (totalFrames - 1);
      await shot(t, join(ROOT, "frames", `frame-${String(f).padStart(4, "0")}.png`));
    }
    execFileSync("ffmpeg", ["-y", "-framerate", String(config.fps),
      "-i", join(ROOT, "frames", "frame-%04d.png"),
      "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "18", "-preset", "medium",
      "-movflags", "+faststart", join(ROOT, "fashion-white-gold.mp4")], { stdio: "inherit" });
  }
  console.log("JS errors:", jsErrors.length, jsErrors);
  if (jsErrors.length) process.exitCode = 2;
  ws.close();
} finally {
  chrome.kill("SIGTERM");
}
