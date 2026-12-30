"""Offline, candidate-only book launch plan. No external IO except CLI input."""
from dataclasses import asdict

from .club import SpoilerClub
from .companion import CompanionItem, CompanionPlaylist
from .experiment import ExperimentTracker
from .funnel import ChapterPreviewFunnel, LeadMagnet
from .visual import SceneBeat, VisualAudiobookPlanner


def build_plan(spec):
    # Reject unknown fields, especially reader identities/contact lists.
    allowed = {"book", "source_ref", "preview_chapters", "magnet",
               "total_chapters", "segment", "companions", "beats", "variants"}
    if not isinstance(spec, dict) or spec.keys() - allowed:
        raise ValueError("invalid planning fields")
    if not isinstance(spec["source_ref"], str) or not spec["source_ref"].strip():
        raise ValueError("source reference required")
    book = spec["book"]
    if not isinstance(book, str) or not book.strip():
        raise ValueError("book title required")
    total = spec["total_chapters"]
    if type(total) is not int or not 1 <= total <= 10000:
        raise ValueError("invalid total chapters")
    funnel = ChapterPreviewFunnel(book, spec["preview_chapters"], LeadMagnet(**spec["magnet"]))
    if max(funnel.preview_chapters) > total or (
        funnel.magnet.kind == "next-chapter" and max(funnel.preview_chapters) == total
    ):
        raise ValueError("offer exceeds known chapter count")
    segment = spec.get("segment", 15)
    if type(segment) is not int or segment < 1:
        raise ValueError("invalid segment")
    club = SpoilerClub(total, segment=segment)
    playlist = CompanionPlaylist(book)
    visual = VisualAudiobookPlanner(book)
    for item in spec.get("companions", []):
        c = CompanionItem(**item)
        if c.spoiler_through_chapter > total:
            raise ValueError("companion spoiler exceeds known chapters")
        playlist.add(c)
    for beat in spec.get("beats", []):
        b = SceneBeat(**beat)
        if type(b.chapter) is not int or not 1 <= b.chapter <= total:
            raise ValueError("beat outside known chapters")
        visual.add(b)
    exp = ExperimentTracker(book)
    for v in spec.get("variants", []):
        exp.add_variant(**v)
    return {
        "status": "candidate-plan", "source_ref": spec["source_ref"], "book": book,
        "preview": {"chapters": list(funnel.preview_chapters), "cta_draft": funnel.cta()},
        "spoiler_rooms": [r.label() for r in club.ranges],
        "companions": [asdict(c) for c in playlist.safe_for(max(funnel.preview_chapters))],
        "visual_plan": {"beats": [asdict(b) for b in visual.beats],
                        "planned_runtime_seconds": visual.runtime_seconds(),
                        "planned_motion_coverage": visual.planned_motion_coverage(),
                        "observed_render_motion": None},
        "experiment": {"verdict": exp.verdict(), "variants": [
            asdict(v) | {"ctr": v.ctr} for v in exp.variants]},
        "release": {"capture_enabled": False, "outreach_enabled": False,
                    "publishing_enabled": False, "canon_mutation_enabled": False,
                    "official_books_placement_verified": False},
    }
