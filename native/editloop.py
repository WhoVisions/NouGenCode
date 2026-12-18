"""Agent video-editing loop, reversed native.

Provenance: donor transcript Dave sent 2026-12-18 (YouTube
uKhoC9S5zMs, "GPT-6.3 Astra FINALLY Solved Video Editing").
Invariants only; nothing downloaded/subscribed (no Codex, Tela,
Epidemic Sound, ScrapeCreators, RunPod, T3 Code). All model/
product/view claims donor-reported, unverified.
"""
DONOR_CLAIMS_UNVERIFIED = ("GPT-6.3 Astra visual understanding",
    "10M views editing with Astra", "1.5M views three-prompt video",
    "Tela recorder/MCP", "Epidemic Sound MCP",
    "ScrapeCreators API", "RunPod GPU prices",
    "T3 Code multi-model", "Gemini 4 Neon cuts",
    "Claude Opus overlays")

def simple_stack(tools):
    """Start with one tool that edits; elaborate setups are the trap."""
    tools = list(tools)
    return {"ready": bool(tools), "tools": tools,
            "warnings": (["stack bloat: prove one tool first"]
                         if len(tools) > 2 else []),
            "rule": "one subscription-class tool, explore, then add"}

def template_from_past(reference, differences):
    """Past high-quality video is the template. One example worth
    a thousand prompts; name files so they can be referenced."""
    if not reference.strip():
        raise ValueError("template needs a named reference video")
    return {"reference": reference,
            "instruction": "match B-roll, format, subtitles of reference",
            "differences": list(differences),
            "rule": "one example worth a thousand prompts; "
                    "name every video for later reference"}

def self_watch_gate(version, score, threshold=85, labeled_frames=()):
    """Agent watches own edit, scores, loops until gate passes.
    Show work: labeled frames for every change V(n)->V(n+1)."""
    if not 0 <= score <= 100:
        raise ValueError("score 0-100")
    if not 85 <= threshold <= 90:
        raise ValueError("donor gate band is 85-90")
    passed = score >= threshold
    return {"version": version, "score": score,
            "threshold": threshold, "passed": passed,
            "next": "ship" if passed else f"watch V{version}, "
                    f"judge space/edges, render V{version+1}",
            "show_work": list(labeled_frames),
            "warnings": ([] if labeled_frames else
                         ["no labeled frames: show work or it "
                          "did not happen"])}

def chunk_recording(chunks, restart_index=None):
    """Record in chunks; restart only the bad segment, keep rest."""
    chunks = list(chunks)
    if restart_index is not None and not 0 <= restart_index < len(chunks):
        raise ValueError("restart index out of range")
    kept = [c for i, c in enumerate(chunks) if i != restart_index]
    return {"kept": kept, "restart": restart_index,
            "rule": "film successful chunks only; less cutting later",
            "referenceable": True}

MEDIA_SOURCES = ("human-audio", "human-content", "generative")
def media_access(sources):
    """Three media doors: human audio, human content, generative.
    Rights/labels stay a gate, scraping is not a license."""
    bad = [s for s in sources if s not in MEDIA_SOURCES]
    if bad:
        raise ValueError(f"unknown media source {bad}")
    missing = [s for s in MEDIA_SOURCES if s not in sources]
    return {"sources": list(sources), "missing": missing,
            "ready": not missing,
            "rule": "human first, generative fills gaps; "
                    "rights checked per asset"}

def style_blend(references, own_direction=""):
    """Creator styles as Lego blocks: blend, iterate, then make
    it yours. Reference analysis != permission to impersonate."""
    if not references:
        raise ValueError("style blend needs references")
    return {"references": list(references),
            "own_direction": own_direction,
            "ready": bool(own_direction.strip()),
            "rule": "blend blocks, add own direction, "
                    "ship a style not a copy"}

def render_plan(frames, local_hours, rented_hours=None,
                percentile=80, hourly_usd=None):
    """3D render: rent speed by percentile, split frames across
    GPUs. Prices donor-reported; pass your own rate card."""
    if frames <= 0 or local_hours <= 0:
        raise ValueError("frames and local hours positive")
    plan = {"frames": frames, "local_hours": local_hours,
            "percentile_speed": percentile,
            "rule": "rent the percentile you need, split frames"}
    if rented_hours:
        plan["speedup"] = round(local_hours / rented_hours, 1)
        plan["rented_hours"] = rented_hours
        plan["cost_usd"] = (round(rented_hours * hourly_usd, 2)
                            if hourly_usd else None)
        plan["cost_basis"] = ("tenant rate card" if hourly_usd
                              else "unknown: no rate card, "
                                   "donor prices unverified")
    return plan

MODEL_ROLES = ("visual-understanding", "overlays", "cuts",
               "subtitles", "animation", "sound")
def model_council(assignments):
    """Many models at once, role split, delegate and discuss:
    visual / overlays / cuts are different strengths."""
    bad = [r for r in assignments if r not in MODEL_ROLES]
    if bad:
        raise ValueError(f"unknown role {bad}")
    return {"assignments": dict(assignments),
            "ready": len(assignments) >= 2,
            "rule": "assign by strength, models discuss, "
                    "one renders the new version",
            "claims_basis": "role strengths donor-reported, "
                            "unverified"}

def loop_budget(scores, threshold=85, max_versions=5):
    """Tightened gate: cap versions, detect regression, stop
    burning renders when scores plateau below the gate."""
    if not scores:
        raise ValueError("loop needs at least one scored version")
    if max_versions < 1:
        raise ValueError("max_versions positive")
    for s in scores:
        if not 0 <= s <= 100:
            raise ValueError("score 0-100")
    best = max(scores)
    regressed = len(scores) > 1 and scores[-1] < scores[-2]
    plateau = (len(scores) >= 3 and best < threshold
               and max(scores[-3:]) - min(scores[-3:]) <= 2)
    if best >= threshold:
        verdict = "ship best version"
    elif len(scores) >= max_versions:
        verdict = "budget spent: human taste call, no more renders"
    elif plateau:
        verdict = "plateau below gate: change template/direction, not another render"
    elif regressed:
        verdict = "regressed: revert to best version before iterating"
    else:
        verdict = "iterate"
    return {"versions": len(scores), "best": best,
            "threshold": threshold, "regressed": regressed,
            "plateau": plateau, "verdict": verdict}

def edit_packet(reference, differences, tools, sources,
                assignments, own_direction=""):
    """One ready/not-ready packet joining every gate; missing
    pieces named, never silently waived."""
    parts = {
        "stack": simple_stack(tools),
        "template": template_from_past(reference, differences),
        "media": media_access(sources),
        "council": model_council(assignments),
        "style": style_blend([reference], own_direction),
    }
    blockers = []
    if not parts["stack"]["ready"]:
        blockers.append("no editing tool")
    if not differences:
        blockers.append("no differences named: template copy risk")
    if parts["media"]["missing"]:
        blockers.append(f"media doors missing {parts['media']['missing']}")
    if not parts["council"]["ready"]:
        blockers.append("council needs >=2 roles assigned")
    if not parts["style"]["ready"]:
        blockers.append("no own direction: style is a copy")
    return {"ready": not blockers, "blockers": blockers,
            "parts": parts}
