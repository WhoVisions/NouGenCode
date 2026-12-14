"""Design loop + generation hacks + cost discipline.
Reference -> analyze what makes it brilliant -> critics argue -> agree.
Approve every generated item; sample before commit; draft cheap, finish max."""
from dataclasses import dataclass, field

def analyze_reference(ref):
    """Extract the transferable design DNA, not the pixels."""
    return {"spacing":ref.get("spacing","generous"),"transitions":ref.get("transitions",[]),
            "style":ref.get("style",""),"palette":ref.get("palette",[]),
            "type":ref.get("type",""),"motion":ref.get("motion","")}

@dataclass
class CriticPanel:
    critics: tuple=("spacing","type","motion","brand")
    threshold: float=0.8
    def review(self, scores):
        """Critics argue until all clear threshold; weakest names the fix."""
        failing={c:s for c,s in scores.items() if s<self.threshold}
        return {"agree":not failing,"failing":failing,
                "fix_first":min(failing,key=failing.get) if failing else None}
    def loop(self, rounds):
        for i,scores in enumerate(rounds,1):
            r=self.review(scores)
            if r["agree"]: return {"rounds":i,**r}
        return {"rounds":len(rounds),"agree":False,"failing":rounds[-1] if rounds else {}}

@dataclass
class CharacterSheet:
    subject: str; style: str; views: tuple=("front","side","high_angle")
    def prompt(self):
        return (f"character sheet of {self.subject}, {', '.join(self.views)} views, "
                f"in {self.style} style, consistent design for insertion into motion graphics")

HACKS={
 "second_angle":"AI 45-degree angle at script-chosen beats, no second camera",
 "continuous_graphic":"one continuous motion graphic up to 45s, keyframes every ~5s, no 5-10s take breaks",
 "background_swap":"replace background behind speaker",
 "last_frame":"take final frame of real video, generate onward; subject not looking at camera",
 "gen_overlays":"image/video overlays that show what is being said",
}
def approval_gate(items, approved):
    """Every generated item approved individually before spend."""
    return {"go":[i for i in items if i in approved],
            "hold":[i for i in items if i not in approved]}
def sample_first(total_s, sample_s=60):
    return {"sample_s":min(sample_s,total_s),"commit_after_sample":total_s>sample_s}

def delegate(tasks, director="fable", worker="opus"):
    """Director directs, worker delivers menial in parallel."""
    return [{"task":t["name"],"model":director if t.get("hard") else worker,
             "parallel":not t.get("hard")} for t in tasks]

@dataclass
class AnimationLibrary:
    styles: dict=field(default_factory=dict)
    def save(self,name,style): self.styles[name]=style; return name
    def reuse(self,name): return self.styles.get(name)
    def savings(self, rebuild_cost):
        return {"built_once":len(self.styles),"avoided_rebuild_cost":rebuild_cost*max(0,len(self.styles)-1)}

def cheap_draft(duration_s, keyframe_every_s=5):
    """Storyboard photos first, low-res draft, sign off, then max quality."""
    frames=max(1,int(duration_s//keyframe_every_s))
    return {"storyboard_photos":frames,"draft":"720p","final":"max_quality",
            "order":["photos","approve","draft","approve","final"]}

def model_route(task, prices):
    """Cheapest model that clears the quality bar for the task."""
    need={"menial":0.5,"edit":0.7,"design":0.85,"generation":0.9}.get(task,0.7)
    viable=[(p["price"],name) for name,p in prices.items() if p["quality"]>=need]
    return min(viable)[1] if viable else None
