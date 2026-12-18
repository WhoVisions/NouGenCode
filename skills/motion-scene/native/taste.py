"""New-era editing: flashy alone blends in; taste is the moat.
Automate pattern work, keep subjective decisions human, build your fixes."""
from dataclasses import dataclass, field

SHIFTS={
 "flashy_to_taste":"effects are cheap now; ask why it needs flash and which style serves the edit",
 "manual_to_automated":"hand off pattern work; viewers care how it feels, not hours spent",
 "technique_to_eye":"knowing how is common; knowing when/why is rare",
 "live_with_it_to_build_fix":"software friction is now buildable; repeated pain = tool spec",
}
AUTOMATE=("silence_removal","bad_take_removal","filler_removal","masking","noise_removal","subtitles","rough_cut","simple_motion_graphics")
TASTE=("take_choice","pacing","broll_choice","color","music_choice","music_timing","style_per_video")

def task_split(tasks):
    return {"automate":[t for t in tasks if t in AUTOMATE],
            "taste":[t for t in tasks if t in TASTE],
            "unknown":[t for t in tasks if t not in AUTOMATE and t not in TASTE]}

@dataclass
class Take:
    n: int; complete: bool=True; conviction: float=0.5
    emphasis: float=0.5; context_fit: float=0.5
    def score(self):
        if not self.complete: return -1.0
        return round(0.4*self.conviction+0.3*self.emphasis+0.3*self.context_fit,4)
def pick_take(takes):
    """Not always the last take: conviction/emphasis/context decide."""
    viable=[t for t in takes if t.complete]
    return max(viable,key=lambda t:t.score()) if viable else None

def flashy_audit(effects):
    """Each effect needs a why; flash without purpose blends in."""
    flagged=[e["name"] for e in effects if not e.get("why")]
    return {"ok":not flagged,"flagged":flagged,
            "rule":"before flashy, ask why it needs it and what style serves the edit"}

@dataclass
class EditorsEye:
    notes: list=field(default_factory=list)
    def watch(self, video, pacing="", music="", eye_path="", felt=""):
        note={"video":video,"pacing":pacing,"music":music,"eye_path":eye_path,"felt":felt,
              "complete":all([pacing,music,eye_path,felt])}
        self.notes.append(note); return note
    def apply_next_project(self):
        return [n for n in self.notes if n["complete"]]

def friction_to_tool(pains):
    """Repeated workflow pain -> build/adopt a fix, ranked by frequency."""
    ranked=sorted(pains,key=lambda p:-p.get("per_week",0))
    return [{"pain":p["pain"],"action":"build fix" if p.get("per_week",0)>=3 else "adopt existing",
             "per_week":p.get("per_week",0)} for p in ranked]

def editor_tier(technical: float, taste: float):
    if technical<0.4 and taste<0.4: return "replaced_first: neither technical nor taste"
    if taste<0.4: return "struggles: technical only"
    if technical>=0.4 and taste>=0.4: return "compounds: technical + taste, faster with AI"
    return "taste-led: pair with AI for technique"
