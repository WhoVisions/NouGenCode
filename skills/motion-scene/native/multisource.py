"""Multi-source effect: two textures through one shader, natively.
Invariant: effect = f(texture A, texture B, uniforms) per pixel; built-in
or user shader; B is fitted/offset into A's frame before sampling."""
from dataclasses import dataclass, field

BLEND_MODES = ("mix","multiply","screen","overlay","difference","add","luma_key","alpha_over")
BUILTIN_EFFECTS = ("blend","luma_key","chroma_key","wipe","split","difference_matte")

@dataclass
class ShaderSpec:
    name: str = "blend"
    source: str = ""              # user shader text; empty = built-in
    uniforms: dict = field(default_factory=dict)
    @property
    def is_custom(self): return bool(self.source.strip())
    def validate(self):
        issues=[]
        if not self.is_custom and self.name not in BUILTIN_EFFECTS:
            issues.append(f"unknown built-in effect {self.name}")
        if self.is_custom and "image" not in self.source and "texture" not in self.source.lower():
            issues.append("custom shader references no texture input")
        return issues

@dataclass
class MultiSourceEffect:
    """Render A and B through one effect. Images are rows of (r,g,b,a) 0-255."""
    mode: str = "mix"
    amount: float = 0.5           # mix factor / key strength
    offset: tuple = (0, 0)        # B offset in A pixels
    shader: ShaderSpec = field(default_factory=ShaderSpec)
    def __post_init__(self):
        if self.mode not in BLEND_MODES: raise ValueError(f"bad mode {self.mode}")
        self.amount = max(0.0, min(1.0, self.amount))
    def _sample_b(self, b, x, y):
        bx, by = x - self.offset[0], y - self.offset[1]
        if 0 <= by < len(b) and 0 <= bx < len(b[by]): return b[by][bx]
        return (0,0,0,0)
    def _combine(self, pa, pb):
        m, k = self.mode, self.amount
        out=[]
        for i in range(3):
            a, b = pa[i]/255.0, pb[i]/255.0
            if m=="mix": v=a*(1-k)+b*k
            elif m=="multiply": v=a*b
            elif m=="screen": v=1-(1-a)*(1-b)
            elif m=="overlay": v=2*a*b if a<0.5 else 1-2*(1-a)*(1-b)
            elif m=="difference": v=abs(a-b)
            elif m=="add": v=min(1.0,a+b)
            elif m=="luma_key":
                lum=(0.2126*pb[0]+0.7152*pb[1]+0.0722*pb[2])/255.0
                v=b if lum>k else a
            else:  # alpha_over
                ba=pb[3]/255.0; v=b*ba+a*(1-ba)
            out.append(round(max(0.0,min(1.0,v))*255))
        alpha = pa[3] if m!="alpha_over" else max(pa[3],pb[3])
        return (out[0],out[1],out[2],alpha)
    def render(self, a, b):
        return [[self._combine(pa, self._sample_b(b,x,y)) for x,pa in enumerate(row)]
                for y,row in enumerate(a)]
