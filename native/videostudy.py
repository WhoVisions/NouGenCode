"""Videostudy pipeline knowledge, wired native into the ladder.

Provenance: Dave pasted pipeline summary 2026-12-18 20:55 EST.
Verified live against fleet shards same night: 26278@db1 (lane
built, four tiers), 26757@db1 (PR #67 observe/check/explain),
31066@db6 (PR #69 frames mode), 27303@db1 (NouGenStudy repo).
Remaining refs (26281@db1, 31930@db7, 32353@db7, 39587@db3,
39506@db8, study shards) not individually re-fetched: labeled
reported, not verified here.

Canonical homes (do not duplicate the pipeline, call it):
- nougenai-next backend/ai_news/videostudy.py + agy_video_mcp.py
  + agy-video-router MCP + ~/.nougen/bin/agy-video-drill (phoebus)
- WhoVisions/NouGenStudy standalone (UDCT export targets)
This module is the ladder-side contract: how a study is planned,
grounded, and gated before its rules enter an edit.
"""

PIPELINE = {
    "home": "nougenai-next/backend/ai_news/videostudy.py",
    "companions": ("agy_video_mcp.py", "agy-video-router MCP",
                   "~/.nougen/bin/agy-video-drill (phoebus)"),
    "schema": "nougen-videostudy/0.3",
    "verified_shards": ("26278@db1", "26757@db1", "31066@db6",
                        "27303@db1"),
    "reported_shards": ("26281@db1", "31930@db7", "32353@db7",
                        "39587@db3", "39506@db8", "31610@db6",
                        "32550@db2", "39499@db2", "39663@db7",
                        "39527@db8", "39676@db4", "32875@db6",
                        "34494@db7"),
}

PASSES = (
    ("pass0", "local: yt-dlp 360p proxy, ffmpeg + PySceneDetect "
              "cut detection, burst windows + candidate shots"),
    ("pass0.5", "local triage: frame triplets on Ollama "
                "gemma4:e2b-it-qat"),
    ("pass1", "macro map of the whole video"),
    ("pass2a", "observe: timestamped evidence units "
               "(cuts/text/motion/audio/layout)"),
    ("check", "check_evidence verifies cut timestamps against "
              "Pass 0 ffmpeg output"),
    ("pass2", "explain: every claim cites evidence units"),
)

EVIDENCE_KINDS = ("cut", "text", "motion", "audio", "layout")
PRECISE_FIGURES = ("frame count", "milliseconds", "pixel offset",
                   "easing curve", "hex color")

def study_plan(source, mode="frames"):
    """Plan a study run. Frames mode = free vision fallthrough,
    no waiting on Gemini keys or agy credits."""
    if not source.strip():
        raise ValueError("study needs a source")
    if mode not in ("frames", "gemini", "local"):
        raise ValueError(f"unknown mode {mode}")
    plan = {"source": source, "mode": mode,
            "passes": [p for p, _ in PASSES],
            "schema": PIPELINE["schema"],
            "rule": "observation separated from explanation"}
    if mode == "frames":
        plan["frames"] = {"per_window": 12, "px": 512,
                          "models": ("google/gemma-4-31b-it",
                                     "nvidia/nemotron-3.5-super-vl-120b-a12b"),
                          "fallthrough_on": ("429", "empty"),
                          "keys": "Keymaker OpenRouter/NVIDIA",
                          "caveats": ("free tiers rate-limit onto NVIDIA",
                                      "no audio/easing visibility",
                                      "only cut units locally verifiable; "
                                      "text/layout unchecked")}
    return plan

def ground_claims(claims):
    """Schema 0.3 gate: claim = {text, citations:[unit ids],
    precise: bool}. Precise figure without citation = unverified,
    dropped by to_rules. Returns kept/dropped with reasons."""
    kept, dropped = [], []
    for c in claims:
        cites = c.get("citations") or []
        if c.get("precise") and not cites:
            dropped.append({**c, "reason":
                            "precise figure, no evidence citation: "
                            "unverified, dropped"})
        elif not cites:
            dropped.append({**c, "reason":
                            "no evidence citation (Pass 2 requires)"})
        else:
            kept.append(c)
    return {"kept": kept, "dropped": dropped,
            "rule": "observe first, check against cuts, "
                    "then explain with citations",
            "audit": "--ground flag re-audits study JSON in place"}

UDCT_TARGETS_REPORTED = ("FCPXML v1.10", "OTIO Timeline.1",
                         "CMX3600 EDL", "OpenCLAP YAML")
def export_targets():
    """NouGenStudy v0.6.0 reported 17 UDCT targets; four named
    in Dave's summary, rest not enumerated here (unknown, not
    invented). Plus AKS keyframes, TASKER candidates, ShotBench
    continuity — reported, shards 39587@db3/39506@db8."""
    return {"repo": "WhoVisions/NouGenStudy", "version_reported": "0.6.0",
            "targets_named": list(UDCT_TARGETS_REPORTED),
            "targets_total_reported": 17,
            "basis": "reported 2026-12-18, not re-verified live"}

MOTION_PRESETS_REPORTED = ("card fly-outs", "accelerating montages",
                           "four-frame cascades")
def ladder_hook():
    """Where videostudy feeds the edit ladder: study -> grounded
    rules -> template_from_past/editloop gates. Ten-video Nov 1
    batch absorbed into ai_news renderer PRs 30-41 (reported)."""
    return {"feeds": ("template_from_past", "self_watch_gate",
                      "style_blend"),
            "presets_reported": list(MOTION_PRESETS_REPORTED),
            "rule": "no study rule enters an edit ungrounded"}
