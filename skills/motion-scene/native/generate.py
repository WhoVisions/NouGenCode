"""Agentic media generation, reversed native.

Donor: Meta, "Introducing Muse Image and Muse Video" (2026-07-07).
Invariants: generation is an agent loop, not prompt->pixels — classify
what the request needs (search grounding, code-rendered elements,
multi-reference composition, precise edit), route tools, self-refine
by defect scope, and spend test-time compute deliberately (reasoning
and tools compound; best-of-N saturates). Provenance rides with the
output as a seal record.

Surfaces (not owned here): the image/video models themselves, web
search, code execution, and the invisible Content Seal watermark
embedding/detection. This module owns the plan, the policy, the
compute math, the specs, and the seal *metadata record*.
"""
import base64
import hashlib
import json
import math
from dataclasses import dataclass, field

# ---------------------------------------------------------------- plan

NEEDS = ("search-grounding", "code-rendered", "multi-reference",
         "precise-edit", "plain")

_CODE_HINTS = ("qr code", "plot", "chart", "graph", "diagram", "fractal",
               "equation", "formula", "exact text", "spelling", "logo text")
_SEARCH_HINTS = ("today", "current", "latest", "trend", "news", "2026",
                 "real", "actual", "price", "weather", "who won")
_EDIT_HINTS = ("change", "replace", "remove", "restore", "zoom out",
               "make it", "edit", "fix", "clear up")


def classify(prompt, references=0, editing=False):
    """Which agent capabilities a request needs, in route order."""
    p = prompt.lower()
    needs = []
    if any(h in p for h in _SEARCH_HINTS):
        needs.append("search-grounding")
    if any(h in p for h in _CODE_HINTS):
        needs.append("code-rendered")
    if references > 1:
        needs.append("multi-reference")
    if editing or any(h in p for h in _EDIT_HINTS) and references == 1:
        needs.append("precise-edit")
    return needs or ["plain"]


def plan(prompt, references=0, editing=False, compute=1.0):
    """Tool route steps for a request. Grounding and code-rendered
    elements come before generation; refinement always closes."""
    needs = classify(prompt, references, editing)
    steps = []
    if "search-grounding" in needs:
        steps.append({"step": "search", "why": "ground facts/references"})
    if "code-rendered" in needs:
        steps.append({"step": "code-render",
                      "why": "exact element (QR/plot/text) rendered, "
                             "then conditioned on"})
    if "multi-reference" in needs:
        steps.append({"step": "compose-references",
                      "why": f"{references} refs with roles"})
    if "precise-edit" in needs:
        steps.append({"step": "edit", "why": "change only what was asked"})
    else:
        steps.append({"step": "generate", "why": "draft"})
    steps.append({"step": "self-refine", "why": "check draft, fix defects"})
    steps.append({"step": "seal", "why": "provenance record"})
    return {"needs": needs, "steps": steps,
            "compute": allocate_compute(compute)}


# ---------------------------------------------------------- refinement

DEFECT_ACTIONS = {"local": "local-edit", "global": "regenerate",
                  "factual": "tool-call"}


def refine_action(defect_scope):
    """Small detail off -> local edit; composition wrong -> regenerate;
    fact wrong -> reach for a tool (search/code), not another sample."""
    if defect_scope not in DEFECT_ACTIONS:
        raise ValueError(f"unknown defect scope {defect_scope!r}")
    return DEFECT_ACTIONS[defect_scope]


@dataclass
class RefineLoop:
    """Self-refinement with a hard stop: accept when the checker passes,
    escalate scope when the same defect survives, never loop forever."""
    max_iterations: int = 4
    history: list = field(default_factory=list)

    def step(self, defect_scope=None, accepted=False):
        if accepted:
            self.history.append({"action": "accept"})
            return {"action": "accept", "done": True,
                    "iterations": len(self.history)}
        if len(self.history) >= self.max_iterations:
            return {"action": "stop-max-iterations", "done": True,
                    "iterations": len(self.history)}
        action = refine_action(defect_scope or "local")
        # same defect twice running -> widen: local edit becomes regen
        prior = [h for h in self.history if h.get("defect") == defect_scope]
        if defect_scope == "local" and len(prior) >= 1:
            action = "regenerate"
        self.history.append({"defect": defect_scope, "action": action})
        return {"action": action, "done": False,
                "iterations": len(self.history)}


# ------------------------------------------------- test-time compute

def quality_estimate(compute, base=0.0, slope=1.0):
    """Log-linear in total compute (reasoning + visual tokens combined):
    doubling compute adds a constant, it does not double quality."""
    if compute <= 0:
        raise ValueError("compute must be positive")
    return base + slope * math.log2(compute)


def bon_quality(n, ceiling=1.0, rate=0.55):
    """Best-of-N saturates fast: early gains, then flat."""
    if n < 1:
        raise ValueError("n >= 1")
    return ceiling * (1.0 - math.exp(-rate * (n - 1))) if n > 1 else 0.0


def allocate_compute(budget=1.0):
    """Split a compute budget: reasoning + tools + refinement compound,
    so they take the bulk; best-of-N gets a small capped slice."""
    if budget <= 0:
        raise ValueError("budget must be positive")
    return {"reasoning": round(0.45 * budget, 6),
            "tools": round(0.20 * budget, 6),
            "refinement": round(0.25 * budget, 6),
            "best_of_n": round(0.10 * budget, 6),
            "total": budget,
            "quality_estimate": round(quality_estimate(budget), 6)}


def bon_vs_reasoning(budget=8.0):
    """At equal spend, deliberate reasoning beats sampling N drafts."""
    bon = bon_quality(max(1, int(budget)))
    reasoning = quality_estimate(budget, slope=0.35)
    return {"best_of_n_gain": round(bon, 6),
            "reasoning_gain": round(reasoning, 6),
            "winner": "reasoning" if reasoning > bon else "best-of-n"}


# --------------------------------------------- multi-reference compose

REF_ROLES = ("person", "object", "clothing", "style", "environment")


@dataclass
class RefSlot:
    role: str
    ref: str

    def __post_init__(self):
        if self.role not in REF_ROLES:
            raise ValueError(f"role must be one of {REF_ROLES}")


def compose_spec(parts):
    """Ordered interleaved text + reference slots. parts: list of str
    (text) or RefSlot. Returns spec + validation violations."""
    violations, slots, text = [], [], []
    for i, part in enumerate(parts):
        if isinstance(part, RefSlot):
            slots.append({"index": i, "role": part.role, "ref": part.ref})
        elif isinstance(part, str) and part.strip():
            text.append(part)
        else:
            violations.append(f"part {i}: empty or invalid")
    if not slots:
        violations.append("no reference slots")
    if not text:
        violations.append("no text instruction")
    roles = [s["role"] for s in slots]
    return {"slots": slots, "text": " ".join(text), "roles": roles,
            "violations": violations, "ok": not violations}


# ------------------------------------------------------- precise edit

def edit_spec(instruction, target_region, preserve):
    """Change-only-what-was-asked: a target region plus an explicit
    preserve list. An edit with no preserve list is underspecified."""
    violations = []
    if not instruction.strip():
        violations.append("empty instruction")
    if not target_region:
        violations.append("no target region")
    if not preserve:
        violations.append("no preserve list: everything else may drift")
    return {"instruction": instruction, "target": target_region,
            "preserve": list(preserve), "violations": violations,
            "ok": not violations}


# ---------------------------------------------------- provenance seal

SEAL_VERSION = 1


def seal_record(content_bytes, model, timestamp, parent_refs=(),
                prompt=""):
    """Content Seal metadata record. The invisible watermark that
    carries this through crop/compress/screenshot is a surface; the
    record it points at is owned here."""
    return {"version": SEAL_VERSION,
            "content_sha256": hashlib.sha256(content_bytes).hexdigest(),
            "model": model, "timestamp": timestamp,
            "parent_refs": list(parent_refs),
            "prompt_sha256": hashlib.sha256(
                prompt.encode()).hexdigest() if prompt else None,
            "ai_generated": True}


def seal_encode(record):
    raw = json.dumps(record, sort_keys=True).encode()
    return "NGSEAL" + base64.urlsafe_b64encode(raw).decode()


def seal_decode(payload):
    if not payload.startswith("NGSEAL"):
        raise ValueError("not a seal payload")
    record = json.loads(base64.urlsafe_b64decode(payload[6:]))
    if record.get("version") != SEAL_VERSION:
        raise ValueError("unsupported seal version")
    return record


def seal_verify(record, content_bytes):
    return record["content_sha256"] == hashlib.sha256(
        content_bytes).hexdigest()


# ---------------------------------------------------------- video spec

CAMERA_MOVES = ("static", "handheld", "tracking", "pan", "tilt",
                "dolly", "orbit", "top-down-rotate", "pov-walk")


@dataclass
class VideoSpec:
    """One continuous moment: duration, aspect, native audio, count
    locks (exactly N subjects, never duplicated), camera, sync."""
    prompt: str
    duration_s: float = 10.0
    aspect: str = "16:9"
    audio: dict = field(default_factory=lambda: {
        "native": True, "dialogue": "", "foley": "", "music": ""})
    count_locks: dict = field(default_factory=dict)
    camera: str = "static"
    sync_points: list = field(default_factory=list)

    def validate(self):
        v = []
        if not (0 < self.duration_s <= 60):
            v.append("duration out of range")
        if self.aspect not in ("16:9", "9:16", "1:1", "4:3", "3:2"):
            v.append(f"unknown aspect {self.aspect}")
        if self.camera not in CAMERA_MOVES:
            v.append(f"unknown camera move {self.camera}")
        for subject, n in self.count_locks.items():
            if not isinstance(n, int) or n < 1:
                v.append(f"count lock {subject}: must be positive int")
        for sp in self.sync_points:
            if not (0 <= sp.get("at_s", -1) <= self.duration_s):
                v.append("sync point outside duration")
            if not sp.get("audio") or not sp.get("visual"):
                v.append("sync point needs audio + visual")
        return {"ok": not v, "violations": v}

    def render_prompt(self):
        parts = [self.prompt,
                 f"A single continuous ~{self.duration_s:g}-second moment "
                 f"with a clear beginning, turn, and payoff.",
                 f"Camera: {self.camera}. Aspect {self.aspect}."]
        for subject, n in self.count_locks.items():
            parts.append(f"Exactly {n} {subject} in total — the same {n} "
                         f"throughout, never add, remove, or duplicate.")
        a = self.audio
        if a.get("native"):
            bits = [b for b in (a.get("dialogue"), a.get("foley"),
                                a.get("music")) if b]
            if bits:
                parts.append("AUDIO: " + "; ".join(bits) + ".")
        return " ".join(parts)
