#!/usr/bin/env python3
"""Sequential headless renderer for scene.html.

One page at a time. Stills at t=0.35/0.65/0.9, then a 24fps frame
sequence via window.__setProgress(t), assembled to H.264 yuv420p MP4.
Resumable: existing frames are skipped. Retries on failure.
Waits for fonts and verifies the intended families loaded before
every screenshot. Reports JS errors; zero is the bar.

Usage:
  .venv/bin/python render.py [--stills-only] [--out demo.mp4] [--fps 24]
"""
import argparse, hashlib, json, subprocess, sys, time
from pathlib import Path

HERE = Path(__file__).resolve().parent
CHROME = Path.home() / ".cache/ms-playwright/chromium-1255/chrome-linux64/chrome"

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--stills-only", action="store_true")
    ap.add_argument("--out", default="demo.mp4")
    ap.add_argument("--fps", type=int, default=24)
    ap.add_argument("--scene", default="scene.html")
    args = ap.parse_args()

    from playwright.sync_api import sync_playwright

    scene_url = (HERE / args.scene).as_uri() + "?clean&t=0"
    frames_dir = HERE / "frames"; frames_dir.mkdir(exist_ok=True)
    js_errors, font_report = [], {}

    with sync_playwright() as pw:
        browser = pw.chromium.launch(
            executable_path=str(CHROME) if CHROME.exists() else None,
            args=["--no-sandbox", "--disable-dev-shm-usage", "--force-color-profile=srgb",
                      "--disable-gpu", "--disable-software-rasterizer", "--run-all-compositor-stages-before-draw"])
        page = browser.new_page(viewport={"width": 1920, "height": 1080},
                                device_scale_factor=1)
        page.on("pageerror", lambda e: js_errors.append(str(e)))
        page.on("console", lambda m: js_errors.append(m.text) if m.type == "error" else None)
        page.goto(scene_url, wait_until="load", timeout=60000)

        # wait for fonts, verify intended families actually loaded
        page.evaluate("() => document.fonts.ready.then(() => true)")
        cfg = page.evaluate("() => window.__config")
        for role in ("display", "secondary", "mono"):
            fam = cfg["fonts"][role]
            ok = page.evaluate(
                f"() => document.fonts.check('700 40px \"{fam}\"')")
            font_report[role] = {"family": fam, "loaded": bool(ok)}
        print("fonts:", json.dumps(font_report))
        if not all(v["loaded"] for v in font_report.values()):
            print("WARNING: a CONFIG font family did not load", file=sys.stderr)

        def shoot(t, path):
            for attempt in range(3):
                try:
                    page.evaluate("() => document.fonts.ready.then(() => true)")
                    page.evaluate(f"() => window.__setProgress({t!r})")
                    page.evaluate("() => new Promise(r => requestAnimationFrame(() => requestAnimationFrame(r)))")
                    page.wait_for_timeout(120)
                    page.screenshot(path=str(path), timeout=60000)
                    return True
                except Exception as e:  # retry on failure
                    print(f"retry {attempt+1} t={t}: {e}", file=sys.stderr)
                    time.sleep(1.5 * (attempt + 1))
            return False

        # stills, mid-motion
        stills = []
        for t in (0.35, 0.65, 0.9):
            p = HERE / f"still-t{int(t*100):02d}.png"
            ok = shoot(t, p)
            stills.append({"t": t, "path": str(p), "ok": ok,
                           "md5": hashlib.md5(p.read_bytes()).hexdigest() if p.exists() else None})
            print("still", t, "ok" if ok else "FAILED")

        # determinism: same t twice must hash identically
        det = HERE / "frames" / "determinism-check.png"
        shoot(0.65, det)
        h1 = hashlib.md5(det.read_bytes()).hexdigest()
        shoot(0.2, HERE / "frames" / "determinism-away.png")
        shoot(0.65, det)
        h2 = hashlib.md5(det.read_bytes()).hexdigest()
        print(f"determinism t=0.65: {h1} vs {h2} -> {'MATCH' if h1 == h2 else 'MISMATCH'}")

        result = {"stills": stills, "fonts": font_report,
                  "determinism": {"t": 0.65, "hash1": h1, "hash2": h2, "match": h1 == h2}}

        if not args.stills_only:
            duration = cfg["durationMs"] / 1000.0
            n = int(round(duration * args.fps))
            for i in range(n):
                fp = frames_dir / f"frame-{i:04d}.png"
                if fp.exists() and fp.stat().st_size > 0:
                    continue  # resumable: skip existing frames
                if not shoot(i / max(n - 1, 1), fp):
                    print(f"frame {i} FAILED after retries", file=sys.stderr)
                    result["js_errors"] = js_errors
                    print(json.dumps(result, indent=1)); return 1
                if i % 24 == 0:
                    print(f"frame {i}/{n}")
            out = HERE / args.out
            cmd = ["ffmpeg", "-y", "-framerate", str(args.fps),
                   "-i", str(frames_dir / "frame-%04d.png"),
                   "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "17",
                   "-preset", "medium", "-movflags", "+faststart", str(out)]
            subprocess.run(cmd, check=True, capture_output=True, text=True)
            result["video"] = {"path": str(out), "frames": n, "fps": args.fps,
                               "md5": hashlib.md5(out.read_bytes()).hexdigest()}
            print("video:", result["video"])

        browser.close()

    result["js_errors"] = js_errors
    print("JS errors:", len(js_errors), js_errors[:5])
    (HERE / "render-report.json").write_text(json.dumps(result, indent=1))
    return 0 if not js_errors and result["determinism"]["match"] else 2

if __name__ == "__main__":
    sys.exit(main())
