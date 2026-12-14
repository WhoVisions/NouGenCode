import json, math, unittest
from native.easing import ease, spring, stagger
from native.transform3d import project_quad, corner_pin_uv, bilinear_point
from native.reaction import Reaction, rms, peak
from native.switcher import Switcher
from native.transitions import TransitionTable, ANY
from native.countdown import Countdown
from native.timedelay import TimeDelay, buffer_bytes
from native.adjustment import (purple_grade, chromatic_split, scanlines,
    vignette, box_blur, bloom_stack, rounded_rect_mask, drop_shadow)
from native.document import Document, points_to_pixels
from native.encode import EncodeProfile, validate, ffmpeg_args, streaming_profile
from native.scene import Config, frame_state

class TestEasing(unittest.TestCase):
    def test_endpoints(self):
        for name in ("ease-out-expo", "ease-out-cubic", "back-out"):
            self.assertAlmostEqual(ease(name, 0), 0, places=6)
            self.assertAlmostEqual(ease(name, 1), 1, places=6)
    def test_spring_overshoots_and_settles(self):
        self.assertGreater(max(spring(t/50) for t in range(60)), 1.0)
        self.assertAlmostEqual(spring(3.0), 1.0, places=3)
    def test_stagger_order(self):
        self.assertGreater(stagger(0, 5, 0.5), stagger(4, 5, 0.5))

class TestTransform(unittest.TestCase):
    def test_identity_quad_centered(self):
        q = project_quad(1920, 1080, mode="orthographic", quad_w=0.5, quad_h=0.5)
        self.assertAlmostEqual(q[0][0], 480); self.assertAlmostEqual(q[2][0], 1440)
    def test_perspective_ry_asymmetry(self):
        q = project_quad(rotation=(0, 0.6, 0))
        left = abs(q[3][1] - q[0][1]); right = abs(q[2][1] - q[1][1])
        self.assertNotAlmostEqual(left, right, places=1)
    def test_corner_pin_identity(self):
        quad = [(0,0),(1,0),(1,1),(0,1)]
        u, v = corner_pin_uv((0.3, 0.7), quad)
        self.assertAlmostEqual(u, 0.3, places=6); self.assertAlmostEqual(v, 0.7, places=6)
    def test_corner_pin_roundtrip(self):
        quad = [(100,50),(900,120),(820,700),(60,640)]
        p = bilinear_point((0.25, 0.75), quad)
        u, v = corner_pin_uv(p, quad)
        self.assertAlmostEqual(u, 0.25, places=5); self.assertAlmostEqual(v, 0.75, places=5)
    def test_shear_moves_corner(self):
        a = project_quad(mode="shear"); b = project_quad(mode="shear", shear=(0.5, 0))
        self.assertNotEqual(a, b)

class TestReaction(unittest.TestCase):
    def test_levels(self):
        self.assertAlmostEqual(rms([1,-1,1,-1]), 1.0); self.assertEqual(peak([0.2,-0.9]), 0.9)
    def test_hysteresis_no_strobe(self):
        r = Reaction(thresholds=(0.2,), hysteresis=0.05, hold=0.12)
        self.assertEqual(r.update(0.5, 0.0), 1)
        # dip inside hysteresis band + inside hold: stays talking
        self.assertEqual(r.update(0.17, 0.05), 1)
        self.assertEqual(r.update(0.10, 0.06), 1)   # below band, hold not met
        self.assertEqual(r.update(0.10, 0.20), 0)   # hold met, falls
    def test_ladder(self):
        r = Reaction(thresholds=(0.2, 0.5, 0.8))
        self.assertEqual(r.update(0.65, 0), 2)

class TestSwitcher(unittest.TestCase):
    def test_time_rotation(self):
        s = Switcher(["a","b","c"], interval=5)
        self.assertIsNone(s.tick(3)); self.assertEqual(s.tick(5)["to"], "b")
        self.assertEqual(s.tick(10)["to"], "c"); self.assertEqual(s.tick(15)["to"], "a")
    def test_media_ended_and_dead_fallback(self):
        s = Switcher(["a","b"], mode="media", fallback="err")
        self.assertEqual(s.media_ended()["to"], "b")
        s.mark_dead(1); self.assertEqual(s.current, "err")
    def test_seeded_random_deterministic(self):
        seq = []
        for _ in range(2):
            s = Switcher(list("abcd"), mode="random", seed=42)
            seq.append([s.media_ended()["to"] for _ in range(6)])
        self.assertEqual(seq[0], seq[1])

class TestTransitions(unittest.TestCase):
    def test_priority(self):
        t = TransitionTable(default=("fade", 300))
        t.set(ANY, ANY, "cut", 0); t.set("A", ANY, "wipe", 200)
        t.set(ANY, "B", "slide", 250); t.set("A", "B", "move", 600)
        self.assertEqual(t.resolve("A","B"), ("move",600))
        self.assertEqual(t.resolve("X","B"), ("slide",250))
        self.assertEqual(t.resolve("A","Y"), ("wipe",200))
        self.assertEqual(t.resolve("X","Y"), ("cut",0))
    def test_audit_dead_entries(self):
        t = TransitionTable(); t.set("A", "Ghost", "nope", 100)
        dead = t.audit({"A","B"}, {"fade"})
        self.assertEqual(len(dead), 2)

class TestCountdown(unittest.TestCase):
    def test_zero_fires_once_with_scene(self):
        c = Countdown(seconds=10, end_message="GO", end_scene="Main")
        c.start(100)
        self.assertIsNone(c.tick(105))
        ev = c.tick(110); self.assertEqual(ev["scene"], "Main")
        self.assertIsNone(c.tick(111))
    def test_display_and_count_up(self):
        c = Countdown(seconds=3661); c.start(0)
        self.assertEqual(c.display(0), "01:01:01")
        c2 = Countdown(seconds=60, count_up=True); c2.start(0)
        self.assertEqual(c2.display(30, units=("m","s")), "00:30")
    def test_steady_increment(self):
        c = Countdown(seconds=10, steady=True); c.start(0)
        self.assertEqual(c.remaining(3.9), 7.0)

class TestTimeDelay(unittest.TestCase):
    def _filled(self):
        d = TimeDelay(capacity_seconds=10, ease_seconds=0)
        for i in range(25): d.push(i * 0.5, f"f{i}")
        return d
    def test_buffer_capacity_math(self):
        self.assertEqual(buffer_bytes(240, 1920, 1080), 240*1920*1080*4)
        d = self._filled(); self.assertLessEqual(len(d.frames), 21)
    def test_slowmo_and_rewind_readout(self):
        d = self._filled(); d.skip_end()
        self.assertEqual(d.delay(), 0.0)
        d.set_speed("slow", 100); d.tick(100); d.tick(102)
        self.assertAlmostEqual(d.delay(), 1.0, places=6)
        d.set_speed("backward", 102); d.tick(104)
        self.assertAlmostEqual(d.delay(), 5.0, places=6)
        self.assertEqual(d.readout(104)["target_pct"], -100)
    def test_skip_begin(self):
        d = self._filled(); d.skip_begin()
        self.assertGreater(d.delay(), 9.0)

IMG = [[(200,50,50,255),(50,200,50,255)],[(50,50,200,255),(10,10,10,255)]]
class TestAdjustment(unittest.TestCase):
    def test_purple_lifts_dark_blue(self):
        out = purple_grade(IMG, 0.8)
        self.assertGreater(out[1][1][2], IMG[1][1][2])
    def test_chromatic_split_channels(self):
        out = chromatic_split(IMG, 1)
        self.assertEqual(out[0][0][0], 50)   # r from right neighbour
        self.assertEqual(out[0][1][2], 50)   # b from left neighbour
    def test_scanline_vignette_darken(self):
        self.assertLessEqual(scanlines(IMG, 1.0)[0][0][0], IMG[0][0][0])
        big = [[(200,200,200,255)]*9 for _ in range(9)]
        v = vignette(big, 0.9)
        self.assertLess(v[0][0][0], v[4][4][0])
    def test_blur_and_bloom_opacity_quarters(self):
        self.assertEqual(box_blur(IMG, 0), IMG)
        _, layers = bloom_stack(IMG, levels=3, base_opacity=0.64)
        self.assertAlmostEqual(layers[1]["opacity"], layers[0]["opacity"]/4)
        self.assertEqual(layers[2]["radius"], 4)
    def test_mask_and_shadow(self):
        m = rounded_rect_mask(10, 10, 3)
        self.assertEqual(m[0][0], 0); self.assertEqual(m[5][5], 255)
        s = drop_shadow([[(255,255,255,255)]*6 for _ in range(6)], 2, 2, 0, 0.5)
        self.assertGreater(s[2][2][3], 0)

class TestDocument(unittest.TestCase):
    def test_nav_and_dpi_math(self):
        d = Document(["p1","p2","p3"], dpi=72)
        self.assertEqual(d.pixel_size, (612, 792))
        self.assertEqual(d.next(), "p2"); self.assertEqual(d.goto(99), "p3")
        self.assertEqual(d.prev(), "p2"); self.assertEqual(d.scroll(-1), "p1")
        self.assertAlmostEqual(points_to_pixels(72, 144), 144)

class TestEncode(unittest.TestCase):
    def test_house_default_args(self):
        args = ffmpeg_args(EncodeProfile(), "in.mov", "out.mp4")
        self.assertIn("libx264", args); self.assertIn("format=yuv420p", args)
        self.assertIn("+faststart", args)
    def test_streaming_cbr_2s_keyframes(self):
        args = ffmpeg_args(streaming_profile(fps=30), "in", "out.mp4")
        self.assertIn("6000k", args)
        self.assertEqual(args[args.index("-g")+1], "60")
    def test_prores_validation(self):
        bad = EncodeProfile(codec="prores", container="mp4")
        self.assertTrue(validate(bad))
        good = EncodeProfile(codec="prores", container="mov",
                             pixel_format="yuv422p10le", rate_control="cqp")
        self.assertEqual(validate(good), [])
        self.assertIn("prores_ks", ffmpeg_args(good, "i", "o.mov"))
    def test_hardware_path_is_data(self):
        p = EncodeProfile(hardware="nvenc")
        self.assertEqual(p.encoder, "h264_nvenc")
        self.assertTrue(validate(EncodeProfile(codec="prores", hardware="nvenc",
                                               container="mov",
                                               pixel_format="yuv422p10le",
                                               rate_control="cqp")))

class TestScene(unittest.TestCase):
    def test_determinism_and_json(self):
        a = frame_state(Config(), 0.65); b = frame_state(Config(), 0.65)
        self.assertEqual(a, b); json.dumps(a)
    def test_instruments_present(self):
        s = frame_state(Config(), 0.9)
        self.assertEqual(len(s["repeater"]), 12)
        self.assertEqual(len(s["particles"]), 130)
        self.assertEqual(s["title"][0]["ch"], "E")
        self.assertGreater(s["subline"]["revealed"], 0.9)
        self.assertEqual([c["label"] for c in s["chips"]],
                         ["31 CATEGORIES", "VERIFIED LIVE", "GAME AWARDS"])

if __name__ == "__main__":
    unittest.main()

from native.reaction import ScaleToSound
class TestScaleToSound(unittest.TestCase):
    def test_envelope_rises_fast_falls_slow(self):
        s = ScaleToSound()
        up = s.update(1.0, 0.05)[0]
        self.assertGreater(up, 1.2)
        down = s.update(0.0, 0.05)[0]
        self.assertGreater(down, 1.15)   # release holds most of the bounce
        self.assertLess(down, up)
    def test_clamp_floor_axis(self):
        s = ScaleToSound(max_scale=1.1, axis="y")
        self.assertEqual(s.update(0.01, 0.1), (1.0, 1.0))  # below floor
        x, y = s.update(5.0, 1.0)
        self.assertEqual(x, 1.0); self.assertLessEqual(y, 1.1)
    def test_inverse(self):
        s = ScaleToSound(inverse=True)
        self.assertAlmostEqual(s.update(0.0, 0.01)[0], 1.25, places=2)
        self.assertLess(s.update(1.0, 0.5)[0], 1.05)

class TestTransitionMatrix(unittest.TestCase):
    SCENES = ["Title", "Main", "Eye", "Break"]
    def test_matrix_and_completeness(self):
        t = TransitionTable(); t.set("Title", "Main", "move", 600)
        m = t.matrix(self.SCENES)
        self.assertEqual(len(m), 12)
        self.assertEqual(m[("Title","Main")], ("move",600))
        self.assertIsNone(m[("Main","Title")])
        c = t.completeness(self.SCENES)
        self.assertEqual((c["pairs"], c["set"], len(c["unset"])), (12, 1, 11))
    def test_bulk_fill(self):
        t = TransitionTable()
        t.fill_row("Title", self.SCENES, "move", 600)
        t.fill_column("Break", self.SCENES, "stinger", 900)
        self.assertEqual(t.resolve("Title","Eye"), ("move",600))
        self.assertEqual(t.resolve("Main","Break"), ("stinger",900))
        t.fill_all(self.SCENES, "fade", 300)          # fills only unset
        self.assertEqual(t.completeness(self.SCENES)["set"], 12)
        self.assertEqual(t.resolve("Title","Main"), ("move",600))
        t.fill_all(self.SCENES, "cut", 0, overwrite=True)
        self.assertEqual(t.resolve("Title","Main"), ("cut",0))
