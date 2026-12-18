"""Agent-edits-my-video test harness: planted pause, planted mistake,
planted callouts, punch-ins; grade the edit A-F against what was planted."""
from dataclasses import dataclass, field
import re

@dataclass
class PlantedTest:
    kind: str          # pause|mistake|callout
    at_s: float
    detail: str=""
    def check(self, edit):
        if self.kind=="pause":
            return not any(g["start"]<=self.at_s<g["end"] and g["end"]-g["start"]>1.0
                           for g in edit.get("gaps",[]))
        if self.kind=="mistake":
            text=" ".join(edit.get("transcript",[])).lower()
            return text.count(self.detail.lower())<=1
        if self.kind=="callout":
            return any(self.detail.lower() in c["text"].lower() for c in edit.get("callouts",[]))
        return False

def detect_callouts(segments, triggers=("free","subscribers","tutorial","subscribe","important")):
    """Callouts when something important is mentioned: numbers, offers, CTAs."""
    out=[]
    for s in segments:
        t=s.text.lower()
        if any(k in t for k in triggers) or re.search(r"\d[\d,]*",s.text):
            out.append({"at_s":s.start,"text":s.text.strip(),"placement":"lower_third"})
    return out

def safe_placement(face_box, callout_box):
    """Never on the forehead/nose: callout must not overlap the face box."""
    fx,fy,fw,fh=face_box; cx,cy,cw,ch=callout_box
    overlap=not (cx+cw<fx or cx>fx+fw or cy+ch<fy or cy>fy+fh)
    return {"ok":not overlap,"fix":"move to lower third" if overlap else None}

def punch_ins(segments, every_s=20.0, scale=1.25):
    """Alternate framing on a cadence so a talking head never sits static."""
    out=[]; last=-every_s
    for s in segments:
        if s.start-last>=every_s:
            out.append({"at_s":s.start,"scale":scale if len(out)%2==0 else 1.0}); last=s.start
    return out

def grade(tests, edit):
    results=[{"kind":t.kind,"pass":t.check(edit)} for t in tests]
    score=sum(r["pass"] for r in results)/len(results) if results else 0
    letter="A" if score>=0.9 else "B" if score>=0.75 else "C" if score>=0.6 else "D" if score>=0.4 else "F"
    return {"grade":letter,"score":round(score,3),"results":results,
            "verdict":"post it" if letter in "AB" else "keep editing yourself"}
