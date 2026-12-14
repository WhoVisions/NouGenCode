"""Voiceover-in, finished-video-out: brief, cut list, caption/sound rules,
self-check frames, honest mistakes log."""
import re

def fix_yaml_description(text):
    """Unquoted colon in a skill description breaks YAML; quote it, keep words."""
    out=[]
    for line in text.splitlines():
        m=re.match(r'^(\s*description:\s*)(.+:\s.+)$',line)
        if m and not m.group(2).startswith(('"',"'")):
            line=f'{m.group(1)}"{m.group(2)}"'
        out.append(line)
    return "\n".join(out)

def cut_list(segments, weak_markers=("sort of","kind of","maybe","stuff")):
    """Mark every silence, repetition, weak line; keep strongest opening."""
    marks=[]; seen=set()
    for s in segments:
        t=s.text.strip().lower()
        if s.end-s.start>0 and not t: marks.append({"kind":"silence","at":s.start})
        if t in seen: marks.append({"kind":"repetition","at":s.start,"text":s.text})
        seen.add(t)
        if any(w in t for w in weak_markers): marks.append({"kind":"weak","at":s.start,"text":s.text})
    return marks

def caption_chunks(text, max_words=8):
    words=text.split()
    return [" ".join(words[i:i+max_words]) for i in range(0,len(words),max_words)]

def tighten_pauses(gaps, target=0.3):
    return [{"start":g["start"],"new_len":min(g["end"]-g["start"],target)} for g in gaps]

def sound_rules(music_db=-24, voice_db=-14, sfx=("coin","shutter","pop","bell")):
    return {"music":"minimal, no vocals","music_below_voice_db":voice_db-music_db,
            "sfx_limit":len(sfx),"sfx":list(sfx),"match_moment":True}

def frame_check(duration_s, every_s=2.0):
    return [round(t,2) for t in [i*every_s for i in range(int(duration_s//every_s)+1)]]

def mistakes_log(weak_left=True, tracking_marks=True, preview_music=True):
    out=[]
    if weak_left: out.append("weak lines left: no word-level timing, cutting risks voiceover")
    if tracking_marks: out.append("faint tracking marks on stock footage")
    if preview_music: out.append("background music preview quality only")
    return {"mistakes":out,"final_decision":"human watches whole video before publishing"}
