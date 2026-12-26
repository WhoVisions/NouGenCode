"""Tactical neon HUD — native reversal (Dave, 2026-12-20).

Provenance: donor file muse-tactical-neon.html supplied by Dave as
reference ("use this code as ref and reverse native to yourself").
Invariants reversed, donor code not copied/installed, zero external
dependencies. Identity re-pointed to Mister Who / Hotel Visions.

Invariants kept:
  * 16:9 tactical canvas, neon-green primary + purple secondary,
    dark green-black ground, monospace data type, tabular numerals.
  * Header: hash-strip + gradient rule each side, small tracked
    eyebrow labels, glowing two-tone title.
  * Panels: corner brackets, orbiting conic beam on the border,
    tracked panel title + provenance tag on the right.
  * Metric grids, struck-through flat cost vs cached cost, saved
    box with meter. Numbers are data, never baked into the template.
  * Feed lines with > / ▸ markers, chips, blinking cursor, foot-note.
  * Footer: LIVE pulse dot, uptime clock, mirrored audio bars.
  * Lower-third: angled tag + title/sub, snap-in, auto-hide.
  * Bloom slider scales glow. Audio bars: simulated by default and
    labeled SIM; live mic only on explicit user click, never auto.
  * Honesty gates: every panel carries a provenance label; estimated
    numbers must say ESTIMATED; no panel renders without data.
"""
from __future__ import annotations

import html
import re
from dataclasses import dataclass, field

NEON = "#39FF14"
EMERALD = "#00FF87"
MINT = "#B8FFC8"
DIM = "#7CE89B"
PURPLE = "#B26BFF"
GROUND = "#020704"
BLOOM_MIN, BLOOM_MAX = 0.4, 1.7
LOWER_THIRD_MS = 4200
AUDIO_BARS = 18


@dataclass
class Metric:
    label: str
    value: str
    tone: str = ""            # "", "neon", "red", "purple"
    estimated: bool = False


@dataclass
class Panel:
    title: str
    provenance: str           # required: source/date/ESTIMATED label
    metrics: list = field(default_factory=list)
    feed: list = field(default_factory=list)
    chips: list = field(default_factory=list)
    foot_note: str = ""
    meter_pct: float | None = None
    meter_label: str = ""

    def validate(self) -> list[str]:
        errs = []
        if not self.title.strip():
            errs.append("panel title required")
        if not re.search(r"[^\W_]{2}", str(self.provenance)):
            errs.append(f"{self.title}: provenance label required — no fake numbers")
        for m in self.metrics:
            if not (str(m.label).strip() and str(m.value).strip()):
                errs.append(f"{self.title}: a metric needs a label and a value")
        if not any(str(x).strip() for x in [*(m.value for m in self.metrics),
                                            *self.feed, *self.chips]):
            errs.append(f"{self.title}: empty panel refused")
        for m in self.metrics:
            if m.estimated and "ESTIMATED" not in f"{self.provenance} {m.label}".upper():
                errs.append(f"{self.title}/{m.label}: estimated value must say ESTIMATED")
            if m.tone not in ("", "neon", "red", "purple"):
                errs.append(f"{self.title}/{m.label}: unknown tone {m.tone!r}")
        if self.meter_pct is not None and not 0 <= self.meter_pct <= 100:
            errs.append(f"{self.title}: meter_pct out of range")
        return errs


@dataclass
class HudSpec:
    title_a: str = "Muse//"
    title_b: str = "Mister Who"
    eyebrow_left: str = "MISTER WHO // HOTEL VISIONS"
    eyebrow_right: str = "TOKENS · MEMORY · FLEET"
    panels: list = field(default_factory=list)
    footer_text: str = "MUSE//MISTER WHO"
    lower_tag: str = "MISTER WHO"
    lower_title: str = ""
    lower_sub: str = ""
    bloom: float = 1.0
    audio_mode: str = "sim"   # "sim" default; "mic" only via user click in page

    def validate(self) -> list[str]:
        errs = []
        if not self.panels:
            errs.append("at least one panel required")
        if len(self.panels) > 4:
            errs.append("tactical grid holds at most 4 panels (2x2)")
        if not BLOOM_MIN <= self.bloom <= BLOOM_MAX:
            errs.append(f"bloom {self.bloom} outside {BLOOM_MIN}-{BLOOM_MAX}")
        if self.audio_mode not in ("sim", "mic"):
            errs.append(f"unknown audio_mode {self.audio_mode!r}")
        for p in self.panels:
            errs += p.validate()
        return errs


def cache_savings(total_in: int, cached_in: int, fresh_rate=1.25,
                  cache_rate=0.15) -> dict:
    """Cache math, labeled estimated. Rates per million tokens."""
    if total_in <= 0 or not 0 <= cached_in <= total_in:
        raise ValueError("cached must be within total input")
    fresh = total_in - cached_in
    flat = total_in / 1e6 * fresh_rate
    cost = fresh / 1e6 * fresh_rate + cached_in / 1e6 * cache_rate
    saved = flat - cost
    return {
        "total": total_in, "cached": cached_in, "fresh": fresh,
        "cached_share_pct": round(100 * cached_in / total_in, 2),
        "flat_cost": round(flat, 2), "cached_cost": round(cost, 2),
        "saved": round(saved, 2),
        "saved_pct": round(100 * saved / flat, 1) if flat else 0.0,
        "label": "ESTIMATED",
    }


def _e(s) -> str:
    return html.escape(str(s), quote=True)


def _panel(p: Panel) -> str:
    metrics = "".join(
        f'<div><div class="k">{_e(m.label)}</div>'
        f'<div class="v {_e(m.tone)}">{_e(m.value)}</div></div>'
        for m in p.metrics)
    chips = "".join(f'<span class="chip">{_e(c)}</span>' for c in p.chips)
    feed = "".join(f"<div>{_e(line)}</div>" for line in p.feed)
    meter = ""
    if p.meter_pct is not None:
        meter = (f'<div class="saved"><div class="k">{_e(p.meter_label)}</div>'
                 f'<div class="meter"><i style="width:{p.meter_pct:.1f}%"></i>'
                 f"</div></div>")
    foot = f'<div class="foot">{_e(p.foot_note)}</div>' if p.foot_note else ""
    return (
        '<section class="panel"><span class="c tl"></span><span class="c tr">'
        '</span><span class="c bl"></span><span class="c br"></span>'
        f'<div class="pt"><span>[ {_e(p.title)} ]</span>'
        f"<span>{_e(p.provenance)}</span></div>"
        + (f'<div class="nums">{metrics}</div>' if metrics else "")
        + meter
        + (f'<div class="feed">{chips}{feed}</div>' if chips or feed else "")
        + foot + "</section>")


_CSS = """
@property --beam{syntax:"<angle>";initial-value:0deg;inherits:false}
@keyframes orbit{to{--beam:360deg}}
@keyframes snap{0%{opacity:0;transform:translateY(26px) scale(.96)}68%{opacity:1;transform:translateY(-3px) scale(1.01)}100%{opacity:1;transform:none}}
@keyframes blink{0%,49%{opacity:1}50%,100%{opacity:0}}
@keyframes pulse{0%,100%{opacity:1}50%{opacity:.35}}
*{box-sizing:border-box}body{margin:0;padding:16px;background:#020704;color:#e6ffe9;font-family:ui-monospace,Consolas,monospace}
.hud{--neon:#39FF14;--mint:#B8FFC8;--dim:#7CE89B;--purple:#B26BFF;--bloom:1;max-width:1280px;margin:auto}
.bar{display:flex;flex-wrap:wrap;gap:10px;justify-content:space-between;background:#07150b;border:1px solid rgba(57,255,20,.35);border-radius:12px;padding:10px 14px;font-size:12px;margin-bottom:12px}
button{background:#0A451B;color:var(--neon);border:1px solid rgba(57,255,20,.6);border-radius:6px;padding:5px 10px;font:inherit;font-weight:700;cursor:pointer}
.canvas{position:relative;aspect-ratio:16/9;min-width:900px;border:1px solid rgba(57,255,20,.45);border-radius:12px;padding:12px;display:flex;flex-direction:column;gap:10px;overflow:hidden;background:radial-gradient(ellipse 65% 45% at 50% 0,rgba(57,255,20,.16),transparent 65%),radial-gradient(ellipse 55% 40% at 50% 100%,rgba(178,107,255,.12),transparent 65%),linear-gradient(#040D07,#020704)}
header{display:flex;align-items:center;gap:14px;height:46px}.side{flex:1}
.line{height:2px;background:linear-gradient(90deg,var(--neon),transparent)}
.r .line{background:linear-gradient(270deg,var(--purple),transparent)}
.hash{width:64px;height:7px;background:repeating-linear-gradient(125deg,var(--neon) 0 5px,transparent 5px 10px)}
.hash.p{background:repeating-linear-gradient(55deg,var(--purple) 0 5px,transparent 5px 10px)}
.row{display:flex;align-items:center;gap:8px}.side small{display:block;color:rgba(124,232,155,.75);font-size:9px;letter-spacing:.18em;margin-top:4px}
.l small{text-align:right}
h1{margin:0;font:900 28px system-ui,sans-serif;color:#6BFF95;text-shadow:0 0 calc(8px*var(--bloom)) rgba(57,255,20,.85),0 0 calc(22px*var(--bloom)) rgba(178,107,255,.5);white-space:nowrap}
h1 em{font-style:normal;color:var(--purple)}
.grid{flex:1;display:grid;grid-template-columns:1fr 1fr;gap:12px;min-height:0}
.panel{position:relative;background:rgba(5,16,9,.88);border:1px solid rgba(57,255,20,.42);box-shadow:inset 0 0 18px rgba(0,255,135,.08),0 0 calc(12px*var(--bloom)) rgba(57,255,20,.16);padding:12px;display:flex;flex-direction:column}
.panel:before{content:"";position:absolute;inset:-1px;padding:1.5px;pointer-events:none;background:conic-gradient(from var(--beam),transparent 0,rgba(57,255,20,.85) 36deg,#E8FFE8 48deg,transparent 130deg,transparent 255deg,rgba(178,107,255,.6) 295deg,transparent 360deg);-webkit-mask:linear-gradient(#000 0 0) content-box,linear-gradient(#000 0 0);-webkit-mask-composite:xor;mask-composite:exclude;animation:orbit 6s linear infinite}
.c{position:absolute;width:12px;height:12px;filter:drop-shadow(0 0 5px var(--neon))}
.tl{top:-1px;left:-1px;border-top:2px solid var(--neon);border-left:2px solid var(--neon)}
.tr{top:-1px;right:-1px;border-top:2px solid var(--neon);border-right:2px solid var(--neon)}
.bl{bottom:-1px;left:-1px;border-bottom:2px solid var(--neon);border-left:2px solid var(--neon)}
.br{bottom:-1px;right:-1px;border-bottom:2px solid var(--neon);border-right:2px solid var(--neon)}
.pt{font-size:10.5px;font-weight:700;letter-spacing:.12em;color:var(--dim);border-bottom:1px solid rgba(57,255,20,.25);padding-bottom:6px;margin-bottom:8px;display:flex;justify-content:space-between}
.nums{display:grid;grid-template-columns:repeat(auto-fit,minmax(90px,1fr));gap:8px;margin-bottom:8px}
.k{font-size:8.5px;color:rgba(124,232,155,.8)}.v{font-size:14px;font-weight:700;color:var(--mint);font-variant-numeric:tabular-nums}
.v.neon{color:var(--neon)}.v.red{color:#FF5E5E;text-decoration:line-through}.v.purple{color:var(--purple)}
.saved{background:rgba(57,255,20,.1);border:1px solid rgba(57,255,20,.45);border-radius:4px;padding:6px}
.meter{height:8px;background:rgba(0,0,0,.5);border:1px solid rgba(57,255,20,.4);border-radius:99px;overflow:hidden;margin-top:4px}
.meter i{display:block;height:100%;background:var(--neon);box-shadow:0 0 8px var(--neon)}
.feed{flex:1;font-size:10.5px;line-height:1.7;color:rgba(184,255,200,.92)}
.foot{font-size:9.5px;color:rgba(124,232,155,.8);border-top:1px solid rgba(57,255,20,.2);padding-top:5px}
.chip{display:inline-block;border:1px solid rgba(178,107,255,.55);color:#D9B8FF;border-radius:99px;padding:1px 8px;margin:2px;font-size:9.5px}
footer{height:34px;border:1px solid rgba(57,255,20,.4);background:rgba(4,17,8,.9);padding:0 12px;display:flex;align-items:center;justify-content:space-between;font-size:10.5px;font-weight:700;letter-spacing:.06em;color:var(--mint);white-space:nowrap}
.fwave{height:20px;width:84px;display:flex;align-items:center;gap:2px}.bar-el{flex:1;border-radius:99px;transition:height .075s}
.dot{display:inline-block;width:8px;height:8px;border-radius:50%;background:#FF3B3B;box-shadow:0 0 8px #FF3B3B;animation:pulse 1.4s infinite;margin-right:6px}
#lt{position:absolute;left:24px;bottom:48px;z-index:40;display:none}#lt.show{display:block;animation:snap .38s cubic-bezier(.16,1,.3,1)}
.lt-in{display:flex;height:54px;min-width:440px}.lt-tag{padding:0 32px 0 20px;display:flex;align-items:center;background:linear-gradient(#137A2A,#05290E);border-right:2px solid var(--neon);clip-path:polygon(0 0,100% 0,calc(100% - 16px) 100%,0 100%);color:var(--neon);font-weight:900;letter-spacing:.18em}
.lt-txt{padding:0 24px 0 16px;display:flex;flex-direction:column;justify-content:center}.lt-txt b{color:#6BFF95}.lt-txt span{font-size:10.5px;color:rgba(184,255,200,.85)}
.blink{animation:blink 1s steps(1) infinite;color:var(--neon)}
"""

_JS = """
const $=id=>document.getElementById(id);
function bars(el,n){const a=[];for(let i=0;i<n;i++){const b=document.createElement('div');b.className='bar-el';b.style.height='4px';b.style.background=i%4?'#39FF14':'#E8FFE8';el.appendChild(b);a.push(b)}return a}
const L=bars($('fw-l'),18),R=bars($('fw-r'),18);
let mic=null,an=null,fd=null,ph=0,busy=false;
const micLabel=s=>$('btn-mic').textContent='Audio Bars: '+s;
function micOff(){if(mic){mic.s.getTracks().forEach(k=>k.stop());mic.ctx.close()}mic=an=fd=null}
$('btn-mic').onclick=async()=>{if(busy)return;if(mic){micOff();micLabel('Sim');return}
busy=true;let s=null;try{s=await navigator.mediaDevices.getUserMedia({audio:true});const ctx=new(window.AudioContext||window.webkitAudioContext)();mic={s,ctx};
an=ctx.createAnalyser();an.fftSize=64;ctx.createMediaStreamSource(s).connect(an);fd=new Uint8Array(an.frequencyBinCount);micLabel('Live Mic')}
catch(e){if(s&&!mic)s.getTracks().forEach(k=>k.stop());micOff();micLabel('Sim (mic unavailable)')}finally{busy=false}};
(function anim(){ph+=.16;const kick=Math.pow(Math.max(0,Math.sin(ph*1.35)),4);if(mic&&an)an.getByteFrequencyData(fd);
const val=(i,n)=>mic&&fd?fd[i%fd.length]/255:Math.min(1,(.25+.55*Math.abs(Math.sin(ph+i*.45))+kick*.55)*Math.max(.2,1-Math.abs(i-(n-1)/2)/(n/1.7)));
L.forEach((b,i)=>b.style.height=Math.max(3,Math.round(val(i,18)*18))+'px');
R.forEach((b,i)=>b.style.height=Math.max(3,Math.round(val(17-i,18)*18))+'px');
requestAnimationFrame(anim)})();
let t;function showLT(){const o=$('lt');if(!o)return;o.classList.remove('show');void o.offsetWidth;o.classList.add('show');clearTimeout(t);t=setTimeout(()=>o.classList.remove('show'),4200)}
$('btn-lt').onclick=showLT;$('btn-lt').hidden=!$('lt');showLT();
$('bloom').oninput=e=>$('hud').style.setProperty('--bloom',(e.target.value/100).toFixed(2));
const start=Date.now();setInterval(()=>{const s=Math.floor((Date.now()-start)/1000);$('clock').textContent='UP '+Math.floor(s/60)+':'+String(s%60).padStart(2,'0')},1000);
"""


def render_html(spec: HudSpec) -> str:
    """Deterministic, self-contained HUD page. Raises on gate failure."""
    errs = spec.validate()
    if errs:
        raise ValueError("; ".join(errs))
    panels = "".join(_panel(p) for p in spec.panels)
    lower = ""
    if spec.lower_title:
        lower = (f'<div id="lt"><div class="panel lt-in">'
                 f'<div class="lt-tag">{_e(spec.lower_tag)}</div>'
                 f'<div class="lt-txt"><b>{_e(spec.lower_title)}</b>'
                 f"<span>{_e(spec.lower_sub)}</span></div></div></div>")
    return f"""<!DOCTYPE html>
<html lang="en"><head><meta charset="UTF-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>{_e(spec.title_a)}{_e(spec.title_b)} — Tactical Neon HUD</title>
<style>{_CSS}</style></head><body>
<div class="hud" id="hud" style="--bloom:{spec.bloom:.2f}">
<div class="bar"><div><b>{_e(spec.title_a)}{_e(spec.title_b)} — Tactical Neon HUD</b>
<span style="color:{NEON}">native · zero external deps · real data, labeled</span></div>
<div><button id="btn-lt">Trigger Lower-Third</button>
<button id="btn-mic">Audio Bars: Sim</button>
<label>Bloom <input id="bloom" type="range" min="40" max="170" value="{round(spec.bloom*100)}"></label></div></div>
<div style="overflow-x:auto"><div class="canvas">
<header><div class="side l"><div class="row"><div class="line" style="flex:1"></div>
<div class="hash"></div></div><small>{_e(spec.eyebrow_left)}</small></div>
<h1>《 {_e(spec.title_a)}<em>{_e(spec.title_b)}</em> 》</h1>
<div class="side r"><div class="row"><div class="hash p"></div>
<div class="line" style="flex:1"></div></div><small>{_e(spec.eyebrow_right)}</small></div></header>
<div class="grid">{panels}</div>
<footer><div class="fwave" id="fw-l"></div>
<div><span style="color:#FF5E5E"><span class="dot"></span>LIVE</span> ·
<span id="clock">UP 0:00</span> · {_e(spec.footer_text)}</div>
<div class="fwave" id="fw-r"></div></footer>
{lower}
</div></div></div>
<script>{_JS}</script></body></html>"""
