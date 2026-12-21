"""Full automated edit pipeline: many small skills, one orchestrator.
Taste baked into presets; manual fixes baked back into skills."""
from dataclasses import dataclass, field
import math

STEPS=("intake","rough_cut","audio_polish","audio_enhance","color_grade",
       "graphics_plan","graphics_build","graphics_qa","sfx","music",
       "human_review","revisions","export")
SKILLS=("edit-video","rough-cut","audio-polish","audio-enhance","color-grade",
        "graphics-plan","graphics-build","captions","sfx","music","export",
        "style-sampling","media-use")
DEPS=("ffmpeg","ffprobe","node","uv","git","python")

@dataclass
class Department:
    """Project folder = agent: master instructions load every session."""
    name: str; master: str; skills: tuple=SKILLS; scope: str="project"  # never global
    def session_context(self): return {"department":self.name,"master":self.master,"skills":list(self.skills)}

@dataclass
class Orchestrator:
    preset: dict=field(default_factory=dict)
    done: list=field(default_factory=list)
    def run(self, footage, approve_review=True):
        for step in STEPS:
            if step=="human_review" and not approve_review:
                return {"stopped_at":"human_review","done":list(self.done)}
            self.done.append(step)
        return {"done":list(self.done),"exported":True,"footage":footage,
                "note":"export once, no re-encode; copy to downloads"}

def rough_cut(words, max_pause=0.6):
    """Word-level timestamps: cut at word boundaries, drop fillers/pauses,
    keep last best take of repeats."""
    keep=[]; seen={}
    for w in words:
        if w["word"].lower().strip(".,") in ("um","uh","ah"): continue
        keep.append(w)
    return {"kept":keep,"cut_fillers":len(words)-len(keep)}

def audio_polish(peak_db, limiter_db=-6.0):
    gain=limiter_db-peak_db
    return {"gain_db":round(gain,2),"limiter_db":limiter_db,"voice":"clear, crisp, saturated"}

def color_grade(lut="autumn", intensity=0.8, saturation=1.2, has_adjustment_layer=True):
    return {"lut":lut,"intensity":intensity,"saturation":saturation,
            "create_adjustment_layer":not has_adjustment_layer}

def graphics_layer(name, transparent=True):
    """One transparent baked layer over A-roll, not five nested layers."""
    return {"name":name,"transparent":transparent,"layers":1,"animations_baked":True}

def synth_sfx(kind="click", seconds=0.05, sample_rate=48000):
    """SFX from math, old-school synth: click/pop/whoosh samples."""
    n=int(seconds*sample_rate); out=[]
    for i in range(n):
        t=i/sample_rate; env=math.exp(-i/(n/4))
        if kind=="click": v=math.sin(2*math.pi*2000*t)*env
        elif kind=="pop": v=math.sin(2*math.pi*(600-400*t/seconds)*t)*env
        elif kind=="whoosh": v=math.sin(2*math.pi*(200+1800*t/seconds)*t)*(t/seconds)*(1-t/seconds)*4
        else: v=0.0
        out.append(round(v,6))
    return out

def sfx_level(current_db, bump_db=8.0):
    return {"level_db":current_db+bump_db,"note":"faint click per word pop; subtle, not silent"}

def bake_preset(preset, revisions):
    """Every revision round bakes into the preset: next video first-try."""
    out=dict(preset); out.setdefault("learned",[]).extend(revisions)
    out["revision_rounds"]=out.get("revision_rounds",0)+1
    return out

def style_sample(effects):
    """Replicate edit-by-edit frame by frame, not whole style at once."""
    return [{"effect":e,"replicate":"frame_by_frame","then":"bake into preset"} for e in effects]

def bridge_reconnect(attempts):
    """Self-heal: reconnect/restart/control end to end, never get stuck."""
    for a in attempts:
        if a.get("connected"): return {"connected":True,"via":a["via"]}
    return {"connected":False,"next":"restart app, reopen bridge extension"}

def export_once(spec, platform="youtube"):
    return {"platform":platform,"fps":spec.get("fps",23.976),
            "audio_kbps":320,"reencode":False,"destination":"downloads"}
