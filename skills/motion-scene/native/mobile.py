"""Mobile-editor basics (VN class 1): project modes, proxy import, CTI,
layer stack, split-at-playhead, join transitions, manual export."""
from dataclasses import dataclass, field

PROJECT_MODES=("video_based","music_based")
LAYERS=("video_audio","overlay","text","music_sfx")  # bottom -> top
TOOLS=("filters","trim","fx","split","ai_edit","cutout")
TRANSITIONS=("black","white","zoom1","zoom2","dissolve1","dissolve2")
ANIMATION_PRINCIPLES=("squash_stretch","anticipation","staging","straight_ahead_pose_to_pose",
 "follow_through_overlap","slow_in_slow_out","arc","secondary_action","timing",
 "exaggeration","solid_drawing","appeal")

@dataclass
class Clip:
    name: str; start: float; duration: float
    @property
    def end(self): return self.start+self.duration

@dataclass
class MobileProject:
    mode: str="video_based"
    clips: list=field(default_factory=list)
    overlays: list=field(default_factory=list)
    texts: list=field(default_factory=list)
    music: list=field(default_factory=list)
    cti: float=0.0   # current time indicator (playhead), seconds
    transitions: dict=field(default_factory=dict)  # join index -> name
    def __post_init__(self):
        if self.mode not in PROJECT_MODES: raise ValueError("bad project mode")
    @property
    def duration(self): return sum(c.duration for c in self.clips)
    def import_clip(self, name, duration, source_mb=0):
        """High-quality source is proxied/compressed for smooth playback;
        quality of the export is not lost."""
        clip=Clip(name,self.duration,duration); self.clips.append(clip)
        return {"clip":clip,"proxy":source_mb>50,"proxy_note":"compressed for editing, export full quality"}
    def seek(self, t): self.cti=max(0.0,min(t,self.duration)); return self.cti
    def split_at_cti(self):
        """Split the clip under the playhead into two at the CTI."""
        for i,c in enumerate(self.clips):
            if c.start < self.cti < c.end:
                left=Clip(c.name,c.start,self.cti-c.start)
                right=Clip(c.name,self.cti,c.end-self.cti)
                self.clips[i:i+1]=[left,right]; return (left,right)
        return None
    def delete(self, index):
        removed=self.clips.pop(index); t=0.0
        for c in self.clips: c.start=t; t+=c.duration
        return removed
    def add_transition(self, join_index, name="black"):
        """Transitions live at joins between two clips."""
        if name not in TRANSITIONS: raise ValueError("bad transition")
        if not (0 <= join_index < len(self.clips)-1): raise ValueError("no join there")
        self.transitions[join_index]=name; return name
    def export_settings(self, resolution="1080p", fps=30, manual=True):
        return {"mode":"manual" if manual else "auto","resolution":resolution,"fps":fps,
                "duration_s":self.duration,"destination":"gallery"}
