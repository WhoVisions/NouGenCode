import unittest
from native.museedit import *
from native.aiedit import Segment
class MuseEditTests(unittest.TestCase):
    def test_planted_tests_and_grade(self):
        tests=[PlantedTest("pause",10),PlantedTest("mistake",20,"time back"),
               PlantedTest("callout",30,"25,000 subscribers")]
        good={"gaps":[],"transcript":["you get your time back"],
              "callouts":[{"text":"17,700 to 25,000 subscribers"}]}
        self.assertEqual(grade(tests,good)["grade"],"A")
        bad={"gaps":[{"start":9,"end":13}],"transcript":["time back","time back"],"callouts":[]}
        self.assertEqual(grade(tests,bad)["grade"],"F")
    def test_callouts_punchins_placement(self):
        segs=[Segment(0,5,"hello"),Segment(25,30,"grow to 25,000 subscribers, subscribe")]
        calls=detect_callouts(segs); self.assertEqual(len(calls),1)
        self.assertGreaterEqual(len(punch_ins(segs)),2)
        self.assertFalse(safe_placement((400,100,300,300),(450,150,200,60))["ok"])
        self.assertTrue(safe_placement((400,100,300,300),(100,900,600,80))["ok"])
