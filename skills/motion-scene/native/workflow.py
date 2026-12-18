"""Modular edit workflow: lock timing + storyboard stills in parallel,
render per-beat clips, notes batch, sound curation, template evolution."""
from dataclasses import dataclass, field

FOLDERS=("raw","references","broll","deliverables")
TOOLS={"hyperframes":"motion graphics engine (code)","faster_whisper":"transcription + word timings",
       "playwright":"screenshot verification","ffmpeg":"cut/crop/join/render"}
STEPS=("setup","rough_cut","storyboard","edit","sound","render")

@dataclass
class Beat:
    n: int; start: float; end: float; text: str=""; stills: int=2
    status: str="storyboard"   # storyboard|approved|rendered|needs_change
    @property
    def duration(self): return self.end-self.start

@dataclass
class EditWorkflow:
    beats: list=field(default_factory=list)
    rough_cut_approved: bool=False
    storyboard_approved: bool=False
    notes: list=field(default_factory=list)  # (second, text)
    template: str="template-1"; template_version: int=1
    def storyboard(self, segments, target_beat_s=11.0):
        """Break transcript segments into beats (~53 per 10 min donor case)."""
        self.beats=[]; cur=None
        for s in segments:
            if cur is None or (s.end-cur.start)>target_beat_s:
                cur=Beat(len(self.beats)+1,s.start,s.end,s.text); self.beats.append(cur)
            else:
                cur.end=s.end; cur.text=(cur.text+" "+s.text).strip()
        return self.beats
    def can_render(self):
        return self.rough_cut_approved and self.storyboard_approved
    def render_plan(self, changed=()):
        if not self.can_render():
            raise ValueError("don't render until rough cut AND storyboard approved")
        todo=[b.n for b in self.beats if b.status!="rendered" or b.n in changed]
        for b in self.beats:
            if b.n in todo: b.status="rendered"
        return {"render_beats":todo,"skip_beats":[b.n for b in self.beats if b.n not in todo],
                "verify":"fresh agent that didn't build it checks rendered frames"}
    def note(self, second, text): self.notes.append((second,text)); return len(self.notes)
    def apply_notes(self):
        """Notes batch: map each to its beat; only those beats re-render."""
        hit=sorted({b.n for sec,_ in self.notes for b in self.beats if b.start<=sec<b.end})
        out={"notes":list(self.notes),"rerender_beats":hit}; self.notes=[]; return out
    def approve_picture(self): return all(b.status=="rendered" for b in self.beats)
    def evolve_template(self, name=None):
        if name: self.template=name
        self.template_version+=1
        return f"{self.template} v{self.template_version}"

def rough_cut_check(segments, max_pause_s=0.6):
    """Flag dead air / filler / lip-sync risks in the rough cut."""
    issues=[]
    for a,b in zip(segments,segments[1:]):
        if b.start-a.end>max_pause_s: issues.append(f"dead air {b.start-a.end:.2f}s at {a.end:.1f}")
    for s in segments:
        if s.text.strip().lower() in ("um","uh","like"): issues.append(f"filler at {s.start:.1f}")
    return issues

def curate_sounds(candidates, keep=15):
    """Yay/nay curation: keep a small approved set, never hundreds."""
    approved=[c for c in candidates if c.get("yay")]
    return {"kept":approved[:keep],"rejected":[c for c in candidates if not c.get("yay")],
            "overflow":approved[keep:]}

def render_path(hardware, target="4k30"):
    gpu=hardware.get("gpu","").lower()
    if "nvidia" in gpu: enc="nvenc"
    elif "apple" in gpu or hardware.get("chip","").startswith("m"): enc="videotoolbox"
    else: enc="cpu"
    return {"encoder":enc,"target":target,
            "warn":"never default CPU when a GPU path exists" if enc!="cpu" else "no GPU path found"}

def variants(hooks=(), recolors=(), trial_hours=48):
    """One body, many bites: hook swaps + recolors for trial reels."""
    outs=[{"hook":h,"recolor":None} for h in hooks]
    outs+=[{"hook":hooks[0] if hooks else None,"recolor":r} for r in recolors]
    return {"variants":outs,"trial_hours":trial_hours,"then":"bump winner, crosspost"}
