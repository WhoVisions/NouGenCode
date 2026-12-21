"""Document page sequencer. Pages are payloads; rasterizing a PDF is a
surface concern — this module owns order, navigation, and size math."""

def points_to_pixels(points, dpi=150):
    return points * dpi / 72.0

class Document:
    def __init__(self, pages, page_size_pt=(612, 792), dpi=150):
        self.pages = list(pages); self.page_size_pt = page_size_pt
        self.dpi = dpi; self.index = 0

    @property
    def current(self):
        return self.pages[self.index] if self.pages else None

    @property
    def pixel_size(self):
        return tuple(round(points_to_pixels(p, self.dpi)) for p in self.page_size_pt)

    def next(self):
        self.index = min(len(self.pages)-1, self.index+1); return self.current
    def prev(self):
        self.index = max(0, self.index-1); return self.current
    def goto(self, i):
        self.index = max(0, min(len(self.pages)-1, i)); return self.current
    def scroll(self, delta):
        return self.next() if delta > 0 else self.prev() if delta < 0 else self.current
    def set_dpi(self, dpi):
        self.dpi = dpi; return self.pixel_size
