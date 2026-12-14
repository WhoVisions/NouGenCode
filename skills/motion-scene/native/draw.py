"""Draw invariant: telestration over a frame — strokes with tool,
color, width, optional lifespan fade; canvas add/undo/clear/show-hide;
SVG out so any surface (HTML scene, Eye frame overlay, receipt) renders
the annotation. Pure geometry + string building, no host app.
"""
import math
from dataclasses import dataclass, field

TOOLS = ("pencil", "line", "arrow", "rect", "ellipse")
FADE_FRACTION = 0.2          # fade over the last 20% of lifespan
DEFAULT_COLOR = "#39FF14"    # signal green house ink


@dataclass
class Stroke:
    points: list                     # [(x, y), ...]; shapes use 2 corners
    color: str = DEFAULT_COLOR
    width: float = 4.0
    tool: str = "pencil"             # pencil|line|arrow|rect|ellipse
    created_ms: float = 0.0
    lifespan_ms: float = None        # None = permanent

    def __post_init__(self):
        if self.tool not in TOOLS:
            raise ValueError(f"tool must be one of {TOOLS}")
        if not self.points:
            raise ValueError("stroke needs at least one point")
        if self.width <= 0:
            raise ValueError("width must be positive")
        if self.lifespan_ms is not None and self.lifespan_ms <= 0:
            raise ValueError("lifespan_ms must be positive or None")
        self.points = [(float(x), float(y)) for x, y in self.points]


@dataclass
class Canvas:
    strokes: list = field(default_factory=list)
    visible: bool = True

    def add(self, stroke):
        self.strokes.append(stroke)
        return stroke

    def undo(self):
        return self.strokes.pop() if self.strokes else None

    def clear(self):
        self.strokes.clear()

    def show(self):
        self.visible = True

    def hide(self):
        self.visible = False

    def live(self, now_ms):
        """Strokes not yet expired at now_ms (empty when hidden)."""
        if not self.visible:
            return []
        return [s for s in self.strokes if alpha_at(s, now_ms) > 0.0]

    def prune(self, now_ms):
        """Drop expired strokes; returns count removed."""
        before = len(self.strokes)
        self.strokes = [s for s in self.strokes
                        if alpha_at(s, now_ms) > 0.0]
        return before - len(self.strokes)


def alpha_at(stroke, now_ms):
    """1.0 until the fade window, linear to 0 at end of lifespan.
    Permanent strokes (lifespan None) stay 1.0."""
    if stroke.lifespan_ms is None:
        return 1.0
    age = now_ms - stroke.created_ms
    if age < 0:
        return 1.0
    fade_start = stroke.lifespan_ms * (1.0 - FADE_FRACTION)
    if age <= fade_start:
        return 1.0
    if age >= stroke.lifespan_ms:
        return 0.0
    return 1.0 - (age - fade_start) / (stroke.lifespan_ms - fade_start)


def chaikin(points, iterations=2):
    """Corner-cutting smoothing; endpoints preserved exactly."""
    pts = [(float(x), float(y)) for x, y in points]
    for _ in range(iterations):
        if len(pts) < 3:
            break
        out = [pts[0]]
        for (x0, y0), (x1, y1) in zip(pts, pts[1:]):
            out.append((0.75 * x0 + 0.25 * x1, 0.75 * y0 + 0.25 * y1))
            out.append((0.25 * x0 + 0.75 * x1, 0.25 * y0 + 0.75 * y1))
        out.append(pts[-1])
        pts = out
    return pts


def arrowhead(tip, tail, length=18.0, angle_deg=28.0):
    """Two barb endpoints behind tip, symmetric about the tail->tip axis."""
    dx, dy = tip[0] - tail[0], tip[1] - tail[1]
    base = math.atan2(dy, dx)
    spread = math.radians(angle_deg)
    return [(tip[0] - length * math.cos(base + s),
             tip[1] - length * math.sin(base + s))
            for s in (spread, -spread)]


def bounds(stroke):
    """(min_x, min_y, max_x, max_y) over the stroke's points; arrows
    include their barbs."""
    pts = list(stroke.points)
    if stroke.tool == "arrow" and len(pts) >= 2:
        pts += arrowhead(pts[-1], pts[0], length=max(18.0, stroke.width * 4))
    xs = [p[0] for p in pts]
    ys = [p[1] for p in pts]
    return (min(xs), min(ys), max(xs), max(ys))


def _fmt(v):
    return f"{v:.2f}".rstrip("0").rstrip(".")


def svg_path(stroke, smooth=True):
    """SVG path 'd' for the stroke. Pencil points Chaikin-smoothed;
    rect/ellipse emitted as path geometry so one renderer covers all."""
    pts = stroke.points
    if stroke.tool == "rect" and len(pts) >= 2:
        (x0, y0), (x1, y1) = pts[0], pts[-1]
        return (f"M{_fmt(x0)} {_fmt(y0)} H{_fmt(x1)} V{_fmt(y1)} "
                f"H{_fmt(x0)} Z")
    if stroke.tool == "ellipse" and len(pts) >= 2:
        (x0, y0), (x1, y1) = pts[0], pts[-1]
        cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
        rx, ry = abs(x1 - x0) / 2, abs(y1 - y0) / 2
        return (f"M{_fmt(cx - rx)} {_fmt(cy)} "
                f"A{_fmt(rx)} {_fmt(ry)} 0 1 0 {_fmt(cx + rx)} {_fmt(cy)} "
                f"A{_fmt(rx)} {_fmt(ry)} 0 1 0 {_fmt(cx - rx)} {_fmt(cy)} Z")
    if stroke.tool == "pencil" and smooth:
        pts = chaikin(pts)
    d = f"M{_fmt(pts[0][0])} {_fmt(pts[0][1])}" + "".join(
        f" L{_fmt(x)} {_fmt(y)}" for x, y in pts[1:])
    if stroke.tool == "arrow" and len(pts) >= 2:
        barbs = arrowhead(pts[-1], pts[0],
                          length=max(18.0, stroke.width * 4))
        d += "".join(f" M{_fmt(b[0])} {_fmt(b[1])} "
                     f"L{_fmt(pts[-1][0])} {_fmt(pts[-1][1])}"
                     for b in barbs)
    return d


def svg_document(canvas, now_ms, width=1920, height=1080):
    """Full SVG overlay: one path per live stroke, opacity from fade.
    Hidden canvas renders an empty document."""
    paths = []
    for s in canvas.live(now_ms):
        paths.append(
            f'<path d="{svg_path(s)}" fill="none" stroke="{s.color}" '
            f'stroke-width="{_fmt(s.width)}" stroke-linecap="round" '
            f'stroke-linejoin="round" opacity="{_fmt(alpha_at(s, now_ms))}"/>')
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" '
            f'height="{height}" viewBox="0 0 {width} {height}">'
            + "".join(paths) + "</svg>")
