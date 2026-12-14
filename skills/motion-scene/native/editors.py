"""Free-editor landscape invariants: qualify (no watermark, no time limit,
HD-4K export), rank by features vs learning curve, pick by platform/skill."""
from dataclasses import dataclass, field

@dataclass
class Editor:
    name: str; rank: int; platforms: tuple; since: int
    watermark_free: bool=True; time_limit: bool=False; max_export: str="4K"
    learning_curve: str="moderate"   # low|moderate|steep
    features: tuple=(); transition_gesture: str=""; notes: str=""
    @property
    def qualifies(self):
        return self.watermark_free and not self.time_limit and self.max_export in ("HD","1080p","4K")
    def disqualifiers(self):
        d=[]
        if not self.watermark_free: d.append("branded watermark")
        if self.time_limit: d.append("time limit")
        if self.max_export not in ("HD","1080p","4K"): d.append(f"export capped {self.max_export}")
        return d

EDITORS=[
 Editor("VSDC",5,("windows",),2011,learning_curve="moderate",
   features=("effects","transitions","motion_tracking","slideshow","screen_capture","video_capture"),
   notes="nonlinear, Premiere-like; launch choices blank/slideshow/import/capture"),
 Editor("OpenShot",4,("windows","mac","linux","chromeos"),2008,learning_curve="low",
   features=("effects","transitions","3d_animation","unlimited_layers"),
   transition_gesture="drag transition onto clip end, drag next clip over it, edge-drag to resize",
   notes="beginner; lag on low-spec machines"),
 Editor("Shotcut",3,("windows","mac","linux"),2011,learning_curve="moderate",
   features=("filters","color_correction","compositing","blend_modes"),
   transition_gesture="drag second clip over end of first = crossfade",
   notes="limited transitions; easy multitrack timeline"),
 Editor("Kdenlive",2,("windows","mac","linux"),2008,learning_curve="moderate",
   features=("multitrack","effects","transitions","custom_layout","themes"),
   notes="Shotcut-like with more features; Apple silicon supported"),
 Editor("DaVinci Resolve",1,("windows","mac","linux"),2004,learning_curve="steep",
   features=("fusion_vfx","motion_graphics","fairlight_audio_100plus","color"),
   transition_gesture="overlap clips, drag transition from effects library onto overlap, edge-drag length",
   notes="Hollywood-grade free; Studio $295; steep curve, training videos"),
]
BONUS=[
 Editor("iMovie",0,("mac","ios"),0,learning_curve="low",features=("basic",),notes="barebones, quick simple projects"),
 Editor("Blender VSE",0,("windows","mac","linux"),0,features=("basic",),notes="built into 3D suite"),
 Editor("Clipchamp",0,("browser",),0,watermark_free=False,max_export="480p",
   notes="paywalled features; needs internet; 1080p free but watermark above 480p"),
]

def pick(platform="windows", skill="beginner", needs=()):
    pool=[e for e in EDITORS if e.qualifies and platform in e.platforms]
    if needs:
        pool=[e for e in pool if set(needs)<=set(e.features)] or pool
    if skill=="beginner":
        pool=sorted(pool,key=lambda e:({"low":0,"moderate":1,"steep":2}[e.learning_curve],e.rank))
    else:
        pool=sorted(pool,key=lambda e:e.rank)
    return pool[0] if pool else None

def compare(names=None):
    pool=[e for e in EDITORS+BONUS if not names or e.name in names]
    return [{"name":e.name,"rank":e.rank,"qualifies":e.qualifies,
             "disqualifiers":e.disqualifiers(),"curve":e.learning_curve,
             "platforms":e.platforms,"features":e.features} for e in pool]
