"""Hero overlay template (Dave lock 2026-12-19 21:11 EST: "template this overlay
so you don't forget... now you're starting to get clean").
Overlay is clean; background MUST be real moving video. A pulsating still
(Ken Burns / camera push on a plate) fails the motion gate (Dave 21:10 EST).
Dependency-free spec + validator + deterministic frame plan."""
import re
from dataclasses import dataclass

CANVAS=(1080,1920); FPS=30
SAFE={"left":56,"right":56,"top":64,"bottom":100}  # px, 9:16
COLORS={"masthead":(0,255,160),"accent":(0,255,160),"gold":(255,210,90),
        "white":(255,255,255),"bg":(3,6,10),"particle":(0,255,170)}
FONTS={"display":"BarlowCondensed-ExtraBold.ttf","mono_bold":"JetBrainsMono-Bold.ttf",
       "mono":"JetBrainsMono-Regular.ttf"}
# element geometry lifted verbatim from nougenstream-hero/render.py (approved look)
GEOMETRY={
 "masthead":{"x":56,"y":64,"size":54,"text":"NOU GEN NEWS"},
 "slug":{"x":56,"y":126,"size":26},                      # e.g. REVOICED · MISTER WHO
 "headline":{"x":56,"y_big":210,"size_big":150,"y_small":180,"size_small":104,
             "shrink_at_s":3.0,"wipe_s":0.45,"stagger_s":0.18,"max_words":4,"max_lines":2},
 "rule":{"x":56,"w":220,"h":10},
 "sub":{"size":34,"dy":44},                              # mono gold, under rule
 "karaoke":{"x":56,"y":1460,"size":76,"window":7,"current":"gold","wrap_x":1024,"line_h":88},
 "telemetry":{"segments":28,"x":56,"y":1780,"seg_w":24,"seg_h":12,"pitch":34},
 "credit":{"x":56,"y":1820,"size":25},                    # provenance line, always
 "gradient":{"bottom_from":1150,"top_to":420,"max_alpha":215},
 "particles":{"count":90,"rise_px_s":60},
 "finish":{"grain":"noise=alls=6:allf=t","vignette":"vignette=PI/5",
           "color":1.12,"contrast":1.06},
}
MOTION_RULE="background must be real moving video (generated/pull licensed B-roll); still plate + push/pulse = FAIL"

_MONEY=re.compile(r"[$€£]\s?\d|\b\d[\d,.]*\s?(?:k\s)?(?:dollars|bucks|usd)\b",re.I)
_EARNINGS=re.compile(r"(?:/|\bper\s|\ban?\s|\bevery\s|\beach\s)\s*(?:hour|day|week|month|year|mo|yr)\b|"
                     r"\bguarantee|\bpassive income\b|\b(?:daily|weekly|monthly)\b",re.I)
def is_earnings_claim(text):
    """A money amount next to a rate or a guarantee ("$5,000/day"). A plain
    amount in a news line ("fined $5 billion") is not one."""
    return bool(_MONEY.search(text) and _EARNINGS.search(text))

@dataclass
class OverlaySpec:
    headline:str; sub:str; script:str; credit:str
    slug:str="REVOICED · MISTER WHO"
    background_kind:str="video"   # video | still
    estimated_lock:bool=False     # money claims: ESTIMATED on screen + split in caption
    def validate(self):
        errs=[]
        if self.background_kind!="video": errs.append(MOTION_RULE)
        if len(self.headline.replace("\n"," ").split())>GEOMETRY["headline"]["max_words"]:
            errs.append("headline >4 words (packaging law)")
        if len(self.headline.split("\n"))>GEOMETRY["headline"]["max_lines"]:
            errs.append("headline >2 lines runs into the rule and sub")
        if not self.credit.strip(): errs.append("provenance credit required")
        claim=is_earnings_claim(" ".join((self.headline,self.sub,self.script)))
        if (self.estimated_lock or claim) and "ESTIMATED" not in self.sub:
            errs.append("estimated_lock requires ESTIMATED in sub" if self.estimated_lock
                        else "earnings claim requires ESTIMATED in sub")
        if not self.script.split(): errs.append("script required for karaoke")
        return errs
    def frame_plan(self,t,dur):
        """Deterministic overlay state at time t (seconds)."""
        p=min(1,max(0,t/dur)) if dur else 0
        words=self.script.split(); wi=min(len(words)-1,int(p*len(words))) if words else 0
        lo=max(0,wi-3); chunk=words[lo:wi+4]
        big=t<GEOMETRY["headline"]["shrink_at_s"]
        return {"t":round(t,3),"progress":round(p,4),
          "headline_size":150 if big else 104,"headline_y":210 if big else 180,
          "headline_reveal":[round(min(1,max(0,(t-j*0.18)/0.45)),3)
                             for j in range(len(self.headline.split("\n")))],
          "karaoke":{"window":chunk,"current_index":wi-lo if chunk else None,
                     "current_word":words[wi] if words else None},
          "telemetry_lit":sum(1 for k in range(28) if k/28<p)}
def template_packet(spec):
    return {"canvas":CANVAS,"fps":FPS,"safe":SAFE,"colors":COLORS,"fonts":FONTS,
            "geometry":GEOMETRY,"motion_rule":MOTION_RULE,
            "errors":spec.validate(),"ready":not spec.validate()}
