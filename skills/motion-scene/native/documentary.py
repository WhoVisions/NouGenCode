"""Netflix-style documentary from one master prompt: intake, topics, script,
beat sheet, packaging, visual sourcing, VO timing, credits, self-check."""
from dataclasses import dataclass, field

CATEGORIES=("empires and wars","true crime","space","nature","money","mysteries")
LANGUAGES=("en","ur","hi")
DEFAULTS={"minutes":1,"aspect":"16:9","tone":"dark and mysterious"}
WORDS_PER_MINUTE=150

@dataclass
class Topic:
    title:str; hook:str; viral_reason:str; visual_strength:float
    def score(self): return round(self.visual_strength,3)

def rank_topics(topics):
    """10 ideas, each title+hook+why viral+visual strength; strongest visuals win ties."""
    return sorted(topics,key=lambda t:(-t.visual_strength,t.title))

def intake(category,language="en",minutes=None,aspect=None,tone=None):
    if category not in CATEGORIES: raise ValueError(f"unknown category {category}")
    if language not in LANGUAGES: raise ValueError(f"unknown language {language}")
    return {"category":category,"language":language,
            "minutes":minutes or DEFAULTS["minutes"],
            "aspect":aspect or DEFAULTS["aspect"],
            "tone":tone or DEFAULTS["tone"]}

def script_budget(minutes):
    """~300 words for 2 minutes of narration."""
    return int(minutes*WORDS_PER_MINUTE)

@dataclass
class Beat:
    sentence:str; on_screen:str; shot:str; keywords:str; source:str=""
    kind:str="archive"  # archive | map | generated
    license:str=""; checked:bool=False

def beat_sheet(sentences,visuals):
    """Every sentence gets what appears, shot type, exact search keywords, source."""
    beats=[]
    for s,v in zip(sentences,visuals):
        beats.append(Beat(s,v["on_screen"],v.get("shot","wide"),
                          v["keywords"],v.get("source",""),
                          v.get("kind","archive"),v.get("license","")))
    return beats

def source_visual(beat,archive_found,map_fits=False):
    """Real archive first, historical map for place, generated illustration last."""
    if archive_found: beat.kind="archive"
    elif map_fits: beat.kind="map"
    else: beat.kind="generated"; beat.license="AI generated"
    return beat.kind

def check_images(beats):
    """Every image checked before use; unchecked beats block the render."""
    return [b for b in beats if not b.checked]

def time_beats(beats,voice_seconds):
    """Confirm the plan: time all beats evenly to the voiceover, synced captions."""
    if not beats: return []
    step=voice_seconds/len(beats)
    return [{"beat":i,"start":round(i*step,3),"end":round((i+1)*step,3),
             "caption":b.sentence} for i,b in enumerate(beats)]

def packaging(topic,voice="deep documentary"):
    return {"titles":[topic.title,f"{topic.title} — The Untold Story"],
            "thumbnail":f"archive photo, bold 3-word text: {topic.hook.split('.')[0][:40]}",
            "description":f"{topic.hook}\n\nCredits below.",
            "tags":["documentary","history",topic.title.lower()],
            "voice_settings":{"voice":voice,"stability":0.5,"similarity":0.75,"style":0.3}}

def credits(beats):
    """Complete credits: where every archive photo came from, license, AI scenes."""
    lines=[]
    for b in beats:
        if b.kind=="generated": lines.append(f"AI generated scene: {b.on_screen}")
        else: lines.append(f"{b.on_screen} — {b.source} ({b.license or 'license to confirm'})")
    return "\n".join(lines)

def self_check(timing,frames_ok,audio_ok):
    """Check timing, frames and audio before handing over."""
    problems=[]
    if not timing: problems.append("no timing plan")
    if timing and any(t["end"]<=t["start"] for t in timing): problems.append("beat timing broken")
    if not frames_ok: problems.append("frames failed check")
    if not audio_ok: problems.append("audio failed check")
    return {"pass":not problems,"problems":problems}
