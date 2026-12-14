"""AI editing pipeline invariants: four classes, motion-graphics library,
VAD cuts + mistake filtering, layer arrangement, style-anchor + taste
selection, library expansion, once->fix->skill->optimize, compute routing."""
from dataclasses import dataclass, field
import re

def classify(face: bool, long_form: bool):
    return ("face" if face else "faceless") + ("_long" if long_form else "_short")
def sources_needed(face: bool):
    return ["a_roll","source_footage","motion_graphics"] if face else ["source_footage","motion_graphics"]

@dataclass
class GraphicTemplate:
    name: str; kind: str = "emphasis"; keywords: tuple = ()
    def score(self, text):
        t=text.lower(); return sum(1 for k in self.keywords if k.lower() in t)
@dataclass
class MotionLibrary:
    templates: list = field(default_factory=list)
    def add(self, t): self.templates.append(t); return t
    def match(self, text, min_score=1):
        ranked=sorted(((t.score(text),t) for t in self.templates), key=lambda x:-x[0])
        return ranked[0][1] if ranked and ranked[0][0]>=min_score else None
    def expand_plan(self, total=50, agents=5):
        per=total//agents; return [per+(1 if i<total%agents else 0) for i in range(agents)]

@dataclass
class Segment:
    start: float; end: float; text: str = ""
    @property
    def duration(self): return self.end-self.start

def vad_segments(energy, fps=100, threshold=0.05, min_gap_s=0.25, texts=None):
    """energy: per-frame RMS. Speech runs separated by >=min_gap silence."""
    segs=[]; start=None; silent=0
    for i,e in enumerate(energy):
        if e>=threshold:
            if start is None: start=i
            silent=0
        elif start is not None:
            silent+=1
            if silent>=min_gap_s*fps:
                segs.append(Segment(start/fps,(i-silent+1)/fps)); start=None; silent=0
    if start is not None: segs.append(Segment(start/fps,len(energy)/fps))
    if texts:
        for s,t in zip(segs,texts): s.text=t
    return segs

MISTAKE_PHRASES=("i screwed up","let's restart","lets restart","redo that","cut that")
def _norm(t): return re.sub(r"[^a-z0-9 ]","",t.lower()).strip()
def filter_mistakes(segments):
    """Drop explicit screw-ups and the earlier of a repeated take."""
    kept=[]
    for i,s in enumerate(segments):
        if any(p in s.text.lower() for p in MISTAKE_PHRASES): continue
        nxt=segments[i+1] if i+1<len(segments) else None
        if nxt and _norm(s.text) and _norm(s.text)==_norm(nxt.text): continue
        kept.append(s)
    return kept

def arrange(segments, library=None, hook_seconds=3.0):
    """Viewer top-down layers per segment; first hook_seconds get hook footage."""
    plan=[]; t=0.0
    for s in segments:
        g=library.match(s.text) if library else None
        layers=["a_roll"]+(["motion_graphics:"+g.name] if g else [])
        if t<hook_seconds: layers.append("hook_footage")
        plan.append({"start":round(t,3),"end":round(t+s.duration,3),"text":s.text,"layers":layers})
        t+=s.duration
    return plan

@dataclass
class StyleAnchor:
    """Measured style tokens from a reference (never pixel copy), then taste."""
    heading_font: str="serif"; body_font: str="sans"; palette: str="paper"
    glow: str="grain"; card: str="lifted"; facecam_slot: bool=True
    def variants(self, fonts, palettes):
        return [StyleAnchor(f,b,p,self.glow,self.card,self.facecam_slot)
                for f,b in fonts for p in palettes]
    def apply_pick(self, **kw):
        for k,v in kw.items():
            if k=="header_scale": continue
            setattr(self,k,v)
        return self

@dataclass
class AutomateLoop:
    """Do once granular -> fix mistakes -> consolidate skill -> auto-optimize."""
    phase: str="once"; baseline_s: float=0.0; benchmarks: list=field(default_factory=list)
    def advance(self, to, seconds=None):
        order=["once","fix","skill","optimize"]
        if order.index(to)!=order.index(self.phase)+1 and to!=self.phase:
            raise ValueError(f"cannot go {self.phase} -> {to}")
        self.phase=to
        if seconds: self.baseline_s=seconds
        return self.phase
    def benchmark(self, seconds):
        self.benchmarks.append(seconds)
        best=min(self.benchmarks)
        return {"best_s":best,"speedup":(self.baseline_s/best if self.baseline_s and best else None),
                "wall_clock": best<=60}

def compute_route(videos_per_day=2, team=1, budget_month=100.0, local_ok=True):
    """Neocloud per-second vs dedicated VPS vs local, donor figures as inputs."""
    neo_month=videos_per_day*0.35*30*team
    if team>1 or videos_per_day>10:
        return {"route":"dedicated_vps","est_month":64.0,"why":"team/scale queue on one GPU box"}
    if neo_month<=budget_month:
        return {"route":"neocloud","est_month":round(neo_month,2),"why":"per-second, frees local machine"}
    return {"route":"local" if local_ok else "neocloud","est_month":0.0,"why":"cheapest, wait acceptable"}

PUBLISHING={"mode":"manual","why":"auto-publish bins content with API slop pool; manual is minutes"}
MONETIZE={"short_term":"face channels solving a need, news arbitrage",
          "long_term":"forward-deployed editor: automate brands' editing, sell distribution",
          "moat":"perception of effort; zig when everyone zags"}
