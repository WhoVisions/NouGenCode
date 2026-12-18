"""Sequential, resumable renderer for scene.html.
Stills at t=0.35/0.65/0.9, then 24fps frame sequence -> H.264 yuv420p MP4.
Usage: python render.py [stills|frames|video|all]   (default all)
       python render.py beats [--palette sky] [--force id,id]   per-beat clips, only changed beats re-render
       python render.py verify [--palette sky]                  independent frame check of the beat clips
"""
import sys, subprocess, pathlib, json, hashlib, shutil, argparse
from playwright.sync_api import sync_playwright

HERE = pathlib.Path(__file__).resolve().parent
URL = (HERE / "scene_v.html").as_uri()
OUT = HERE / "out_v"; FR = OUT / "frames"
FR.mkdir(parents=True, exist_ok=True)
FPS, DUR = 24, 6.0
N = int(FPS * DUR)
errors = []

FONT_CHECK = """(cfg)=>{const m=(f,b)=>{const c=document.createElement('canvas').getContext('2d');
 c.font='40px "'+f+'",'+b;const w1=c.measureText('Wm@iO0').width;c.font='40px '+b;return w1};
 const r={};for(const [k,f] of Object.entries(cfg.fonts)){const a=m(f,'serif'),b=m(f,'monospace'),
 c2=document.createElement('canvas').getContext('2d');c2.font='40px serif';const s=c2.measureText('Wm@iO0').width;
 c2.font='40px monospace';const mo=c2.measureText('Wm@iO0').width;r[k]={family:f,loaded:(a!==s)||(b!==mo)}}return r}"""

def open_page(p, qs):
    import os
    exe = os.environ.get("MOTION_CHROMIUM")  # optional path to a Chromium build
    b = p.chromium.launch(**({"executable_path": exe} if exe else {}), args=["--headless=new","--disable-gpu-vsync"])
    pg = b.new_page(viewport={"width": 1080, "height": 1920})
    pg.set_default_timeout(60000)
    pg.on("pageerror", lambda e: errors.append(str(e)))
    pg.on("console", lambda m: m.type == "error" and errors.append(m.text))
    pg.goto(URL + qs, wait_until="load")
    pg.wait_for_function("window.__ready===true")
    pg.evaluate("document.fonts.ready")
    return b, pg

def shot(pg, t, path, tries=3):
    for i in range(tries):
        try:
            pg.evaluate(f"window.__setProgress({t})")
            pg.evaluate("document.fonts.ready")
            pg.screenshot(path=str(path), type="png")
            return
        except Exception as e:
            print("retry", path.name, e)
    raise RuntimeError(f"failed {path}")

def stills(p, pal=""):
    b, pg = open_page(p, "?clean&t=0.5" + (f"&palette={pal}" if pal else ""))
    print("fonts:", json.dumps(pg.evaluate(FONT_CHECK, pg.evaluate("window.__config"))))
    for t in (0.35, 0.65, 0.9):
        shot(pg, t, OUT / f"vstill_{int(t*100):02d}.png"); print("still", t)
    b.close()

def frames(p):
    todo = [i for i in range(N) if not (FR / f"f_{i:04d}.png").exists()]
    print(f"{len(todo)} of {N} frames to render")
    if not todo: return
    b, pg = open_page(p, "?clean&t=0")
    for k, i in enumerate(todo):
        shot(pg, i / N, FR / f"f_{i:04d}.png")
        if k % 24 == 0: print("frame", i)
    b.close()

def video():
    mp4 = OUT / "scene_v.mp4"
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-framerate", str(FPS),
        "-i", str(FR / "f_%04d.png"), "-c:v", "libx264", "-pix_fmt", "yuv420p",
        "-crf", "16", "-preset", "medium", "-movflags", "+faststart", str(mp4)], check=True)
    print("wrote", mp4)

def _argv():
    ap = argparse.ArgumentParser()
    ap.add_argument("step", nargs="?", default="all")
    ap.add_argument("--palette", default="")
    ap.add_argument("--force", default="")
    return ap.parse_args()

def beat_ranges(pg):
    """Frame ranges per beat from CONFIG.beats; ranges tile 0..N exactly."""
    beats = pg.evaluate("window.__config.beats")
    out = []
    for b in beats:
        a, z = round(b["t0"] * N), round(b["t1"] * N)
        if z > a: out.append((b["id"], a, z))
    assert out and out[0][1] == 0 and out[-1][2] == N, f"beats must tile 0..{N}: {out}"
    for x, y in zip(out, out[1:]): assert x[2] == y[1], f"beat gap/overlap {x} {y}"
    return out

def beat_key(pal, a, z):
    h = hashlib.sha1()
    h.update((HERE / "scene_v.html").read_bytes()); h.update(f"|{pal}|{a}|{z}|{FPS}|{N}|1920x1080".encode())
    return h.hexdigest()[:16]

def beats(p, pal, force):
    qs = "?clean&t=0" + (f"&palette={pal}" if pal else "")
    b, pg = open_page(p, qs)
    ranges = beat_ranges(pg)
    base = OUT / "beats" / (pal or "default"); base.mkdir(parents=True, exist_ok=True)
    clips = []
    for bid, a, z in ranges:
        d = base / bid; key = beat_key(pal, a, z); clip = base / f"beat_{bid}.mp4"; clips.append(clip)
        if not (clip.exists() and (d / ".key").exists() and (d / ".key").read_text() == key) or bid in force:
            if d.exists(): shutil.rmtree(d)
            d.mkdir(parents=True)
            for i in range(a, z): shot(pg, i / N, d / f"f_{i:04d}.png")
            subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-framerate", str(FPS), "-start_number", str(a),
                "-i", str(d / "f_%04d.png"), "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "16",
                "-preset", "medium", "-g", str(FPS), str(clip)], check=True)
            (d / ".key").write_text(key)
            print(f"rendered beat {bid} frames {a}-{z-1}")
        else:
            print(f"cached   beat {bid} frames {a}-{z-1}")
    b.close()
    lst = base / "concat.txt"
    lst.write_text("".join(f"file '{c.as_posix()}'\n" for c in clips))
    final = OUT / ("scene_v.mp4".replace(".mp4", f".{pal}.mp4") if pal else "scene_v.mp4")
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", str(lst),
        "-c", "copy", "-movflags", "+faststart", str(final)], check=True)
    print("wrote", final)

def video_frame_problem(path, expected):
    try:
        if not path.is_file() or path.stat().st_size == 0:
            return f"{path.name}: missing or empty MP4"
        result = subprocess.run(
            ["ffprobe", "-v", "error", "-select_streams", "v:0", "-count_frames",
             "-show_entries", "stream=nb_read_frames", "-of", "csv=p=0", str(path)],
            capture_output=True, text=True, timeout=30, check=True,
        )
        if result.stderr.strip():
            return f"{path.name}: ffprobe reported decoding errors"
        count = int(result.stdout.strip())
    except (OSError, ValueError, subprocess.SubprocessError) as exc:
        return f"{path.name}: cannot verify video frames ({type(exc).__name__})"
    if count != expected:
        return f"{path.name}: {count} video frames, want {expected}"
    return None


def verify(p, pal):
    """Check source PNGs and frame counts of the encoded beat and final MP4s."""
    qs = "?clean&t=0"; b, pg = open_page(p, qs); ranges = beat_ranges(pg); b.close()
    base = OUT / "beats" / (pal or "default"); bad = []
    final_stem = "scene_v"
    final = OUT / (f"{final_stem}.{pal}.mp4" if pal else f"{final_stem}.mp4")
    if problem := video_frame_problem(final, N):
        bad.append(problem)
    for bid, a, z in ranges:
        if problem := video_frame_problem(base / f"beat_{bid}.mp4", z - a):
            bad.append(problem)
        fs = sorted((base / bid).glob("f_*.png"))
        if len(fs) != z - a: bad.append(f"{bid}: {len(fs)} frames, want {z-a}")
        sizes = [f.stat().st_size for f in fs]
        if sizes and min(sizes) < 20000: bad.append(f"{bid}: near-blank frame (min {min(sizes)} B)")
        hs = [hashlib.md5(f.read_bytes()).hexdigest() for f in fs]
        if any(x == y for x, y in zip(hs, hs[1:])): bad.append(f"{bid}: duplicate consecutive frames")
    print("VERIFY", "FAIL" if bad else "PASS", len(ranges), "beats"); [print(" ", x) for x in bad]
    return not bad

if __name__ == "__main__":
    A = _argv(); step = A.step
    with sync_playwright() as p:
        if step in ("stills", "all"): stills(p, A.palette)
        if step in ("frames", "all"): frames(p)
        if step == "beats": beats(p, A.palette, set(filter(None, A.force.split(","))))
        if step == "verify": ok = verify(p, A.palette)
    if step in ("video", "all"): video()
    print("JS errors:", len(errors)); [print(" ", e) for e in errors]
    if errors or (step == "verify" and not ok): sys.exit(1)
