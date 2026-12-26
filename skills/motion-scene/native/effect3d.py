"""Native 3D Effect invariants. Provenance: OBS Forum resource
3d-effect.1692 (exeldro). Reversed from public feature description only;
no donor code downloaded, copied, or depended on. Pure deterministic
geometry; host (OBS filter / NouGenStream / CSS) applies the homography.

Verified donor surface: per-source effect filter; Mode (Perspective),
Field of View, Rotation X/Y/Z (donor limits -180..180), Position X/Y/Z,
Scale X/Y (%); animation done externally (Move Value). Native keeps those
params and adds what users asked the donor for: orthographic mode,
shear, shortest-path angle tweening past the +-180 seam, overflow /
backface diagnostics, AA supersample + edge-bleed guards.
"""
from __future__ import annotations
from dataclasses import dataclass, replace
import math

MODES = ("perspective", "orthographic")

def _clamp(v, lo, hi): return max(lo, min(hi, v))

def wrap_deg(a):
    """Normalize angle to (-180, 180]."""
    a = (a + 180.0) % 360.0 - 180.0
    return 180.0 if a == -180.0 else a

@dataclass(frozen=True)
class Effect3D:
    mode: str = "perspective"
    fov_deg: float = 60.0          # field of view (perspective only)
    rotation_x: float = 0.0        # degrees, donor range -180..180
    rotation_y: float = 0.0
    rotation_z: float = 0.0
    position_x: float = 0.0        # px offset from source center; grows on screen as z comes nearer
    position_y: float = 0.0
    position_z: float = 0.0        # px toward viewer (perspective depth)
    scale_x: float = 100.0         # percent, donor convention
    scale_y: float = 100.0
    shear_x: float = 0.0           # native addition (user-requested)
    shear_y: float = 0.0
    def validate(self):
        if self.mode not in MODES: raise ValueError(f"mode {MODES}")
        for n, v in vars(self).items():
            if n != "mode" and not math.isfinite(v): raise ValueError(f"{n} must be a finite number")
        if not 1.0 <= self.fov_deg <= 179.0: raise ValueError("fov 1..179")
        for n in ("rotation_x", "rotation_y", "rotation_z"):
            if not -180.0 <= getattr(self, n) <= 180.0:
                raise ValueError(f"{n} -180..180 (donor limit)")
        if not 0.0 <= self.scale_x <= 1000.0 or not 0.0 <= self.scale_y <= 1000.0:
            raise ValueError("scale 0..1000 %")
        if abs(self.shear_x) > 2 or abs(self.shear_y) > 2:
            raise ValueError("shear -2..2")
        return self
    @property
    def is_identity(self):
        return (self.rotation_x == self.rotation_y == self.rotation_z == 0
                and self.position_x == self.position_y == self.position_z == 0
                and self.scale_x == self.scale_y == 100
                and self.shear_x == self.shear_y == 0)
    @property
    def backface(self):
        """True when turned past edge-on: image shows mirrored/backwards."""
        # Turned past edge-on about both axes, the front faces the viewer again;
        # a strong enough shear on both axes mirrors too.
        turned = (abs(wrap_deg(self.rotation_x)) > 90) != (abs(wrap_deg(self.rotation_y)) > 90)
        return turned != (self.shear_x*self.shear_y > 1)

def _rot(x, y, z, fx):
    ax, ay, az = (math.radians(v) for v in (fx.rotation_x, fx.rotation_y, fx.rotation_z))
    # order: X then Y then Z (documented native convention)
    y, z = y*math.cos(ax)-z*math.sin(ax), y*math.sin(ax)+z*math.cos(ax)
    x, z = x*math.cos(ay)+z*math.sin(ay), -x*math.sin(ay)+z*math.cos(ay)
    x, y = x*math.cos(az)-y*math.sin(az), x*math.sin(az)+y*math.cos(az)
    return x, y, z

def corners(fx: Effect3D, width: float, height: float):
    """Projected corners TL,TR,BR,BL in source px coords (origin top-left)."""
    fx.validate()
    if not (0 < width < math.inf and 0 < height < math.inf): raise ValueError("source size > 0")
    hw, hh = width/2, height/2
    focal = hh / math.tan(math.radians(fx.fov_deg)/2)
    out = []
    for cx, cy in ((-hw,-hh),(hw,-hh),(hw,hh),(-hw,hh)):
        x = cx * fx.scale_x/100.0; y = cy * fx.scale_y/100.0
        x, y = x + fx.shear_x*y, y + fx.shear_y*x
        x, y, z = _rot(x, y, 0.0, fx)
        z += fx.position_z
        if fx.mode == "perspective":
            denom = focal - z
            if denom <= 1e-6: raise ValueError("corner at/behind camera plane")
            s = focal / denom
        else:
            s = 1.0
        # Moved before the divide, as CSS translate3d does: nearer means a bigger shift.
        out.append((hw + (x + fx.position_x)*s, hh + (y + fx.position_y)*s))
    return tuple(out)

def homography(fx: Effect3D, width: float, height: float):
    """3x3 row-major matrix mapping source px -> warped px (host shader/CSS).

    Built straight from the transform, so a source scaled to nothing (the first
    frame of a spin-in) still gives a matrix: every pixel lands on one point."""
    corners(fx, width, height)  # validates, and refuses corners behind the camera
    hw, hh = width/2, height/2
    focal = hh / math.tan(math.radians(fx.fov_deg)/2)
    def project(px, py):  # affine in px, py: (u*w, v*w, w)
        x = (px-hw) * fx.scale_x/100.0; y = (py-hh) * fx.scale_y/100.0
        x, y = x + fx.shear_x*y, y + fx.shear_y*x
        x, y, z = _rot(x, y, 0.0, fx)
        w = (focal - z - fx.position_z)/focal if fx.mode == "perspective" else 1.0
        return (hw*w + x + fx.position_x, hh*w + y + fx.position_y, w)
    o, ex, ey = project(0, 0), project(1, 0), project(0, 1)
    return tuple(((ex[i]-o[i])/o[2], (ey[i]-o[i])/o[2], o[i]/o[2]) for i in range(3))

def apply_homography(h, x, y):
    w = h[2][0]*x + h[2][1]*y + h[2][2]
    if abs(w) < 1e-12: raise ValueError("point at horizon")
    return ((h[0][0]*x+h[0][1]*y+h[0][2])/w, (h[1][0]*x+h[1][1]*y+h[1][2])/w)

PRESETS = {
    "identity": Effect3D(),
    "keystone_fix": Effect3D(rotation_x=-12.0),       # whiteboard/camera tilt
    "tilt_left": Effect3D(rotation_y=25.0),
    "tilt_right": Effect3D(rotation_y=-25.0),
    "floor": Effect3D(rotation_x=55.0, position_y=60.0),
    "ceiling": Effect3D(rotation_x=-55.0, position_y=-60.0),
    "ortho_iso": Effect3D(mode="orthographic", rotation_x=35.264, rotation_z=45.0),
    # forum Move-Value recipe, native: scale 0/rotZ -180 -> 100/0 -> 0/180
    "spin_in_start": Effect3D(rotation_z=-180.0, scale_x=0.0, scale_y=0.0),
    "spin_in_end": Effect3D(),
    "spin_out_end": Effect3D(rotation_z=180.0, scale_x=0.0, scale_y=0.0),
}

EASINGS = {
    "linear": lambda t: t,
    "smoothstep": lambda t: t*t*(3-2*t),
    "ease_in_out": lambda t: 2*t*t if t < .5 else 1-((-2*t+2)**2)/2,
}

def tween(a: Effect3D, b: Effect3D, t: float, easing="smoothstep"):
    """Interpolate params; angles take shortest path across +-180 seam."""
    if easing not in EASINGS: raise ValueError(f"easing {tuple(EASINGS)}")
    if a.mode != b.mode: raise ValueError("cannot tween across modes")
    if t != t: raise ValueError("t must be a number, not NaN")
    e = EASINGS[easing](_clamp(t, 0.0, 1.0))
    def ang(u, v): return wrap_deg(u + wrap_deg(v-u)*e)
    def lin(u, v): return u + (v-u)*e
    return replace(a,
        fov_deg=lin(a.fov_deg, b.fov_deg),
        rotation_x=ang(a.rotation_x, b.rotation_x),
        rotation_y=ang(a.rotation_y, b.rotation_y),
        rotation_z=ang(a.rotation_z, b.rotation_z),
        position_x=lin(a.position_x, b.position_x),
        position_y=lin(a.position_y, b.position_y),
        position_z=lin(a.position_z, b.position_z),
        scale_x=lin(a.scale_x, b.scale_x), scale_y=lin(a.scale_y, b.scale_y),
        shear_x=lin(a.shear_x, b.shear_x), shear_y=lin(a.shear_y, b.shear_y)).validate()

def diagnostics(fx: Effect3D, width, height, filter_index=None, filter_count=None):
    """Self-healing fix list; never mutates. Covers donor failure edges:
    overflow past source bounds, backface mirror, edge-on collapse,
    filter-order (works only at end of list), AA need, white edge bleed."""
    fx.validate(); fixes = []
    cs = corners(fx, width, height)
    over = [c for c in cs if not (0 <= c[0] <= width and 0 <= c[1] <= height)]
    if over: fixes.append(f"overflow: {len(over)} corner(s) outside source bounds; "
                           "host must expand canvas or reduce rotation/position")
    if fx.backface: fixes.append("backface: source mirrored; flip scale_x sign intent or keep |rotation|<=90")
    if abs(abs(wrap_deg(fx.rotation_x))-90) < 2 or abs(abs(wrap_deg(fx.rotation_y))-90) < 2:
        fixes.append("edge-on: near 90deg collapse; expect 1px sliver + aliasing")
    if filter_index is not None and filter_count is not None and filter_index != filter_count-1:
        fixes.append("filter order: place 3D effect last in filter list")
    # minification -> supersample recommendation (AA request on donor page)
    area_src = width*height
    (x1,y1),(x2,y2),(x3,y3),(x4,y4) = cs
    area_dst = abs(x1*y2+x2*y3+x3*y4+x4*y1 - (y1*x2+y2*x3+y3*x4+y4*x1))/2
    ratio = area_dst/area_src if area_src else 1.0
    ss = 1 if ratio >= 0.9 else 2 if ratio >= 0.4 else 4
    if ss > 1: fixes.append(f"antialias: render at {ss}x supersample (area ratio {ratio:.2f})")
    if not fx.is_identity:
        fixes.append("edge bleed: clamp/inset UV by 0.5px, premultiply alpha (white border guard)")
    return {"corners": cs, "area_ratio": ratio, "supersample": ss,
            "backface": fx.backface, "fixes": fixes}
