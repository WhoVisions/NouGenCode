import unittest
import json
import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory
from nougencode.ytbooks import (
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
        with self.assertRaises(RuntimeError):
            f.capture("reader@example.invalid")
        self.assertIn("chapter 3", f.cta())
        self.assertAlmostEqual(f.conversion(100, 1, cohort_ref="fixture"), 0.01)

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
        a.advance("sam", "invited")
        a.advance("sam", "accepted")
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
        self.assertIn("exploratory sample", e.verdict())
        e.add_variant("Title B", "thumb-b", views=1500, comments=42)
        self.assertIn("gate cleared", e.verdict())

    def test_logline_pick(self):
        e = ExperimentTracker("x")
        self.assertEqual(e.concept_test([("a", 3), ("b", 9)]), "b")


class TestReleaseBoundary(unittest.TestCase):
    def test_immutable_order_and_offer(self):
        chapters = [2, 1]
        f = ChapterPreviewFunnel("Book", chapters, LeadMagnet("Map", "map", "email"))
        chapters.append(4)
        self.assertEqual(f.preview_chapters, (1, 2))
        self.assertIn("Map", f.cta())
        self.assertNotIn("chapter 3", f.cta())
        next_ = ChapterPreviewFunnel("Book", [2, 1], LeadMagnet("Ch 3", "next-chapter", "email"))
        self.assertIn("chapter 3", next_.cta())
        with self.assertRaises(ValueError):
            LeadMagnet("Map", "map", "unknown")
        with self.assertRaises(ValueError):
            ChapterPreviewFunnel("Book", [True], next_.magnet)

    def test_aggregate_only(self):
        f = ChapterPreviewFunnel("Book", [1], LeadMagnet("Map", "map", "email"))
        with self.assertRaises(RuntimeError):
            f.capture("private@example.invalid")
        with self.assertRaises(ValueError):
            f.conversion(10, 11, cohort_ref="test")
        with self.assertRaises(ValueError):
            f.conversion(10, 1, cohort_ref="")
        self.assertIsNone(f.conversion(0, 0, cohort_ref="test"))
        self.assertEqual(f.conversion(10, 1, cohort_ref="fixture"), 0.1)

    def test_arc_cannot_jump(self):
        a = ARCRecruiter("Book")
        a.add("fixture-reader", "prior-book")
        with self.assertRaises(ValueError):
            a.advance("fixture-reader", "review-posted")
        self.assertEqual(a.funnel_counts()["candidate"], 1)

    def test_measured_ctr_and_unknown(self):
        e = ExperimentTracker("Book")
        self.assertIsNone(e.add_variant("A", "a", 10).ctr)
        self.assertEqual(e.add_variant("B", "b", 100, impressions=1000,
                                      impression_clicks=20, cohort_ref="fixture").ctr, 0.02)
        self.assertIn("not a concept verdict", e.verdict())
        with self.assertRaises(ValueError):
            e.add_variant("C", "c", impressions=10, impression_clicks=11)

    def test_motion_plan_only(self):
        with self.assertRaises(ValueError):
            SceneBeat(1, float("nan"), ("parallax",), "map")
        p = VisualAudiobookPlanner("Book")
        motions = ["parallax"]
        b = SceneBeat(1, 4.0, motions, "map")
        motions.clear()
        p.add(b)
        self.assertEqual(p.planned_motion_coverage(), 1.0)

    def test_real_cli(self):
        spec = {
            "book": "Fixture", "source_ref": "fixture:chapter-1",
            "preview_chapters": [2, 1], "total_chapters": 3,
            "magnet": {"title": "Map", "kind": "map", "delivery": "email"},
            "companions": [{"title": "Map", "kind": "map", "spoiler_through_chapter": 0},
                           {"title": "Ending", "kind": "backstory", "spoiler_through_chapter": 3}],
            "beats": [{"chapter": 1, "narration_seconds": 5, "motion": ["parallax"], "visual": "map"}],
        }
        with TemporaryDirectory() as d:
            path = Path(d) / "input.json"
            path.write_text(json.dumps(spec), encoding="utf-8")
            cmd = [sys.executable, "-m", "nougencode.cli", "books-plan", str(path)]
            r = subprocess.run(cmd, capture_output=True, text=True, check=True, cwd=d)
            result = json.loads(r.stdout)
            self.assertEqual(result["status"], "candidate-plan")
            self.assertEqual(result["preview"]["chapters"], [1, 2])
            self.assertEqual(len(result["companions"]), 1)
            self.assertIsNone(result["visual_plan"]["observed_render_motion"])
            self.assertFalse(any(result["release"].values()))
            spec["contacts"] = ["private@example.invalid"]
            path.write_text(json.dumps(spec), encoding="utf-8")
            r = subprocess.run(cmd, capture_output=True, text=True, cwd=d)
            self.assertNotEqual(r.returncode, 0)
            self.assertNotIn("private@example.invalid", r.stdout + r.stderr)


if __name__ == "__main__":
    unittest.main()
