"""3D source transform invariants: perspective / orthographic / shear
projection of a quad, XYZ rotation, corner-pin bilinear inverse mapping.
Pure math. Coordinates: quad corners in unit space, output in pixels."""
import math

def _rot(p, rx, ry, rz):
    x, y, z = p
    cx, sx = math.cos(rx), math.sin(rx)
    y, z = y * cx - z * sx, y * sx + z * cx
    cy, sy = math.cos(ry), math.sin(ry)
    x, z = x * cy + z * sy, -x * sy + z * cy
    cz, sz = math.cos(rz), math.sin(rz)
    x, y = x * cz - y * sz, x * sz + y * cz
    return x, y, z

def project_quad(width=1920, height=1080, mode="perspective",
                 rotation=(0.0, 0.0, 0.0), position=(0.0, 0.0),
                 scale=(1.0, 1.0), fov_deg=45.0, shear=(0.0, 0.0),
                 quad_w=1.0, quad_h=1.0):
    """Project a centered quad. Returns 4 (x,y) pixel corners TL,TR,BR,BL.
    rotation in radians (x,y,z). position in pixels from center."""
    corners = [(-quad_w/2, -quad_h/2, 0.0), (quad_w/2, -quad_h/2, 0.0),
               (quad_w/2, quad_h/2, 0.0), (-quad_w/2, quad_h/2, 0.0)]
    focal = 1.0 / math.tan(math.radians(fov_deg) / 2.0)
    out = []
    for p in corners:
        x, y, z = _rot(p, *rotation)
        x += shear[0] * y; y += shear[1] * x
        if mode == "perspective":
            d = focal / max(1e-9, focal + z)
            x, y = x * d, y * d
        elif mode not in ("orthographic", "shear"):
            raise ValueError(f"unknown mode {mode!r}")
        out.append((width/2 + position[0] + x * scale[0] * width,
                    height/2 + position[1] + y * scale[1] * height))
    return out

def corner_pin_uv(point, quad):
    """Inverse bilinear map: pixel point -> (u,v) in quad space.
    quad = TL,TR,BR,BL. Identity quad returns point unchanged (unit space)."""
    (x0,y0),(x1,y1),(x2,y2),(x3,y3) = quad
    px, py = point
    ex, ey = x1-x0, y1-y0
    fx, fy = x3-x0, y3-y0
    gx, gy = x0-x1+x2-x3, y0-y1+y2-y3
    hx, hy = px-x0, py-y0
    # Solve bilinear system via quadratic (standard inverse bilinear).
    a = gx*fy - gy*fx
    b = ex*fy - ey*fx + hx*gy - hy*gx
    c = hx*ey - hy*ex
    if abs(a) < 1e-12:
        v = -c / b if abs(b) > 1e-12 else 0.0
    else:
        disc = max(0.0, b*b - 4*a*c)
        v = (-b - math.sqrt(disc)) / (2*a)
        if not -0.5 <= v <= 1.5:
            v = (-b + math.sqrt(disc)) / (2*a)
    denom_x = ex + gx*v; denom_y = ey + gy*v
    if abs(denom_x) > abs(denom_y):
        u = (hx - fx*v) / denom_x if abs(denom_x) > 1e-12 else 0.0
    else:
        u = (hy - fy*v) / denom_y if abs(denom_y) > 1e-12 else 0.0
    return u, v

def bilinear_point(uv, quad):
    u, v = uv
    (x0,y0),(x1,y1),(x2,y2),(x3,y3) = quad
    return ((1-u)*(1-v)*x0 + u*(1-v)*x1 + u*v*x2 + (1-u)*v*x3,
            (1-u)*(1-v)*y0 + u*(1-v)*y1 + u*v*y2 + (1-u)*v*y3)
