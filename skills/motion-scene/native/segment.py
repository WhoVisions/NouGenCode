"""Virtual-background invariants (AISegment donor): portrait segmentation
compositing on RGBA row-list buffers + a float alpha matte grid (0..1,
1 = foreground person). The segmentation model is a surface; this module
owns everything downstream of the matte: composite, background blur,
feathering, temporal anti-flicker, soft-knee threshold, spill suppression.
Correct on small buffers, not fast — same contract as adjustment.py."""
from .adjustment import box_blur

def _clamp(v): return max(0, min(255, int(round(v))))

def _dims(img):
    if not img or not img[0]:
        raise ValueError("empty image")
    return len(img), len(img[0])

def _check_matte(matte, h, w):
    if len(matte) != h or any(len(r) != w for r in matte):
        raise ValueError("matte shape does not match image")

def composite(fg, bg, matte):
    """Alpha-blend fg over bg by matte: out = fg*m + bg*(1-m)."""
    h, w = _dims(fg); _check_matte(matte, h, w)
    if _dims(bg) != (h, w):
        raise ValueError("bg shape does not match fg")
    out = []
    for y in range(h):
        orow = []
        for x in range(w):
            m = max(0.0, min(1.0, matte[y][x]))
            fr, fg_, fb, fa = fg[y][x]
            br, bg_, bb, ba = bg[y][x]
            orow.append((_clamp(fr*m + br*(1-m)),
                         _clamp(fg_*m + bg_*(1-m)),
                         _clamp(fb*m + bb*(1-m)),
                         _clamp(fa*m + ba*(1-m))))
        out.append(orow)
    return out

def blur_background(fg, matte, radius=4):
    """Portrait mode: sharp person, blurred room. Blur the whole frame,
    composite the sharp fg back over it by matte."""
    h, w = _dims(fg); _check_matte(matte, h, w)
    return composite(fg, box_blur(fg, radius), matte)

def feather_matte(matte, radius=1):
    """Soften matte edges: box-blur the float grid. radius 0 = copy."""
    h, w = _dims(matte)
    if radius <= 0:
        return [list(r) for r in matte]
    out = []
    for y in range(h):
        orow = []
        for x in range(w):
            s = n = 0
            for yy in range(max(0, y-radius), min(h, y+radius+1)):
                for xx in range(max(0, x-radius), min(w, x+radius+1)):
                    s += matte[yy][xx]; n += 1
            orow.append(s / n)
        out.append(orow)
    return out

def temporal_smooth(prev, cur, alpha=0.5):
    """Anti-flicker: exponential blend toward the new matte.
    alpha=1 takes cur whole; alpha=0 freezes prev."""
    h, w = _dims(cur); _check_matte(prev, h, w)
    a = max(0.0, min(1.0, alpha))
    return [[prev[y][x]*(1-a) + cur[y][x]*a for x in range(w)]
            for y in range(h)]

def threshold_matte(matte, lo=0.35, hi=0.65):
    """Soft knee: below lo -> 0, above hi -> 1, smoothstep between.
    Kills low-confidence haze while keeping hair edges graded."""
    if not 0.0 <= lo < hi <= 1.0:
        raise ValueError("need 0 <= lo < hi <= 1")
    out = []
    for row in matte:
        orow = []
        for m in row:
            t = max(0.0, min(1.0, (m - lo) / (hi - lo)))
            orow.append(t * t * (3 - 2 * t))   # smoothstep
        out.append(orow)
    return out

def spill_suppress(fg, matte, spill_color=(0, 255, 0), strength=1.0):
    """Reduce background-color fringe on semi-transparent edge pixels.
    Edge weight peaks at matte=0.5; each channel is pulled away from the
    spill color toward the pixel's own non-spill balance (despill: cap the
    dominant spill channel at the max of the other two, scaled by edge)."""
    h, w = _dims(fg); _check_matte(matte, h, w)
    dom = max(range(3), key=lambda i: spill_color[i])
    out = []
    for y in range(h):
        orow = []
        for x in range(w):
            m = max(0.0, min(1.0, matte[y][x]))
            edge = 4 * m * (1 - m)              # 0 at solid, 1 at half
            px = list(fg[y][x])
            others = [px[i] for i in range(3) if i != dom]
            cap = max(others)
            if px[dom] > cap:
                px[dom] = _clamp(px[dom] - (px[dom]-cap)*edge*strength)
            out_row = tuple(px)
            orow.append(out_row)
        out.append(orow)
    return out

def matte_coverage(matte):
    """Stats: mean coverage, solid-fg fraction, solid-bg fraction,
    edge fraction (0.05 < m < 0.95) — a matte health readout."""
    h, w = _dims(matte)
    total = h * w
    s = sum(sum(r) for r in matte)
    fg = sum(1 for r in matte for m in r if m >= 0.95)
    bg = sum(1 for r in matte for m in r if m <= 0.05)
    return {"mean": s / total, "fg_frac": fg / total,
            "bg_frac": bg / total, "edge_frac": 1 - (fg + bg) / total}
