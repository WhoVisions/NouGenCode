"""YouTube Books invariants, reversed natively. Dependency-free.

Provenance: donor transcript 2026-12-30, youtube.com/watch?v=h4LYmHRh9uw.
No donor code copied; strategies re-implemented as pure logic.
"""
from .funnel import ChapterPreviewFunnel, LeadMagnet
from .club import SpoilerClub, ChapterRange
from .companion import CompanionPlaylist, CompanionItem
from .theory import TheoryLedger
from .visual import VisualAudiobookPlanner, SceneBeat
from .arc import ARCRecruiter
from .library import EvergreenLibrary, LibraryEntry
from .experiment import ExperimentTracker, PackagingVariant

__all__ = [
    "ChapterPreviewFunnel", "LeadMagnet", "SpoilerClub", "ChapterRange",
    "CompanionPlaylist", "CompanionItem", "TheoryLedger",
    "VisualAudiobookPlanner", "SceneBeat", "ARCRecruiter",
    "EvergreenLibrary", "LibraryEntry", "ExperimentTracker", "PackagingVariant",
]
