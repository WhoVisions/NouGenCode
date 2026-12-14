"""3D LUT invariants (Free LUTs donor): color transform as a sampled
cube, trilinear interpolation, .cube interchange, and house look
builders baked from functions. Pixels are (r,g,b[,a]) 0-255 tuples,
images are RGBA row lists like adjustment.py. LUT entries are floats
0..1, stored .cube order: red fastest, then green, then blue."""
import colorsys

def _clamp01(v): return max(0.0, min(1.0, v))
def _clamp255(v): return max(0, min(255, int(round(v))))

class LUT:
    """A size-N 3D lookup table. data[b*N*N + g*N + r] = (r,g,b) floats."""
    def __init__(self, size, data=None, domain_min=(0.0, 0.0, 0.0),
                 domain_max=(1.0, 1.0, 1.0), title=""):
        if size < 2:
            raise ValueError("LUT size must be >= 2")
        self.size = size
        self.domain_min = tuple(domain_min)
        self.domain_max = tuple(domain_max)
        self.title = title
        if data is None:
            n = size - 1
            self.data = [(r/n, g/n, b/n)
                         for b in range(size)
                         for g in range(size)
                         for r in range(size)]
        else:
            if len(data) != size ** 3:
                raise ValueError("data length must be size**3")
            self.data = [tuple(_clamp01(c) for c in px) for px in data]

    @classmethod
    def identity(cls, size=17):
        return cls(size)

    @classmethod
    def from_function(cls, fn, size=17, title=""):
        """Bake fn(r,g,b)->(r,g,b) on normalized floats into a cube."""
        n = size - 1
        data = [fn(r/n, g/n, b/n)
                for b in range(size)
                for g in range(size)
                for r in range(size)]
        return cls(size, data, title=title)

    def _sample(self, r, g, b):
        """Trilinear sample at normalized r,g,b (domain-mapped)."""
        n = self.size
        coords = []
        for v, lo, hi in zip((r, g, b), self.domain_min, self.domain_max):
            t = 0.0 if hi == lo else (v - lo) / (hi - lo)
            coords.append(_clamp01(t) * (n - 1))
        base = [min(int(c), n - 2) for c in coords]
        frac = [c - i for c, i in zip(coords, base)]
        out = [0.0, 0.0, 0.0]
        for db in (0, 1):
            for dg in (0, 1):
                for dr in (0, 1):
                    w = ((frac[0] if dr else 1 - frac[0]) *
                         (frac[1] if dg else 1 - frac[1]) *
                         (frac[2] if db else 1 - frac[2]))
                    if w == 0.0:
                        continue
                    px = self.data[(base[2]+db)*n*n + (base[1]+dg)*n
                                   + (base[0]+dr)]
                    for ch in range(3):
                        out[ch] += w * px[ch]
        return tuple(out)

    def apply_pixel(self, pixel, intensity=1.0):
        """Map one (r,g,b[,a]) 0-255 pixel; intensity blends with original."""
        if not 0.0 <= intensity <= 1.0:
            raise ValueError("intensity must be in [0,1]")
        r, g, b = (c / 255.0 for c in pixel[:3])
        lr, lg, lb = self._sample(r, g, b)
        out = tuple(_clamp255(255.0 * (o + (l - o) * intensity))
                    for o, l in zip((r, g, b), (lr, lg, lb)))
        return out + tuple(pixel[3:])

    def apply_image(self, img, intensity=1.0):
        return [[self.apply_pixel(px, intensity) for px in row]
                for row in img]

    def to_cube(self):
        lines = []
        if self.title:
            lines.append('TITLE "%s"' % self.title)
        lines.append("LUT_3D_SIZE %d" % self.size)
        if self.domain_min != (0.0, 0.0, 0.0):
            lines.append("DOMAIN_MIN %g %g %g" % self.domain_min)
        if self.domain_max != (1.0, 1.0, 1.0):
            lines.append("DOMAIN_MAX %g %g %g" % self.domain_max)
        lines += ["%.6f %.6f %.6f" % px for px in self.data]
        return "\n".join(lines) + "\n"

    @classmethod
    def from_cube(cls, text):
        size, dmin, dmax, title, data = None, (0.,)*3, (1.,)*3, "", []
        for raw in text.splitlines():
            line = raw.strip()
            if not line or line.startswith("#"):
                continue
            parts = line.split()
            key = parts[0].upper()
            if key == "TITLE":
                title = line.split(None, 1)[1].strip().strip('"')
            elif key == "LUT_3D_SIZE":
                size = int(parts[1])
            elif key == "DOMAIN_MIN":
                dmin = tuple(float(x) for x in parts[1:4])
            elif key == "DOMAIN_MAX":
                dmax = tuple(float(x) for x in parts[1:4])
            elif key == "LUT_1D_SIZE":
                raise ValueError("1D LUTs not supported")
            else:
                data.append(tuple(float(x) for x in parts[:3]))
        if size is None:
            raise ValueError("missing LUT_3D_SIZE")
        return cls(size, data, dmin, dmax, title)

# --- house look builders (amount 0..1, baked at size) ---

def _cast_remover(channel, amount):
    def fn(r, g, b):
        rgb = [r, g, b]
        others = [rgb[i] for i in range(3) if i != channel]
        excess = rgb[channel] - sum(others) / 2.0
        if excess > 0:
            rgb[channel] -= amount * excess
        return tuple(rgb)
    return fn

def less_red(amount=0.7, size=17):
    return LUT.from_function(_cast_remover(0, amount), size, "LessRed")

def less_green(amount=0.7, size=17):
    return LUT.from_function(_cast_remover(1, amount), size, "LessGreen")

def less_blue(amount=0.7, size=17):
    return LUT.from_function(_cast_remover(2, amount), size, "LessBlue")

def more_warm(amount=0.5, size=17):
    def fn(r, g, b):
        return (r * (1 + 0.14*amount), g * (1 + 0.04*amount),
                b * (1 - 0.14*amount))
    return LUT.from_function(fn, size, "MoreWarm")

def more_cold(amount=0.5, size=17):
    def fn(r, g, b):
        return (r * (1 - 0.14*amount), g * (1 + 0.02*amount),
                b * (1 + 0.14*amount))
    return LUT.from_function(fn, size, "MoreCold")

def _skin_weight(r, g, b):
    """1.0 deep in skin hue range, fading to 0 outside. Skin sits in the
    orange band (hue ~0.02-0.12), r>g>b, moderate saturation."""
    if not (r > g > b):
        return 0.0
    h, s, v = colorsys.rgb_to_hsv(r, g, b)
    if not (0.02 <= h <= 0.12 and 0.08 <= s <= 0.75 and v > 0.1):
        return 0.0
    if 0.035 <= h <= 0.10:
        return 1.0
    return max(0.0, 1.0 - min(abs(h-0.035), abs(h-0.10)) / 0.03)

def more_vibrant(amount=0.5, size=17):
    """Vibrance: saturation punch scaled by (1-sat) so already-saturated
    colors don't clip, with skin tones protected by hue mask."""
    def fn(r, g, b):
        h, s, v = colorsys.rgb_to_hsv(r, g, b)
        boost = amount * 0.6 * (1.0 - s)
        boost *= 1.0 - 0.97 * _skin_weight(r, g, b)
        return colorsys.hsv_to_rgb(h, _clamp01(s + boost * s), v)
    return LUT.from_function(fn, size, "MoreVibrant")

def purple_grade_lut(lift=0.35, size=17):
    """House purple grade (adjustment.purple_grade) baked into a cube:
    shadows lift toward #2a1052, highlights keep their color."""
    def fn(r, g, b):
        lum = 0.299*r + 0.587*g + 0.114*b
        k = lift * (1.0 - lum)
        return (r + (42/255 + r*0.85 - r) * k,
                g + (16/255 + g*0.85 - g) * k,
                b + (82/255 + b*0.85 - b) * k)
    return LUT.from_function(fn, size, "NouGenPurple")
