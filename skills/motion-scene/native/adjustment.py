"""Adjustment-pass invariants on small RGBA buffers. Image = list of rows,
each row list of (r,g,b,a) 0-255 tuples. Correct, not fast."""
import math

def _clamp(v): return max(0, min(255, int(round(v))))

def purple_grade(img, lift=0.35):
    out = []
    for row in img:
        orow = []
        for r, g, b, a in row:
            lum = (0.299*r + 0.587*g + 0.114*b) / 255.0
            k = lift * (1.0 - lum)
            orow.append((_clamp(r + (42 + r*0.85 - r) * k),
                         _clamp(g + (16 + g*0.85 - g) * k),
                         _clamp(b + (82 + b*0.85 - b) * k), a))
        out.append(orow)
    return out

def chromatic_split(img, px=1):
    h, w = len(img), len(img[0])
    out = []
    for y in range(h):
        orow = []
        for x in range(w):
            r = img[y][min(w-1, x+px)][0]
            g, a = img[y][x][1], img[y][x][3]
            b = img[y][max(0, x-px)][2]
            orow.append((r, g, b, a))
        out.append(orow)
    return out

def scanlines(img, depth=0.18):
    out = []
    for y, row in enumerate(img):
        line = math.sin(y * math.pi)
        k = 1.0 - depth * 0.5 * (0.5 + 0.5 * line)
        out.append([(_clamp(r*k), _clamp(g*k), _clamp(b*k), a) for r, g, b, a in row])
    return out

def vignette(img, strength=0.45):
    h, w = len(img), len(img[0]); out = []
    for y in range(h):
        orow = []
        for x in range(w):
            dx, dy = x/max(1,w-1)-0.5, y/max(1,h-1)-0.5
            k = max(0.0, 1.0 - strength * (dx*dx+dy*dy) * 2.2)
            r, g, b, a = img[y][x]
            orow.append((_clamp(r*k), _clamp(g*k), _clamp(b*k), a))
        out.append(orow)
    return out

def box_blur(img, radius=1):
    if radius <= 0: return [list(r) for r in img]
    h, w = len(img), len(img[0]); out = []
    for y in range(h):
        orow = []
        for x in range(w):
            sr = sg = sb = sa = n = 0
            for yy in range(max(0,y-radius), min(h,y+radius+1)):
                for xx in range(max(0,x-radius), min(w,x+radius+1)):
                    r,g,b,a = img[yy][xx]; sr+=r; sg+=g; sb+=b; sa+=a; n+=1
            orow.append((sr//n, sg//n, sb//n, sa//n))
        out.append(orow)
    return out

def bloom_stack(img, levels=4, base_opacity=0.6):
    """Layered blur, opacity quarters as radius doubles (inverse-square)."""
    layers = []
    for i in range(levels):
        radius = 2 ** i
        layers.append({"radius": radius,
                       "opacity": base_opacity / (4 ** i),
                       "image": box_blur(img, radius)})
    out = [list(r) for r in img]
    h, w = len(img), len(img[0])
    for layer in layers:
        op = layer["opacity"]
        for y in range(h):
            for x in range(w):
                r,g,b,a = out[y][x]; br,bg,bb,_ = layer["image"][y][x]
                out[y][x] = (_clamp(r + br*op), _clamp(g + bg*op),
                             _clamp(b + bb*op), a)
    return out, layers

def rounded_rect_mask(w, h, radius):
    mask = []
    for y in range(h):
        row = []
        for x in range(w):
            cx = min(max(x, radius), w-1-radius)
            cy = min(max(y, radius), h-1-radius)
            row.append(255 if (x-cx)**2 + (y-cy)**2 <= radius*radius else 0)
        mask.append(row)
    return mask

def drop_shadow(img, dx=2, dy=2, radius=1, opacity=0.5):
    h, w = len(img), len(img[0])
    shadow = [[(0,0,0,0)]*w for _ in range(h)]
    for y in range(h):
        for x in range(w):
            sx, sy = x+dx, y+dy
            if 0 <= sx < w and 0 <= sy < h:
                shadow[sy][sx] = (0, 0, 0, int(img[y][x][3] * opacity))
    shadow = box_blur(shadow, radius)
    out = []
    for y in range(h):
        orow = []
        for x in range(w):
            sr,sg,sb,sa = shadow[y][x]; r,g,b,a = img[y][x]
            k = a/255.0
            orow.append((_clamp(r*k + sr*(1-k)), _clamp(g*k + sg*(1-k)),
                         _clamp(b*k + sb*(1-k)), max(a, sa)))
        out.append(orow)
    return out
