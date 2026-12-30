import unittest
from ytbooks import (
    ChapterPreviewFunnel, LeadMagnet, SpoilerClub, CompanionPlaylist,
    CompanionItem, TheoryLedger, VisualAudiobookPlanner, SceneBeat,
    ARCRecruiter, EvergreenLibrary, LibraryEntry, ExperimentTracker,
)


class TestFunnel(unittest.TestCase):
    def test_owned_channel_required(self):
        with self.assertRaises(ValueError):
            LeadMagnet("Worksheet", "worksheet", "youtube")

    def test_preview_contiguous_and_capture(self):
        f = ChapterPreviewFunnel("MRI", [1, 2], LeadMagnet("Scene 3", "next-chapter", "email"))
        self.assertTrue(f.capture("Reader@Example.com"))
        self.assertFalse(f.capture("reader@example.com"))  # dedupe
        self.assertIn("chapter 3", f.cta())
        self.assertAlmostEqual(f.conversion(100), 0.01)

    def test_bad_preview(self):
        with self.assertRaises(ValueError):
            ChapterPreviewFunnel("X", [2, 3], LeadMagnet("W", "worksheet", "email"))


class TestClub(unittest.TestCase):
    def test_ranges_and_safe_room(self):
        club = SpoilerClub(79, segment=15)
        self.assertTrue(club.validate_no_overlap())
        self.assertEqual(club.safe_room(20).label(), "Chapters 1-15 (spoilers through 15)")
        self.assertIsNone(club.safe_room(10))


class TestCompanion(unittest.TestCase):
    def test_spoiler_filter_and_gaps(self):
        p = CompanionPlaylist("Styx")
        p.add(CompanionItem("Island map", "map", 0))
        p.add(CompanionItem("Eviction records", "deleted-scene", 12))
        self.assertEqual(len(p.safe_for(5)), 1)
        self.assertIn("family-tree", p.gaps())


class TestTheory(unittest.TestCase):
    def test_leaderboard(self):
        t = TheoryLedger()
        t.add("ana", "the raccoon did it", 40)
        t.add("ana", "chyron saves him", 41)
        t.resolve(0, "confirmed")
        self.assertEqual(t.leaderboard(), [("ana", 1)])
        self.assertEqual(t.open_count(), 1)


class TestVisual(unittest.TestCase):
    def test_still_plate_rejected(self):
        with self.assertRaises(ValueError):
            SceneBeat(1, 60.0, (), "static cover")

    def test_motion_coverage(self):
        p = VisualAudiobookPlanner("MRI")
        p.add(SceneBeat(1, 60.0, ("parallax", "kinetic-caption"), "hotel hall"))
        p.add(SceneBeat(2, 90.0, ("3d-map",), "island"))
        self.assertEqual(p.motion_coverage(), 1.0)
        self.assertEqual(p.runtime_seconds(), 150.0)


class TestARC(unittest.TestCase):
    def test_stages_forward_only(self):
        a = ARCRecruiter("Thesis Vol 1")
        a.add("sam", "prior-book")
        a.advance("sam", "reading")
        with self.assertRaises(ValueError):
            a.advance("sam", "invited")
        self.assertEqual(a.funnel_counts()["reading"], 1)


class TestLibrary(unittest.TestCase):
    def test_reader_share_and_gaps(self):
        lib = EvergreenLibrary()
        lib.add(LibraryEntry("If you liked X", "reader", "cozy-mystery"))
        lib.add(LibraryEntry("My drafting woes", "writer", "cozy-mystery"))
        self.assertEqual(lib.reader_share(), 0.5)
        self.assertEqual(lib.gaps(["cozy-mystery", "sci-fi"]), ["sci-fi"])


class TestExperiment(unittest.TestCase):
    def test_packaging_gate(self):
        e = ExperimentTracker("owl detective")
        e.add_variant("Title A", "thumb-a", views=400)
        self.assertIn("packaging, not idea", e.verdict())
        e.add_variant("Title B", "thumb-b", views=1500, comments=42)
        self.assertIn("gate cleared", e.verdict())

    def test_logline_pick(self):
        e = ExperimentTracker("x")
        self.assertEqual(e.concept_test([("a", 3), ("b", 9)]), "b")


if __name__ == "__main__":
    unittest.main()
