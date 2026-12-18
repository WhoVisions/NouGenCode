"""Zoom-to-mouse: capture follows cursor, optionally zoomed, frame always
fully covered. Invariant: crop rect is clamped inside the source at all
times; motion is smoothed, never a jump cut."""
from dataclasses import dataclass

@dataclass
class ZoomFollow:
    source_w: float = 1920.0
    source_h: float = 1080.0
    zoom: float = 1.0            # 1 = full frame
    target_zoom: float = 1.0
    smoothing: float = 0.18      # per-frame lerp toward cursor
    zoom_smoothing: float = 0.12
    deadzone: float = 24.0       # px the cursor can move before follow reacts
    center: tuple = None         # current crop center, source px
    def __post_init__(self):
        if self.center is None: self.center=(self.source_w/2, self.source_h/2)
    def toggle_zoom(self, level=2.0):
        self.target_zoom = 1.0 if self.target_zoom > 1.0 else max(1.0, level)
        return self.target_zoom
    def crop_size(self):
        return (self.source_w/self.zoom, self.source_h/self.zoom)
    def _clamp_center(self, cx, cy):
        cw, ch = self.crop_size()
        return (min(max(cx, cw/2), self.source_w-cw/2),
                min(max(cy, ch/2), self.source_h-ch/2))
    def update(self, mouse_x, mouse_y, dt_frames=1.0):
        # ease zoom first so crop size is current
        self.zoom += (self.target_zoom-self.zoom)*min(1.0,self.zoom_smoothing*dt_frames)
        if abs(self.target_zoom-self.zoom) < 0.001: self.zoom=self.target_zoom
        cx, cy = self.center
        dx, dy = mouse_x-cx, mouse_y-cy
        if abs(dx) > self.deadzone: cx += dx*min(1.0,self.smoothing*dt_frames)
        if abs(dy) > self.deadzone: cy += dy*min(1.0,self.smoothing*dt_frames)
        self.center = self._clamp_center(cx, cy)
        return self.crop_rect()
    def crop_rect(self):
        cw, ch = self.crop_size()
        cx, cy = self._clamp_center(*self.center)
        return {"x": cx-cw/2, "y": cy-ch/2, "w": cw, "h": ch, "zoom": self.zoom,
                "fully_covered": 0 <= cx-cw/2 and cx+cw/2 <= self.source_w+1e-9
                                 and 0 <= cy-ch/2 and cy+ch/2 <= self.source_h+1e-9}
