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

from native.motion import LayoutItem, shared_element_transition, bezier_path, MotionTrack
class TestMotion(unittest.TestCase):
    def test_shared_midpoint(self):
        prev = [LayoutItem("card", 0, 0, 100, 50)]
        nxt = [LayoutItem("card", 200, 100, 300, 150)]
        s = shared_element_transition(prev, nxt, 0.5,
                                      easing_x=lambda t: t, easing_y=lambda t: t)[0]
        self.assertEqual(s.mode, "shared")
        self.assertEqual((s.x, s.y, s.w, s.h), (100, 50, 200, 100))
    def test_per_axis_easing_curves_path(self):
        prev = [LayoutItem("a", 0, 0, 10, 10)]
        nxt = [LayoutItem("a", 100, 100, 10, 10)]
        s = shared_element_transition(prev, nxt, 0.5,
                                      easing_x="ease-out-expo",
                                      easing_y=lambda t: t * t)[0]
        self.assertGreater(s.x, 90); self.assertAlmostEqual(s.y, 25)
    def test_exit_zooms_out_enter_zooms_in(self):
        prev = [LayoutItem("old", 0, 0, 100, 100)]
        nxt = [LayoutItem("new", 0, 0, 100, 100)]
        early = {s.name: s for s in shared_element_transition(prev, nxt, 0.25)}
        late = {s.name: s for s in shared_element_transition(prev, nxt, 0.75)}
        self.assertEqual(early["old"].mode, "exit")
        self.assertEqual(early["new"].mode, "enter")
        self.assertLess(late["old"].scale, early["old"].scale)
        self.assertGreater(late["new"].scale, early["new"].scale)
        self.assertLess(late["old"].opacity, early["old"].opacity)
    def test_bezier_endpoints(self):
        p = [(0, 0), (0, 100), (100, 100), (100, 0)]
        self.assertEqual(bezier_path(*p, 0), (0, 0))
        self.assertEqual(bezier_path(*p, 1), (100, 0))
        self.assertAlmostEqual(bezier_path(*p, 0.5)[1], 75)
    def test_track_round_trip_returns(self):
        tr = MotionTrack(LayoutItem("bug", 0, 0, 50, 50),
                         LayoutItem("bug", 400, 200, 100, 100),
                         duration=2.0, mode="round-trip")
        mid = tr.state_at(2.0); end = tr.state_at(4.0)
        self.assertAlmostEqual(mid["x"], 400); self.assertAlmostEqual(mid["w"], 100)
        self.assertAlmostEqual(end["x"], 0); self.assertAlmostEqual(end["y"], 0)
        self.assertTrue(end["finished"])
    def test_track_trigger_backward(self):
        tr = MotionTrack(LayoutItem("bug", 0, 0, 50, 50),
                         LayoutItem("bug", 400, 0, 50, 50), duration=1.0)
        ev = tr.trigger("scene-switch", now=10.0, direction="backward")
        self.assertEqual(ev[0]["event"], "motion-started")
        self.assertAlmostEqual(tr.state_at(10.0)["x"], 400)
        self.assertAlmostEqual(tr.state_at(11.0)["x"], 0)

from native.markdown import render_html, render_block, content_hash, changed, MarkdownSource
class TestMarkdown(unittest.TestCase):
    def test_heading_and_inline(self):
        h = render_html("# Title\n\nSome **bold** and *italic* and [link](https://x.test) and `code`.")
        self.assertIn("<h1>Title</h1>", h)
        self.assertIn("<strong>bold</strong>", h)
        self.assertIn("<em>italic</em>", h)
        self.assertIn('<a href="https://x.test">link</a>', h)
        self.assertIn("<code>code</code>", h)
    def test_checkbox(self):
        h = render_html("- [ ] todo\n- [x] done")
        self.assertIn('class="task"', h)
        self.assertIn('class="task done"', h)
        self.assertIn("✓", h)
    def test_escaping(self):
        h = render_html("a <script>alert(1)</script> b")
        self.assertNotIn("<script>", h)
        self.assertIn("&lt;script&gt;", h)
    def test_code_block_not_parsed(self):
        h = render_html("```\n# not a heading **not bold**\n```")
        self.assertIn("<pre><code># not a heading **not bold**</code></pre>", h)
        self.assertNotIn("<h1>", h)
    def test_lists_quote_hr(self):
        h = render_html("1. one\n2. two\n\n> quoted\n\n---")
        self.assertIn("<ol><li>one</li><li>two</li></ol>", h)
        self.assertIn("<blockquote>quoted</blockquote>", h)
        self.assertIn("<hr>", h)
    def test_hash_change_and_source(self):
        self.assertFalse(changed("# a", content_hash("# a")))
        self.assertTrue(changed("# b", content_hash("# a")))
        src = MarkdownSource()
        html1, c1 = src.update("# a"); html2, c2 = src.update("# a")
        self.assertTrue(c1); self.assertFalse(c2); self.assertEqual(html1, html2)
        self.assertIn("#39FF14", render_block("# a"))

from native.stinger import Stinger
class TestStinger(unittest.TestCase):
    def test_swap_boundary(self):
        s = Stinger(duration_ms=800, transition_point=0.4)
        self.assertEqual(s.visible_scene(0.39), "from")
        self.assertEqual(s.visible_scene(0.4), "to")
        self.assertEqual(s.visible_scene(1), "to")
        self.assertAlmostEqual(s.swap_ms, 320)
    def test_event_order_times(self):
        ev = Stinger(duration_ms=1000, transition_point=0.5).events()
        self.assertEqual([e["event"] for e in ev],
                         ["transitionStart", "sceneSwap", "transitionStop"])
        self.assertEqual([e["at_ms"] for e in ev], [0.0, 500.0, 1000.0])
    def test_snippet_hooks(self):
        js = Stinger(duration_ms=1200).js_snippet()
        self.assertIn("transitionStart", js)
        self.assertIn("transitionStop", js)
        self.assertIn("window.__setProgress", js)
        self.assertIn("1200", js)
    def test_validation(self):
        for bad in (0, 1, -0.5, 1.5):
            with self.assertRaises(ValueError):
                Stinger(transition_point=bad)
        with self.assertRaises(ValueError):
            Stinger(track_matte="bogus")

from native.teleport import (StreamDescriptor, encode_announce,
    decode_announce, pack_packet, unpack_packet, Receiver,
    bandwidth_mbps, raw_bandwidth_mbps, headroom)
class TestTeleport(unittest.TestCase):
    def test_header_roundtrip(self):
        pkt = pack_packet(42, 123456, b"frame-bytes", keyframe=True)
        h, payload = unpack_packet(pkt)
        self.assertEqual((h.seq, h.pts_ms, h.keyframe, h.payload_len),
                         (42, 123456, True, 11))
        self.assertEqual(payload, b"frame-bytes")
        h2, _ = unpack_packet(pack_packet(43, 123489, b"x"))
        self.assertFalse(h2.keyframe)
        with self.assertRaises(ValueError):
            unpack_packet(pkt[:-1])          # truncated payload
        with self.assertRaises(ValueError):
            unpack_packet(b"\x00\x01")       # shorter than header
    def test_announce_roundtrip(self):
        d = StreamDescriptor(name="eye-main", width=1280, height=720,
                             fps=60, codec="hevc", bitrate_kbps=12000)
        self.assertEqual(decode_announce(encode_announce(d)), d)
        with self.assertRaises(ValueError):
            decode_announce(b"XXXX\x01{}")   # bad magic
        bad = bytearray(encode_announce(d)); bad[4] = 99
        with self.assertRaises(ValueError):
            decode_announce(bytes(bad))      # bad version
    def test_jitter_reorder(self):
        r = Receiver(playout_delay_ms=100)
        for seq, pts in [(2, 66), (0, 0), (1, 33), (3, 99)]:
            self.assertTrue(r.insert(seq, pts, bytes([seq])))
        self.assertEqual(r.release(50), [])            # nothing due yet
        out = r.release(200)
        self.assertEqual([p[0] for p in out], [0, 1, 2, 3])
        self.assertEqual(r.stats["released"], 4)
        self.assertEqual(r.buffered, 0)
    def test_late_duplicate_and_loss(self):
        r = Receiver(playout_delay_ms=50)
        r.insert(0, 0, b"a"); r.insert(2, 66, b"c")
        self.assertFalse(r.insert(2, 66, b"c"))        # duplicate
        out = r.release(200)                            # seq1 gap overdue
        self.assertEqual([p[0] for p in out], [0, 2])
        self.assertEqual(r.stats["lost"], 1)
        self.assertFalse(r.insert(1, 33, b"b"))         # late arrival
        self.assertEqual(r.stats["late"], 1)
        self.assertEqual(r.stats["duplicates"], 1)
        r2 = Receiver(playout_delay_ms=0)
        r2.insert_packet(pack_packet(7, 0, b"k", keyframe=True))
        self.assertEqual(r2.release(0)[0][3], True)
    def test_bandwidth_math(self):
        d = StreamDescriptor(name="s", bitrate_kbps=8000)
        # 8 Mbps video + 2ch*48kHz*16bit = 1.536 Mbps audio
        self.assertAlmostEqual(bandwidth_mbps(d), 9.536)
        self.assertAlmostEqual(raw_bandwidth_mbps(d),
                               1920*1080*30*12/1e6)
        h = headroom(d, 1000)
        self.assertTrue(h["fits"] and h["comfortable"])
        self.assertAlmostEqual(h["headroom_mbps"], 990.464)
        tight = headroom(StreamDescriptor(name="s", bitrate_kbps=900000), 1000)
        self.assertTrue(tight["fits"]); self.assertFalse(tight["comfortable"])
        over = headroom(StreamDescriptor(name="s", bitrate_kbps=2000000), 1000)
        self.assertFalse(over["fits"])

from native.draw import (Stroke, Canvas, alpha_at, chaikin, arrowhead,
    bounds, svg_path, svg_document)

class TestDraw(unittest.TestCase):
    def test_chaikin_keeps_endpoints(self):
        pts = [(0, 0), (10, 20), (30, 5), (40, 40)]
        out = chaikin(pts, iterations=3)
        self.assertEqual(out[0], (0.0, 0.0))
        self.assertEqual(out[-1], (40.0, 40.0))
        self.assertGreater(len(out), len(pts))
    def test_arrow_barbs_symmetric(self):
        tip, tail = (100.0, 50.0), (0.0, 50.0)   # horizontal arrow
        b1, b2 = arrowhead(tip, tail, length=20)
        self.assertAlmostEqual(b1[0], b2[0])     # same x behind tip
        self.assertAlmostEqual(b1[1] - 50, -(b2[1] - 50))  # mirrored y
        self.assertLess(b1[0], tip[0])
        for b in (b1, b2):
            self.assertAlmostEqual(math.hypot(b[0]-tip[0], b[1]-tip[1]), 20)
    def test_fade_alpha(self):
        s = Stroke([(0, 0), (1, 1)], created_ms=1000, lifespan_ms=1000)
        self.assertEqual(alpha_at(s, 1000), 1.0)
        self.assertEqual(alpha_at(s, 1800), 1.0)          # fade starts 80%
        self.assertAlmostEqual(alpha_at(s, 1900), 0.5)    # mid-fade
        self.assertEqual(alpha_at(s, 2000), 0.0)
        self.assertEqual(alpha_at(s, 5000), 0.0)
        perm = Stroke([(0, 0)])
        self.assertEqual(alpha_at(perm, 10**9), 1.0)
    def test_canvas_undo_clear_visibility(self):
        c = Canvas()
        a = c.add(Stroke([(0, 0), (5, 5)]))
        c.add(Stroke([(1, 1), (2, 2)], tool="line"))
        self.assertEqual(len(c.live(0)), 2)
        self.assertIsNot(c.undo(), a)
        self.assertEqual(c.strokes, [a])
        c.hide(); self.assertEqual(c.live(0), [])
        c.show(); self.assertEqual(len(c.live(0)), 1)
        c.clear(); self.assertEqual(c.strokes, [])
        self.assertIsNone(c.undo())
    def test_prune_expired(self):
        c = Canvas()
        c.add(Stroke([(0, 0)], created_ms=0, lifespan_ms=100))
        c.add(Stroke([(0, 0)]))
        self.assertEqual(c.prune(200), 1)
        self.assertEqual(len(c.strokes), 1)
    def test_svg_contains_path_and_opacity(self):
        c = Canvas()
        c.add(Stroke([(10, 10), (50, 30), (90, 10)], created_ms=0,
                     lifespan_ms=1000))
        c.add(Stroke([(0, 0), (100, 50)], tool="arrow"))
        c.add(Stroke([(5, 5), (60, 40)], tool="rect"))
        c.add(Stroke([(5, 5), (60, 40)], tool="ellipse"))
        doc = svg_document(c, now_ms=900, width=640, height=360)
        self.assertIn("<svg", doc); self.assertIn('viewBox="0 0 640 360"', doc)
        self.assertEqual(doc.count("<path"), 4)
        self.assertIn('opacity="0.5"', doc)       # fading pencil
        self.assertIn('opacity="1"', doc)         # permanent strokes
        self.assertIn('stroke="#39FF14"', doc)
        hidden = Canvas(visible=False)
        hidden.add(Stroke([(0, 0), (1, 1)]))
        self.assertNotIn("<path", svg_document(hidden, 0))
    def test_bounds_and_validation(self):
        s = Stroke([(10, 20), (30, 5)], tool="rect")
        self.assertEqual(bounds(s), (10.0, 5.0, 30.0, 20.0))
        a = Stroke([(0, 50), (100, 50)], tool="arrow")
        bb = bounds(a)
        self.assertGreater(bb[3], 50); self.assertLess(bb[1], 50)  # barbs
        self.assertTrue(svg_path(a).count("M") == 3)  # shaft + 2 barbs
        with self.assertRaises(ValueError):
            Stroke([(0, 0)], tool="spray")
        with self.assertRaises(ValueError):
            Stroke([])

from native.captions import (CaptionEngine, Cue, split_slates,
    karaoke_cue, slate_state)

class TestCaptions(unittest.TestCase):
    def test_mic_gate_blocks_everything(self):
        e = CaptionEngine(mic_active=False)
        self.assertIsNone(e.feed("hello", False, 0))
        self.assertIsNone(e.feed("hello world", True, 500))
        self.assertEqual(e.cues, []); self.assertEqual(e.interim, "")
        e.set_mic_active(True)
        e.feed("talking", False, 1000)
        self.assertEqual(e.interim, "talking")
        e.set_mic_active(False)               # mute clears interim
        self.assertEqual(e.interim, "")
    def test_interim_replaces_final_commits(self):
        e = CaptionEngine()
        e.feed("eight", False, 0)
        e.feed("eight trophies", False, 300)
        self.assertEqual(e.interim, "eight trophies")   # replaced
        cue = e.feed("eight trophies tonight", True, 900)
        self.assertEqual(e.interim, "")
        self.assertEqual((cue.start_ms, cue.end_ms), (0, 900))
        self.assertEqual(e.display(450), ["eight trophies tonight"])
        self.assertEqual(e.display(5000), [])
    def test_replacement_map_proper_nouns(self):
        e = CaptionEngine(replacements={"gta six": "GTA VI",
                                        "nougen": "NouGen"})
        cue = e.feed("nougen covers gta six tonight", True, 100)
        self.assertEqual(cue.text, "NouGen covers GTA VI tonight")
    def test_delay_and_wrap(self):
        e = CaptionEngine(delay_ms=250, max_chars=10, max_lines=2)
        cue = e.feed("one two three four five", True, 1000)
        self.assertEqual((cue.start_ms, cue.end_ms), (1250, 1251))
        lines = e.wrap("one two three four five")
        self.assertEqual(len(lines), 2)
        self.assertTrue(all(len(l) <= 10 for l in lines))
        self.assertIn("five", lines[-1])      # newest stays visible
    def test_srt_format(self):
        e = CaptionEngine()
        e.feed("first line", False, 0)
        e.feed("first line", True, 1500)
        e.feed("second", False, 61_000)
        e.feed("second", True, 62_250)
        srt = e.srt()
        self.assertIn("1\n00:00:00,000 --> 00:00:01,500\nfirst line", srt)
        self.assertIn("2\n00:01:01,000 --> 00:01:02,250\nsecond", srt)
    def test_slate_split_and_reveal_monotonic(self):
        text = "Eight trophies. GTA VI takes the night."
        self.assertEqual(split_slates(text),
                         ["Eight trophies.", "GTA VI takes the night."])
        slates = karaoke_cue(text, 0, 4000)
        reveals = [w["reveal_ms"] for s in slates for w in s["words"]]
        self.assertEqual(reveals, sorted(reveals))       # monotonic
        self.assertEqual(reveals[0], 0)
        self.assertLess(reveals[-1], 4000)
        # slate share proportional to word count: 2 of 7 words
        self.assertAlmostEqual(slates[0]["end_ms"], 4000 * 2 / 7)
    def test_slate_state_centered(self):
        text = "Eight trophies. GTA VI wins."
        st = slate_state(text, 0, 4000, 100)
        self.assertEqual(st["slate"], "Eight trophies.")
        self.assertEqual(st["align"], "center")
        self.assertIn("Eight", st["revealed"])
        st2 = slate_state(text, 0, 4000, 3900)
        self.assertEqual(st2["slate"], "GTA VI wins.")
        self.assertEqual(st2["pending"], [])
        self.assertIsNone(slate_state(text, 0, 4000, 5000))

from native.vocal import (MODELS, MODEL_LADDER, pick_model, vad_segments,
    merge_chunks, merge_two, collapse_repetitions, route_translation,
    language_code, VocalPipeline)
import math as _math

class TestVocal(unittest.TestCase):
    def test_model_ladder_shape(self):
        self.assertEqual([m.name for m in MODELS],
                         ["tiny", "base", "small", "medium", "large"])
        params = [m.params_m for m in MODELS]
        self.assertEqual(params, sorted(params))
        self.assertLess(MODEL_LADDER["tiny"].realtime_factor("cpu"), 1.0)
        self.assertGreater(MODEL_LADDER["large"].realtime_factor("cpu"), 1.0)
        self.assertLess(MODEL_LADDER["large"].realtime_factor("cuda"),
                        MODEL_LADDER["large"].realtime_factor("amd"))
    def test_pick_model_respects_budget(self):
        self.assertEqual(pick_model("cpu", 500, 1).name, "small")
        self.assertEqual(pick_model("cpu", 100, 1).name, "tiny")
        self.assertEqual(pick_model("cuda", 500, 1).name, "large")
        self.assertEqual(pick_model("amd", 500, 1).name, "medium")
        for hw, budget in (("cpu", 500), ("cuda", 500), ("amd", 200)):
            m = pick_model(hw, budget, 1)
            self.assertLessEqual(m.latency_ms(hw), budget)
        # language floor: many languages never drop to tiny/base
        self.assertIn(pick_model("cpu", 100, 20).name,
                      ("small", "medium", "large"))
        with self.assertRaises(ValueError):
            pick_model("tpu", 500, 1)
    def test_vad_segments_hangover_and_split(self):
        levels = [0.0]*5 + [0.5]*20 + [0.0]*5 + [0.5]*10 \
            + [0.0]*30 + [0.5]*20
        segs = vad_segments(levels)   # 30ms frames, 300ms hangover
        self.assertEqual(len(segs), 2)          # 150ms gap bridged
        self.assertEqual(segs[0]["start_ms"], 150.0)
        self.assertEqual(segs[0]["end_ms"], 1200.0)
        self.assertEqual(segs[1]["start_ms"], 2100.0)
        self.assertEqual(vad_segments([0.0]*50), [])
        blip = [0.0]*10 + [0.9]*2 + [0.0]*10   # 60ms < min segment
        self.assertEqual(vad_segments(blip), [])
    def test_vad_max_segment_force_split(self):
        segs = vad_segments([0.5]*1000, max_segment_ms=5000.0)
        self.assertTrue(all(s["duration_ms"] <= 5000.0 for s in segs))
        self.assertEqual(segs[0]["start_ms"], 0.0)
        self.assertEqual(segs[-1]["end_ms"], 30000.0)
        self.assertEqual(len(segs), 6)
    def test_dedupe_overlap_merge(self):
        self.assertEqual(
            merge_chunks(["the quick brown", "brown fox jumps",
                          "fox jumps over"]),
            "the quick brown fox jumps over")
        self.assertEqual(merge_two("Hello, world", "world again"),
                         "Hello, world again")
        self.assertEqual(merge_two("same words here", "words here"),
                         "same words here")     # fully contained
        self.assertEqual(merge_chunks([]), "")
        self.assertEqual(merge_chunks(["", "  "]), "")
    def test_repetition_collapse(self):
        self.assertEqual(
            collapse_repetitions("thank you thank you thank you"),
            "thank you")
        self.assertEqual(collapse_repetitions("go go go go go"), "go")
        self.assertEqual(collapse_repetitions("very very good"),
                         "very very good")      # double survives
        self.assertEqual(
            merge_chunks(["eight trophies eight trophies "
                          "eight trophies tonight"]),
            "eight trophies tonight")
    def test_translation_routing_incl_kreyol(self):
        routes = route_translation("en", ["en", "ht", "kreyol", "es"])
        self.assertEqual([(r["target"], r["mode"]) for r in routes],
                         [("en", "passthrough"), ("ht", "translate"),
                          ("es", "translate")])
        self.assertEqual(language_code("Haitian Creole"), "ht")
        routes = route_translation(
            "en", ["en", "ht"], text="eight trophies",
            translator=lambda text, s, t: f"[{t}] {text}")
        self.assertEqual(routes[0]["text"], "eight trophies")
        self.assertEqual(routes[1]["text"], "[ht] eight trophies")
        with self.assertRaises(ValueError):
            route_translation("en", ["xx"])
    def test_pipeline_feeds_caption_engine(self):
        pipe = VocalPipeline(hardware="cuda", latency_budget_ms=500,
                             source_lang="en", target_langs=("en", "ht"),
                             replacements={"nougen": "NouGen"})
        self.assertEqual(pipe.model().name, "large")
        self.assertEqual([r["target"] for r in pipe.routes()],
                         ["en", "ht"])
        merged, cue = pipe.feed_chunks(
            ["nougen takes", "takes eight trophies"], now_ms=2000)
        self.assertEqual(merged, "nougen takes eight trophies")
        self.assertEqual(cue.text, "NouGen takes eight trophies")
        self.assertEqual(pipe.engine.cues, [cue])

from native.stinger import SceneTransition, TransitionItem

class TestSceneTransition(unittest.TestCase):
    def make(self, **kw):
        items = [TransitionItem(
            "title", text="{from_scene} -> {to_scene}: {custom}"),
            TransitionItem("bug", kind="image",
                           enter=(0.1, 0.4), exit=(0.6, 0.9))]
        return SceneTransition(items, from_scene="Main",
                               to_scene="Break", **kw)
    def test_binding_resolves_from_context(self):
        st = self.make().state_at(0.5, {"custom": "LIVE"})
        self.assertEqual(st["items"][0]["text"], "Main -> Break: LIVE")
        st = self.make().state_at(
            0.5, {"from_scene": "Eye", "to_scene": "Studio",
                  "custom": "NEWS"})
        self.assertEqual(st["items"][0]["text"], "Eye -> Studio: NEWS")
        st = self.make().state_at(0.5)      # missing stays visible
        self.assertEqual(st["items"][0]["text"],
                         "Main -> Break: {custom}")
        self.assertIsNone(st["items"][1]["text"])   # image, no text
    def test_gains_crossfade_endpoints_and_midpoint(self):
        tr = self.make()
        self.assertEqual(tr.gains_at(0.0), (1.0, 0.0))
        self.assertEqual(tr.gains_at(1.0), (0.0, 1.0))
        fg, tg = tr.gains_at(0.5)
        self.assertAlmostEqual(fg, _math.sqrt(0.5), places=9)  # ~0.707
        self.assertAlmostEqual(tg, _math.sqrt(0.5), places=9)
        self.assertAlmostEqual(fg * fg + tg * tg, 1.0)  # equal power
        lin = self.make(audio_curve="linear")
        self.assertEqual(lin.gains_at(0.5), (0.5, 0.5))
        self.assertEqual(lin.gains_at(0.25), (0.75, 0.25))
    def test_item_window_alpha_and_phases(self):
        item = TransitionItem("x", enter=(0.2, 0.4), exit=(0.6, 0.8))
        self.assertEqual(item.alpha_at(0.0), 0.0)
        self.assertEqual(item.phase_at(0.1), "hidden")
        self.assertAlmostEqual(item.alpha_at(0.3), 0.5)
        self.assertEqual(item.phase_at(0.3), "entering")
        self.assertEqual(item.alpha_at(0.5), 1.0)
        self.assertEqual(item.phase_at(0.5), "hold")
        self.assertAlmostEqual(item.alpha_at(0.7), 0.5)
        self.assertEqual(item.phase_at(0.7), "exiting")
        self.assertEqual(item.alpha_at(0.9), 0.0)
        self.assertEqual(item.phase_at(0.9), "done")
        hold = TransitionItem("y", enter=(0.0, 0.2), exit=None)
        self.assertEqual(hold.alpha_at(1.0), 1.0)
        with self.assertRaises(ValueError):
            TransitionItem("bad", enter=(0.5, 0.4))
        with self.assertRaises(ValueError):
            TransitionItem("bad", enter=(0.0, 0.8), exit=(0.6, 1.0))
    def test_state_swap_and_done(self):
        tr = self.make(transition_point=0.4)
        self.assertEqual(tr.state_at(0.39)["visible"], "from")
        self.assertEqual(tr.state_at(0.4)["visible"], "to")
        st = tr.state_at(1.0, {"custom": "END"})
        self.assertTrue(st["done"])
        self.assertEqual((st["from_gain"], st["to_gain"]), (0.0, 1.0))
        self.assertEqual(tr.state_at_ms(500)["t"], 0.5)
        with self.assertRaises(ValueError):
            SceneTransition(audio_curve="bogus")

from native.replay import ReplayChoreography

class TestReplay(unittest.TestCase):
    def make(self, **kw):
        d = dict(buffer_seconds=30, replay_length_s=10, write_pause_s=1.0,
                 transition_ms=800)
        d.update(kw)
        return ReplayChoreography(**d)
    def test_event_order_and_offsets(self):
        tl = self.make().timeline()
        self.assertEqual([e["event"] for e in tl],
            ["save_buffer", "wait_write", "stinger_in",
             "switch_replay_scene", "mute_channels", "play",
             "stinger_out", "switch_back", "restore_audio", "done"])
        at = {e["event"]: e["at_ms"] for e in tl}
        self.assertEqual(at["save_buffer"], 0)
        self.assertEqual(at["stinger_in"], 1000)          # after write pause
        self.assertEqual(at["play"], 1800)                # + transition
        self.assertEqual(at["stinger_out"], 11800)        # + 10s play
        self.assertEqual(at["done"], 12600)               # + transition out
        self.assertEqual([e["at_ms"] for e in tl],
                         sorted(e["at_ms"] for e in tl))
    def test_mute_windows(self):
        r = self.make()
        self.assertEqual(r.state_at(500)["muted"], [])            # writing
        self.assertEqual(r.state_at(5000)["muted"],
                         ["desktop", "mic"])                      # playing
        self.assertEqual(r.state_at(12000)["muted"],
                         ["desktop", "mic"])                      # stinger out
        self.assertEqual(r.state_at(12600)["muted"], [])          # restored
        r2 = self.make(mute_desktop=False)
        self.assertEqual(r2.state_at(5000)["muted"], ["mic"])
        self.assertEqual(self.make(mute_desktop=False,
                                   mute_mic=False).muted_channels, [])
    def test_state_phases_and_scenes(self):
        r = self.make()
        cases = [(-1, "idle", "Main"), (0, "writing", "Main"),
                 (1000, "stinger_in", "Main"), (1800, "playing", "Replay"),
                 (11800, "stinger_out", "Replay"), (12600, "done", "Main")]
        for ms, phase, scene in cases:
            st = r.state_at(ms)
            self.assertEqual((st["phase"], st["scene"]), (phase, scene), ms)
        self.assertTrue(r.state_at(99999)["done"])
        self.assertAlmostEqual(r.state_at(6800)["replay_position_s"], 5.0)
        self.assertIsNone(r.state_at(500)["replay_position_s"])
    def test_length_guard(self):
        with self.assertRaises(ValueError):
            self.make(replay_length_s=31)       # longer than buffer
        self.make(replay_length_s=30)           # exactly buffer: ok
        with self.assertRaises(ValueError):
            self.make(replay_length_s=0)
        with self.assertRaises(ValueError):
            self.make(speed=0)
        with self.assertRaises(ValueError):
            self.make(retrigger="stack")
    def test_speed_stretch(self):
        slow = self.make(speed=0.5)
        self.assertEqual(slow.play_ms, 20000)   # 10s at half speed
        self.assertEqual(slow.total_ms, 1000 + 800 + 20000 + 800)
        at = {e["event"]: e["at_ms"] for e in slow.timeline()}
        self.assertEqual(at["stinger_out"], 21800)
        # halfway through wall-clock play = 5s into the clip
        self.assertAlmostEqual(
            slow.state_at(1800 + 10000)["replay_position_s"], 5.0)
        fast = self.make(speed=2.0)
        self.assertEqual(fast.play_ms, 5000)
    def test_retrigger_policies(self):
        r = self.make()
        self.assertEqual(r.trigger(0), "started")
        self.assertEqual(r.trigger(5000), "ignored")   # running
        self.assertTrue(r.is_running(5000))
        self.assertEqual(r.trigger(12600), "started")  # finished
        q = self.make(retrigger="queue")
        self.assertEqual(q.trigger(0), "started")
        self.assertEqual(q.trigger(5000), "queued")
        self.assertEqual(q.trigger(6000), "ignored")   # one deep only
        self.assertIsNone(q.poll(10000))               # still running
        self.assertEqual(q.poll(12600), "started_queued")
        self.assertEqual(q.state_now(12600 + 1800)["phase"], "playing")

from native.segment import (composite, blur_background, feather_matte,
    temporal_smooth, threshold_matte, spill_suppress, matte_coverage)

class TestSegment(unittest.TestCase):
    def solid(self, px, w=4, h=4):
        return [[px]*w for _ in range(h)]
    def test_composite_endpoints(self):
        fg = self.solid((200, 0, 0, 255)); bg = self.solid((0, 0, 200, 255))
        self.assertEqual(composite(fg, bg, self.solid(1.0))[0][0], (200,0,0,255))
        self.assertEqual(composite(fg, bg, self.solid(0.0))[0][0], (0,0,200,255))
        self.assertEqual(composite(fg, bg, self.solid(0.5))[0][0], (100,0,100,255))
        with self.assertRaises(ValueError):
            composite(fg, bg, [[1.0]])
    def test_blur_background_keeps_fg(self):
        fg = self.solid((10, 10, 10, 255))
        fg[1][1] = (250, 250, 250, 255)
        matte = self.solid(0.0); matte[1][1] = 1.0
        out = blur_background(fg, matte, radius=1)
        self.assertEqual(out[1][1], (250,250,250,255))   # person sharp
        self.assertGreater(out[0][0][0], 10)             # room blurred in
    def test_feather_softens_step(self):
        matte = [[0.0, 0.0, 1.0, 1.0]]
        soft = feather_matte(matte, radius=1)[0]
        self.assertGreater(soft[1], 0.0); self.assertLess(soft[1], 1.0)
        self.assertGreater(soft[2], soft[1])
        self.assertEqual(feather_matte(matte, 0), matte)
    def test_temporal_smooth_converges(self):
        prev = self.solid(0.0); cur = self.solid(1.0)
        m = prev
        for _ in range(20):
            m = temporal_smooth(m, cur, alpha=0.5)
        self.assertAlmostEqual(m[0][0], 1.0, places=5)
        self.assertEqual(temporal_smooth(prev, cur, 1.0), cur)
        self.assertEqual(temporal_smooth(prev, cur, 0.0), prev)
    def test_threshold_knee_monotonic(self):
        row = [[i/10 for i in range(11)]]
        out = threshold_matte(row, lo=0.35, hi=0.65)[0]
        self.assertEqual(out[0], 0.0); self.assertEqual(out[-1], 1.0)
        self.assertEqual(out, sorted(out))
        self.assertAlmostEqual(out[5], 0.5)              # mid-knee
        with self.assertRaises(ValueError):
            threshold_matte(row, lo=0.7, hi=0.3)
    def test_spill_suppress_fringe(self):
        fg = [[(100, 220, 90, 255)]]                     # green fringe
        out = spill_suppress(fg, [[0.5]], spill_color=(0,255,0))
        self.assertLess(out[0][0][1], 220)               # green pulled down
        self.assertEqual(out[0][0][1], 100)              # capped at max other
        solid = spill_suppress(fg, [[1.0]], spill_color=(0,255,0))
        self.assertEqual(solid[0][0][1], 220)            # solid fg untouched
    def test_matte_coverage(self):
        cov = matte_coverage([[1.0, 0.0], [0.5, 1.0]])
        self.assertAlmostEqual(cov["mean"], 0.625)
        self.assertAlmostEqual(cov["fg_frac"], 0.5)
        self.assertAlmostEqual(cov["edge_frac"], 0.25)

from native.lut import (LUT, less_red, less_green, less_blue, more_warm,
                        more_cold, more_vibrant, purple_grade_lut)

class TestLUT(unittest.TestCase):
    def test_identity_passthrough(self):
        lut = LUT.identity(17)
        for px in [(0,0,0,255), (255,255,255,255), (12,200,99,128),
                   (77,77,77,255)]:
            self.assertEqual(lut.apply_pixel(px), px)
    def test_trilinear_midpoint(self):
        # size-2 cube: black corner lifted to 0.2 gray, rest identity.
        data = [(0.2,0.2,0.2)] + [(r,g,b) for b in (0,1) for g in (0,1)
                                   for r in (0,1)][1:]
        lut = LUT(2, data)
        mid = lut.apply_pixel((128,128,128,255))   # ~0.5 each axis
        # corner weight (1-.5)^3=0.125 -> 0.5 + 0.125*0.2 = 0.525
        self.assertAlmostEqual(mid[0]/255, 0.525, delta=0.01)
        self.assertEqual(lut.apply_pixel((255,255,255,255))[:3],
                         (255,255,255))
    def test_cube_roundtrip(self):
        lut = more_warm(0.5, size=9)
        text = lut.to_cube()
        self.assertIn("LUT_3D_SIZE 9", text)
        back = LUT.from_cube(text)
        self.assertEqual(back.size, 9)
        self.assertEqual(back.title, "MoreWarm")
        for px in [(200,100,50,255), (10,20,30,255)]:
            self.assertEqual(back.apply_pixel(px), lut.apply_pixel(px))
        dom = LUT.from_cube("LUT_3D_SIZE 2\nDOMAIN_MIN 0 0 0\n"
                            "DOMAIN_MAX 1 1 1\n" + "0 0 0\n"*8)
        self.assertEqual(dom.domain_max, (1.0,1.0,1.0))
    def test_cast_removal_direction(self):
        reddish = (220, 120, 110, 255)
        out = less_red(1.0).apply_pixel(reddish)
        self.assertLess(out[0], 220)               # red excess pulled
        self.assertEqual(out[1:], reddish[1:])     # others untouched
        self.assertLess(less_green(1.0).apply_pixel((110,220,120,255))[1],
                        220)
        self.assertLess(less_blue(1.0).apply_pixel((110,120,220,255))[2],
                        220)
        neutral = (128,128,128,255)                # no cast, no change
        self.assertEqual(less_red(1.0).apply_pixel(neutral), neutral)
    def test_warm_cold_direction(self):
        px = (128,128,128,255)
        warm = more_warm(1.0).apply_pixel(px)
        cold = more_cold(1.0).apply_pixel(px)
        self.assertGreater(warm[0], warm[2])
        self.assertGreater(cold[2], cold[0])
    def test_vibrant_skin_protection(self):
        lut = more_vibrant(1.0)
        skin = (198, 134, 102, 255)                # skin hue band
        sat = (40, 180, 60, 255)                   # saturated green
        skin_move = sum(abs(a-b) for a,b in
                        zip(lut.apply_pixel(skin)[:3], skin[:3]))
        sat_move = sum(abs(a-b) for a,b in
                       zip(lut.apply_pixel(sat)[:3], sat[:3]))
        self.assertLessEqual(skin_move, 6)         # skin near-unchanged
        self.assertGreater(sat_move, skin_move + 5)
    def test_intensity_zero_original(self):
        lut = purple_grade_lut()
        px = (30, 30, 40, 200)
        self.assertEqual(lut.apply_pixel(px, intensity=0.0), px)
        graded = lut.apply_pixel(px)
        self.assertGreater(graded[2], px[2])       # shadows lift purple
        self.assertEqual(graded[3], 200)           # alpha preserved
        img = lut.apply_image([[px]], intensity=0.5)
        self.assertTrue(px[2] < img[0][0][2] < graded[2])
        with self.assertRaises(ValueError):
            lut.apply_pixel(px, intensity=1.5)

from native.alerts import (StreamEvent, AlertQueue, Labels, Moderation,
                           Giveaway, StreamTarget, multistream)

class TestAlerts(unittest.TestCase):
    def test_queue_priority_and_duration(self):
        q = AlertQueue(gap=0.5)
        q.push(StreamEvent("follow", "a", ts=0))
        q.push(StreamEvent("raid", "b", amount=200, ts=0))
        st = q.state_at(0)
        self.assertEqual(st["alert"].kind, "raid")     # priority first
        self.assertAlmostEqual(st["progress"], 0.0)
        st = q.state_at(5)                              # raid 10s
        self.assertAlmostEqual(st["progress"], 0.5)
        st = q.state_at(10.4)                           # gap after raid
        self.assertIsNone(st["alert"])
        st = q.state_at(10.5)
        self.assertEqual(st["alert"].kind, "follow")
        st = q.state_at(15)                             # follow 4s done
        self.assertIsNone(st["alert"]); self.assertEqual(st["pending"], 0)
    def test_follow_coalesce(self):
        q = AlertQueue(coalesce_window=10)
        q.push(StreamEvent("tip", "whale", amount=50, ts=0))
        self.assertEqual(q.push(StreamEvent("follow", "a", ts=1)), "queued")
        self.assertEqual(q.push(StreamEvent("follow", "b", ts=3)),
                         "coalesced")
        self.assertEqual(q.push(StreamEvent("follow", "c", ts=30)),
                         "queued")                      # outside window
        q.state_at(0)                                   # tip plays
        st = q.state_at(8.5)                            # tip 8s + gap
        self.assertEqual(st["alert"].kind, "follow")
        self.assertEqual(st["count"], 2)
    def test_labels_and_goal(self):
        lab = Labels(goal_kind="tip", goal_target=100)
        lab.feed(StreamEvent("follow", "a"))
        lab.feed(StreamEvent("tip", "b", amount=30))
        lab.feed(StreamEvent("tip", "c", amount=50))
        lab.feed(StreamEvent("tip", "b", amount=30))    # b total 60 > c
        lab.feed(StreamEvent("sub", "d"))
        self.assertEqual(lab.latest_follower, "a")
        self.assertEqual(lab.latest_tipper, "b")
        self.assertEqual(lab.latest_subscriber, "d")
        self.assertEqual(lab.top_tipper, ("b", 60))
        goal = lab.goal_progress()
        self.assertEqual(goal["current"], 110)
        self.assertEqual(goal["fraction"], 1.0)
        self.assertTrue(goal["reached"])
    def test_moderation_actions(self):
        mod = Moderation(banned_words=["scamword"])
        self.assertEqual(mod.check("u", "hello chat")["action"], "allow")
        r = mod.check("u", "get SCAMWORD here")
        self.assertEqual(r["action"], "timeout")
        self.assertEqual(r["seconds"], 600)
        self.assertEqual(mod.check("u", "see evil.com now")["action"],
                         "delete")
        self.assertEqual(mod.check("u", "see evil.com", is_sub=True)
                         ["action"], "allow")
        self.assertEqual(mod.check("u", "THIS IS ALL CAPS SHOUTING")
                         ["action"], "delete")
        self.assertEqual(mod.check("u", "scamword", is_mod=True)["action"],
                         "allow")
    def test_giveaway_seeded_deterministic(self):
        def run():
            g = Giveaway(keyword="!enter", seed=42)
            for u in ["a","b","c","d","e"]:
                self.assertTrue(g.enter(u, "!enter please"))
            self.assertFalse(g.enter("a", "!enter"))    # dedupe
            self.assertFalse(g.enter("z", "hello"))     # no keyword
            return g.draw(2), g.draw(1)
        first, second = run(), run()
        self.assertEqual(first, second)                 # seeded
        self.assertEqual(len(set(first[0] + first[1])), 3)  # no repeats
    def test_multistream_sum(self):
        targets = [StreamTarget("twitch", 6000), StreamTarget("youtube", 6000),
                   StreamTarget("kick", 4500)]
        r = multistream(targets, uplink_mbps=40)
        self.assertAlmostEqual(r["total_mbps"], 17. - 0.02, places=2)
        self.assertTrue(r["fits"]); self.assertTrue(r["comfortable"])
        tight = multistream(targets, uplink_mbps=18)
        self.assertTrue(tight["fits"]); self.assertFalse(tight["comfortable"])
        over = multistream(targets, uplink_mbps=10)
        self.assertFalse(over["fits"])

from native.loudness import (integrated, momentary, short_term,
    loudness_range, true_peak_dbtp, gain_to_target, normalize, measure)

class TestLoudness(unittest.TestCase):
    SR = 48000
    def sine(self, amp, freq=1000, dur=4.0):
        return [amp * math.sin(2 * math.pi * freq * i / self.SR)
                for i in range(int(self.SR * dur))]
    def test_full_scale_sine_integrated(self):
        # 1 kHz full-scale sine, mono: ~-3.0 LUFS (BS.1770 reference)
        self.assertAlmostEqual(integrated(self.sine(1.0)), -3.0, delta=0.5)
        self.assertAlmostEqual(integrated(self.sine(0.1)), -23.0, delta=0.5)
    def test_doubling_amplitude_adds_6db(self):
        d = integrated(self.sine(0.5)) - integrated(self.sine(0.25))
        self.assertAlmostEqual(d, 6.02, delta=0.1)
    def test_silence_gated_out(self):
        self.assertEqual(integrated([0.0] * self.SR * 2), float("-inf"))
        # loud half + silent half: gate keeps integrated near loud level
        mix = self.sine(0.5, dur=2.0) + [0.0] * self.SR * 2
        self.assertAlmostEqual(integrated(mix), integrated(self.sine(0.5)),
                               delta=0.5)
    def test_series_and_lra_constant(self):
        s = self.sine(0.5)
        self.assertTrue(momentary(s)); self.assertTrue(short_term(s))
        self.assertAlmostEqual(loudness_range(s), 0.0, delta=0.1)
        dyn = self.sine(0.05, dur=4.0) + self.sine(0.9, dur=4.0)
        self.assertGreater(loudness_range(dyn), 5.0)
    def test_true_peak_and_gain(self):
        self.assertAlmostEqual(true_peak_dbtp(self.sine(0.5)), -6.02,
                               delta=0.1)
        self.assertAlmostEqual(gain_to_target(-23.0), 9.0, places=6)
        self.assertAlmostEqual(gain_to_target(-14.0), 0.0, places=6)
    def test_normalize_to_youtube_target(self):
        out, gain, limited = normalize(self.sine(0.1))
        self.assertFalse(limited)
        self.assertAlmostEqual(gain, 9.0, delta=0.5)
        self.assertAlmostEqual(integrated(out), -14.0, delta=0.2)
        # ceiling caps gain on peaky quiet material
        peaky = self.sine(0.05, dur=4.0); peaky[1000] = 0.99
        out2, gain2, limited2 = normalize(peaky)
        self.assertTrue(limited2)
        self.assertLessEqual(true_peak_dbtp(out2), -0.99)
    def test_measure_readout(self):
        m = measure(self.sine(0.5))
        self.assertAlmostEqual(m["integrated_lufs"], -9.02, delta=0.5)
        self.assertAlmostEqual(m["gain_to_target_db"], -4.98, delta=0.5)
        self.assertEqual(m["target_lufs"], -14.0)

from native.editing import (Clip, shot_sequence, beat_grid, find_dips,
    snap_cuts, Chapter, chapter_plan, grade_preset, GRADE_PRESETS,
    capture_checklist, sound_layer)

class TestEditing(unittest.TestCase):
    def test_shot_sequence_equal_lengths(self):
        clips = [Clip("a", 2.0, "pour"), Clip("b", 1.0, "pour"),
                 Clip("c", 3.0, "pour")]
        seq = shot_sequence(clips)
        self.assertEqual(seq["cut_len"], 1.0)  # shortest wins
        for _, s, e in seq["trims"]:
            self.assertAlmostEqual(e - s, 1.0)
        self.assertEqual(seq["trims"][0], ("a", 0.5, 1.5))  # center
        self.assertEqual(seq["total"], 3.0)
        self.assertEqual(seq["cuts"], [1.0, 2.0])
        self.assertTrue(seq["one_action"])
        seq2 = shot_sequence(clips, target_len=0.5, anchor="tail")
        self.assertEqual(seq2["trims"][2], ("c", 2.5, 3.0))
        self.assertFalse(shot_sequence(
            [Clip("a", 1, "x"), Clip("b", 1, "y")])["one_action"])
    def test_beat_grid_spacing(self):
        beats = beat_grid(120, 2.0)
        self.assertEqual(beats, [0.0, 0.5, 1.0, 1.5, 2.0])  # 60/120
        self.assertEqual(beat_grid(60, 2.0, offset=0.25),
                         [0.25, 1.25])
        self.assertEqual(len(beat_grid(120, 1.0, subdivision=2)), 5)
    def test_find_dips_synthetic(self):
        energy = [1.0]*5 + [0.1] + [1.0]*5 + [0.9] + [1.0]*5
        dips = find_dips(energy, window=3, threshold=0.5,
                         sample_period=0.5)
        self.assertEqual(dips, [2.5])  # deep dip only, shallow ignored
        self.assertEqual(find_dips([1.0]*10), [])
    def test_snap_cuts_tolerance_only(self):
        out = snap_cuts([0.48, 0.9], beat_grid(120, 2.0), tolerance=0.15)
        self.assertEqual(out[0], (0.48, 0.5, True))
        self.assertEqual(out[1], (0.9, 1.0, True))
        far = snap_cuts([0.75], beat_grid(120, 2.0), tolerance=0.1)
        self.assertEqual(far[0], (0.75, 0.75, False))
    def test_chapter_validation_and_allocation(self):
        good = [Chapter(f"ch{i}", songs=["s1", "s2"],
                        sequence=["shot"], weight=w)
                for i, w in enumerate((1, 2, 1))]
        plan = chapter_plan(good, total_runtime=240)
        self.assertTrue(plan["valid"], plan["errors"])
        self.assertEqual([c["runtime"] for c in plan["chapters"]],
                         [60.0, 120.0, 60.0])
        self.assertEqual(plan["chapters"][2]["start"], 180.0)
        self.assertEqual(plan["song_count"], 6)
        bad = chapter_plan([Chapter("only", songs=["one"], sequence=[])])
        self.assertFalse(bad["valid"])
        self.assertEqual(len(bad["errors"]), 3)
    def test_grade_preset_changes_pixel(self):
        px = (100, 110, 130, 255)
        for name in GRADE_PRESETS:
            lut = grade_preset(name)
            if name == "none":
                self.assertEqual(lut.apply_pixel(px), px)
            else:
                self.assertNotEqual(lut.apply_pixel(px), px)
        lut = grade_preset("nougen-purple")
        self.assertEqual(lut.apply_pixel(px, intensity=0.0), px)
        with self.assertRaises(ValueError):
            grade_preset("bogus")
    def test_checklist_and_sound_layer(self):
        full = capture_checklist({"light": 1, "practicals": 1,
            "color_objects": 1, "framing": 1, "music_first": 1})
        self.assertEqual(full["score"], 1.0); self.assertTrue(full["ready"])
        part = capture_checklist({"light": 1})
        self.assertAlmostEqual(part["score"], 0.3)
        self.assertEqual(part["next"], "practicals")
        events = sound_layer([1.0, 2.0], total=3.0,
                             chapter_starts=[0.0, 2.0])
        kinds = [e["kind"] for e in events]
        self.assertEqual(kinds.count("whoosh"), 2)
        self.assertEqual(kinds.count("impact"), 2)
        self.assertEqual(kinds.count("riser"), 1)  # none into t=0
        self.assertIn("ambience", kinds)

from native.timeline import (Clip as TimelineClip, Timeline, KeyframeTrack,
    Transform, SpeedRamp, reframe, mirror_point, blend_pixel, blend_image,
    BLEND_MODES, mask_alpha, hsl_adjust_pixel, export_preset,
    EXPORT_PRESETS)
from native.encode import validate as encode_validate

class TestTimeline(unittest.TestCase):
    def test_clip_math_and_split(self):
        c = TimelineClip("a", start=2, duration=4, source_in=10, speed=2)
        self.assertEqual(c.end, 6); self.assertEqual(c.source_out, 18)
        self.assertEqual(c.source_time_at(3), 12)
        self.assertIsNone(c.source_time_at(6))
        l, r = c.split(4)
        self.assertEqual((l.duration, r.start, r.source_in), (2, 4, 14))
        self.assertEqual(l.source_out, r.source_in)  # seamless
        with self.assertRaises(ValueError): c.split(2)
    def test_trim_and_speed(self):
        c = TimelineClip("a", start=0, duration=4, source_in=0, speed=1)
        t = c.trim(head=1, tail=1)
        self.assertEqual((t.start, t.duration, t.source_in), (1, 2, 1))
        fast = c.with_speed(2, keep="source")
        self.assertEqual(fast.duration, 2)
        self.assertEqual(c.with_speed(2).source_out, 8)
        with self.assertRaises(ValueError): c.trim(head=4)
    def test_timeline_ops(self):
        tl = Timeline()
        a = tl.add(TimelineClip("a", 0, 2)); b = tl.add(TimelineClip("b", 2, 3))
        d = tl.add(TimelineClip("d", 7, 1))
        self.assertEqual(tl.duration, 8)
        self.assertEqual(tl.gaps(), [(5, 7)])
        self.assertEqual(tl.clip_at(2.5).name, "b")
        l, r = tl.split_at(3)
        self.assertEqual((l.duration, r.duration), (1, 2))
        self.assertIsNone(tl.split_at(6))  # in the gap
        tl.ripple_delete(l)
        self.assertEqual(tl.clip_at(2.5).name, "b")  # r shifted to 2
        self.assertEqual(tl.duration, 7)
        over = Timeline([[TimelineClip("x", 0, 3), TimelineClip("y", 2, 3)]])
        self.assertEqual(len(over.overlaps()), 1)
    def test_keyframes(self):
        tr = KeyframeTrack("opacity")
        tr.add(0, 0.0); tr.add(2, 1.0, interp="hold"); tr.add(4, 0.5)
        self.assertEqual(tr.value_at(-1), 0.0)
        self.assertEqual(tr.value_at(1), 0.5)      # linear midpoint
        self.assertEqual(tr.value_at(3), 1.0)      # hold
        self.assertEqual(tr.value_at(99), 0.5)
        ez = KeyframeTrack("scale"); ez.add(0, 1, interp="ease-out-expo"); ez.add(1, 2)
        self.assertGreater(ez.value_at(0.5), 1.9)  # expo front-loaded
        tf = Transform(); tf.key("x", 0, 0); tf.key("x", 1, 100)
        st = tf.state_at(0.5)
        self.assertEqual(st["x"], 50); self.assertEqual(st["opacity"], 1.0)
        with self.assertRaises(ValueError): KeyframeTrack("bogus")
    def test_speed_ramp(self):
        ramp = SpeedRamp([(0, 1.0), (2, 3.0), (4, 1.0)])
        self.assertEqual(ramp.speed_at(1), 2.0)
        self.assertEqual(ramp.speed_at(99), 1.0)
        # integral 0..2: avg speed 2 * 2s = 4; 0..4 adds avg 2*2=4
        self.assertAlmostEqual(ramp.source_time_at(2), 4.0)
        self.assertAlmostEqual(ramp.source_time_at(4), 8.0)
        self.assertAlmostEqual(ramp.timeline_duration(8.0), 4.0, places=4)
        const = SpeedRamp([(0, 0.5)])
        self.assertAlmostEqual(const.source_time_at(10), 5.0)
    def test_reframe_and_mirror(self):
        x, y, w, h = reframe(1920, 1080, "9:16")
        self.assertAlmostEqual(w / h, 9 / 16); self.assertEqual(h, 1080)
        self.assertAlmostEqual(x, (1920 - w) / 2)
        x2, _, w2, _ = reframe(1920, 1080, "9:16", focal=(0.0, 0.5))
        self.assertEqual(x2, 0.0)  # clamped to edge
        _, y3, w3, h3 = reframe(1080, 1920, "16:9")
        self.assertEqual(w3, 1080); self.assertAlmostEqual(h3, 607.5)
        self.assertEqual(reframe(1000, 1000, "1:1"), (0.0, 0.0, 1000.0, 1000.0))
        self.assertEqual(mirror_point(10, 20, 100, 50), (90, 20))
    def test_blend_modes(self):
        base, top = (128, 64, 255, 255), (128, 128, 128, 255)
        self.assertEqual(blend_pixel("normal", base, top)[:3], (128, 128, 128))
        self.assertEqual(blend_pixel("multiply", (255, 255, 255, 255), top)[:3], top[:3])
        self.assertEqual(blend_pixel("multiply", (0, 0, 0, 255), top)[:3], (0, 0, 0))
        self.assertEqual(blend_pixel("screen", (0, 0, 0, 255), top)[:3], top[:3])
        self.assertEqual(blend_pixel("overlay", (128, 128, 128, 255), top)[:3], (128, 128, 128))
        self.assertEqual(blend_pixel("difference", base, base)[:3], (0, 0, 0))
        half = blend_pixel("normal", (0, 0, 0, 255), (200, 200, 200, 255), opacity=0.5)
        self.assertEqual(half[:3], (100, 100, 100))
        img = blend_image("screen", [[base]], [[top]])
        self.assertEqual(img[0][0][3], 255)
        with self.assertRaises(ValueError): blend_pixel("bogus", base, top)
    def test_masks(self):
        g = mask_alpha("rect", 10, 10, rect=(2, 2, 6, 6))
        self.assertEqual(g[5][5], 1.0); self.assertEqual(g[0][0], 0.0)
        e = mask_alpha("ellipse", 21, 21, rect=(0, 0, 21, 21))
        self.assertEqual(e[10][10], 1.0); self.assertEqual(e[0][0], 0.0)
        f = mask_alpha("rect", 10, 10, rect=(2, 2, 6, 6), feather=4)
        self.assertTrue(0.0 < f[1][5] < 1.0)  # soft edge
        inv = mask_alpha("rect", 10, 10, rect=(2, 2, 6, 6), invert=True)
        self.assertEqual(inv[5][5], 0.0); self.assertEqual(inv[0][0], 1.0)
    def test_hsl(self):
        red = (255, 0, 0, 255)
        self.assertEqual(hsl_adjust_pixel(red), red)
        green = hsl_adjust_pixel(red, hue_shift=120)
        self.assertEqual(green, (0, 255, 0, 255))
        grey = hsl_adjust_pixel(red, saturation=0)
        self.assertEqual(grey[0], grey[1]); self.assertEqual(grey[1], grey[2])
        dark = hsl_adjust_pixel((200, 200, 200, 255), lightness=-0.2)
        self.assertLess(dark[0], 200)
    def test_export_presets(self):
        for name in EXPORT_PRESETS:
            p = export_preset(name)
            self.assertEqual(encode_validate(p), [], name)
            self.assertEqual(p.pixel_format, "yuv420p")
        yt, tt = export_preset("youtube"), export_preset("tiktok")
        self.assertGreater(yt.width, yt.height)
        self.assertGreater(tt.height, tt.width)
        self.assertEqual(export_preset("tiktok", fps=60).fps, 60)
        with self.assertRaises(ValueError): export_preset("bogus")

from native.director import (EditRoom, Director, PHASES, measure_style,
    style_check, Shot, validate_storyboard, apply_note, align_drop,
    duck_gain, qa_check, Cast, CastMember, quote, OFFERS)

class TestDirector(unittest.TestCase):
    def test_edit_room(self):
        r = EditRoom(contents={"input": ["raw.mp4"], "reference": ["ref.mp4"]})
        v = r.validate()
        self.assertTrue(v["ok"]); self.assertEqual(v["paths"]["output"], "edit-room/output")
        bad = EditRoom(contents={"output": ["stale.mp4"]}).validate()
        self.assertFalse(bad["ok"]); self.assertTrue(bad["warnings"])
    def test_phase_gates(self):
        d = Director()
        self.assertEqual(d.phase, "transcript")
        with self.assertRaises(ValueError): d.advance("build")  # no skipping
        for _ in range(4): d.advance()          # -> notes
        self.assertEqual(d.phase, "notes")
        with self.assertRaises(ValueError): d.advance()  # not approved
        d.answer("storyboard approved?", True)
        d.advance(); d.advance()                # approved -> build
        self.assertEqual(d.phase, "build")
        d.advance()                             # qa
        with self.assertRaises(ValueError): d.advance()  # qa not passed
        d.pass_qa(); d.advance(); d.advance()
        self.assertEqual(d.phase, "skill-save")
        self.assertEqual(d.history, list(PHASES))
    def test_style_measure(self):
        # donor ad: 41s, 18 cuts, whip transitions 3-6 frames at 25fps
        shots = [41 / 19] * 19
        n = measure_style(shots, transition_frames=[3, 6, 12, 4], fps=25,
                          palette=("#7C3AED",), font="Google Sans")
        self.assertEqual(n.cuts, 18)
        self.assertAlmostEqual(n.duration, 41.0)
        self.assertAlmostEqual(n.cuts_per_min, 18 / 41 * 60)
        self.assertEqual(n.whip_transitions, 3)
        self.assertTrue(style_check(n, shots)["ok"])
        self.assertFalse(style_check(n, [10.0, 10.0])["ok"])
    def _board(self):
        mk = lambda i, st, kind="shot", motion=0.8: Shot(
            id=str(i), start=st, duration=2.0, visual="v", words="w",
            transition="cut", sound="whoosh", motion=motion, kind=kind)
        return [mk(1, 0), mk(2, 2), mk(3, 16, kind="big-hit")]
    def test_storyboard_rules(self):
        self.assertTrue(validate_storyboard(self._board())["ok"])
        still = self._board(); still[0].motion = 0.0; still[1].motion = 0.1
        # opening shot still moving? shot1 motion 0, shot2 starts at 2.0
        self.assertIn("first 2 seconds must move",
                      validate_storyboard(still)["violations"])
        logo = self._board(); logo[0].kind = "logo"
        self.assertIn("no logo intro", validate_storyboard(logo)["violations"])
        nohit = self._board(); nohit[2].kind = "shot"
        self.assertTrue(any("big hit" in x for x in
                            validate_storyboard(nohit)["violations"]))
        bare = self._board(); bare[1].sound = ""
        self.assertIn("shot 2: missing sound",
                      validate_storyboard(bare)["violations"])
    def test_note_fix_targeting(self):
        board = self._board()
        out, reply = apply_note(board, "2", "text comes in too late",
                                {"words": "fixed words"})
        self.assertEqual(out[1].words, "fixed words")
        self.assertIs(out[0], board[0]); self.assertIs(out[2], board[2])
        self.assertEqual(reply["others_untouched"], 2)
        with self.assertRaises(ValueError): apply_note(board, "99", "x", {})
    def test_drop_and_duck(self):
        a = align_drop(track_drop_at=30.0, big_moment_at=15.0)
        self.assertEqual(a["offset"], -15.0); self.assertEqual(a["drop_lands_at"], 15.0)
        g = duck_gain(voice_db=-12.0, under_db=14.0)
        self.assertEqual(g["music_db"], -26.0)
    def test_qa_check(self):
        ok = qa_check(cut_frames_checked=9, cuts=9, integrated_lufs=-14.2,
                      text_boxes=[(200, 200, 400, 80)],
                      voice_words=["hello", "world"],
                      final_words=["Hello", "world."])
        self.assertTrue(ok["ok"], ok)
        bad = qa_check(cut_frames_checked=3, cuts=9, integrated_lufs=-8.0,
                       text_boxes=[(10, 10, 400, 80)], black_frames=2,
                       voice_words=["hello", "missing", "world"],
                       final_words=["hello", "world"])
        self.assertFalse(bad["ok"]); self.assertEqual(bad["missing_words"], ["missing"])
        self.assertEqual(len(bad["violations"]), 5)
    def test_cast_consistency(self):
        cast = Cast([CastMember("Sam", "tired office worker", "sam.png"),
                     CastMember("Bit", "tiny robot, cyan face, no legs", "bit.png")],
                    set_reference="office.png", style="flat cartoon")
        p1 = cast.scene_prompt("s1", "Sam hires Bit")
        self.assertIn("ref:sam.png", p1); self.assertIn("set ref:office.png", p1)
        cast.scene_prompt("s2", "Bit works all night")
        r = cast.remake_scene("s1", "Sam hires Bit, wider")
        self.assertEqual(r["untouched"], ["s2"])
        with self.assertRaises(ValueError): cast.remake_scene("s9", "x")
    def test_offers(self):
        q = quote("short-form-edit", 3)
        self.assertEqual((q["low"], q["high"]), (180, 360))
        self.assertEqual(OFFERS["brand-ad"]["low"], 470)
        self.assertIn("unverified", q["source"])
        with self.assertRaises(ValueError): quote("bogus")

from native.generate import (classify, plan, refine_action, RefineLoop,
    quality_estimate, bon_quality, allocate_compute, bon_vs_reasoning,
    RefSlot, compose_spec, edit_spec, seal_record, seal_encode,
    seal_decode, seal_verify, VideoSpec)

class TestGenerate(unittest.TestCase):
    def test_classify_and_plan_route(self):
        self.assertIn("code-rendered", classify("poster with a QR code"))
        self.assertIn("search-grounding", classify("latest summer 2026 trends"))
        self.assertIn("multi-reference", classify("compose", references=4))
        self.assertEqual(classify("a cat"), ["plain"])
        p = plan("chart of current prices", references=2)
        steps = [s["step"] for s in p["steps"]]
        self.assertLess(steps.index("search"), steps.index("generate"))
        self.assertLess(steps.index("code-render"), steps.index("generate"))
        self.assertEqual(steps[-1], "seal")
        e = plan("change the sign text", references=1, editing=True)
        self.assertIn("edit", [s["step"] for s in e["steps"]])
    def test_refine_policy(self):
        self.assertEqual(refine_action("local"), "local-edit")
        self.assertEqual(refine_action("global"), "regenerate")
        self.assertEqual(refine_action("factual"), "tool-call")
        with self.assertRaises(ValueError): refine_action("vibes")
        loop = RefineLoop(max_iterations=3)
        self.assertEqual(loop.step("local")["action"], "local-edit")
        self.assertEqual(loop.step("local")["action"], "regenerate")  # widen
        self.assertTrue(loop.step(accepted=True)["done"])
        loop2 = RefineLoop(max_iterations=1)
        loop2.step("global")
        self.assertEqual(loop2.step("global")["action"],
                         "stop-max-iterations")
    def test_compute_allocation(self):
        a = allocate_compute(2.0)
        total = a["reasoning"] + a["tools"] + a["refinement"] + a["best_of_n"]
        self.assertAlmostEqual(total, 2.0)
        self.assertGreater(a["reasoning"], a["best_of_n"])
        # log-linear: doubling adds a constant
        self.assertAlmostEqual(quality_estimate(4) - quality_estimate(2),
                               quality_estimate(2) - quality_estimate(1))
        # BoN saturates: gain 8->16 far below gain 1->2... (2->4)
        self.assertLess(bon_quality(16) - bon_quality(8),
                        bon_quality(4) - bon_quality(2))
        self.assertEqual(bon_vs_reasoning(8.0)["winner"], "reasoning")
    def test_compose_spec(self):
        spec = compose_spec(["person", RefSlot("person", "a.png"),
                             "riding", RefSlot("object", "bike.png"),
                             "wearing", RefSlot("clothing", "hat.png"),
                             "in style of", RefSlot("style", "draw.png")])
        self.assertTrue(spec["ok"], spec)
        self.assertEqual(spec["roles"],
                         ["person", "object", "clothing", "style"])
        self.assertFalse(compose_spec(["just text"])["ok"])
        with self.assertRaises(ValueError): RefSlot("vibe", "x.png")
    def test_edit_spec(self):
        ok = edit_spec("change sign to $3.00 ALL DAY", "sign region",
                       ["dog", "background", "lighting"])
        self.assertTrue(ok["ok"])
        bad = edit_spec("change sign", "sign", [])
        self.assertFalse(bad["ok"])
        self.assertTrue(any("preserve" in v for v in bad["violations"]))
    def test_seal_record(self):
        rec = seal_record(b"pixels", "muse-image", "2026-12-14T10:05:00Z",
                          parent_refs=["ref.png"], prompt="a cat")
        self.assertTrue(rec["ai_generated"])
        payload = seal_encode(rec)
        self.assertEqual(seal_decode(payload), rec)
        self.assertTrue(seal_verify(rec, b"pixels"))
        self.assertFalse(seal_verify(rec, b"other"))
        with self.assertRaises(ValueError): seal_decode("nope")
    def test_video_spec(self):
        spec = VideoSpec(
            "mother duck leads ducklings to a curb", duration_s=10,
            aspect="16:9", camera="handheld",
            audio={"native": True, "dialogue": "", "foley": "soft quacks",
                   "music": ""},
            count_locks={"ducklings": 5},
            sync_points=[{"at_s": 8.0, "audio": "hop thud",
                          "visual": "fifth duckling hops up"}])
        self.assertTrue(spec.validate()["ok"], spec.validate())
        prompt = spec.render_prompt()
        self.assertIn("Exactly 5 ducklings", prompt)
        self.assertIn("AUDIO:", prompt)
        bad = VideoSpec("x", duration_s=10, camera="drone-spin",
                        count_locks={"cats": 0},
                        sync_points=[{"at_s": 99, "audio": "a",
                                      "visual": ""}])
        self.assertGreaterEqual(len(bad.validate()["violations"]), 3)

from native.ad import (AdPlan, AD_STEPS, ReferenceSheet,
    check_identity_anchor, SceneSpec, scene_prompt, build_scene_prompts,
    NO_TEXT_RULE, CaptionStyle, EditSpec, caption_fix, Draft,
    DRAFT_TRACKS, fix_route, save_style_skill, load_style_skill)

IDENTITY = ("A handmade woven rattan basket with a braided rim and "
            "two looped handles, warm honey color.")

class TestAd(unittest.TestCase):
    def test_plan_gates(self):
        plan = AdPlan("basket", "one basket for every chapter of home",
                      ["first apartment", "old couple close-up"])
        self.assertEqual([s["step"] for s in plan.steps()],
                         list(AD_STEPS))
        # nothing made before its gate: choices unanswered
        self.assertFalse(plan.can_make("reference-sheet"))
        with self.assertRaises(ValueError):
            plan.approve("reference-sheet")       # gate unanswered
        plan.choose("reference-sheet", image_model="seedream-5.0",
                    resolution="2K", aspect="16:9")
        with self.assertRaises(ValueError):
            plan.approve("scenes")                # out of order
        plan.approve("reference-sheet")
        self.assertTrue(plan.can_make("reference-sheet"))
        self.assertFalse(plan.can_make("scenes"))
    def test_reference_sheet(self):
        sheet = ReferenceSheet("woven rattan basket", IDENTITY,
                               source_photos=["a.jpg", "b.jpg", "c.jpg"])
        self.assertTrue(sheet.validate()["ok"])
        p = sheet.prompt()
        for frag in ("front", "side", "high angle", "plain light gray",
                     "braided rim"):
            self.assertIn(frag, p)
        thin = ReferenceSheet("basket", "a basket")
        self.assertFalse(thin.validate()["ok"])
    def test_scene_prompts_anchor(self):
        sheet = ReferenceSheet("woven rattan basket", IDENTITY)
        scenes = [SceneSpec("girl moves into first apartment",
                            sound="door bumps the wall, footsteps"),
                  SceneSpec("kids throw plushes in the basket"),
                  SceneSpec("close-up of just the basket",
                            duration_s=7)]
        built = build_scene_prompts(scenes, sheet,
                                    last_extra_reference="listing.jpg")
        self.assertTrue(built["identity_anchor"]["ok"])
        self.assertEqual(built["total_duration_s"], 27)
        for s in built["scenes"]:
            self.assertIn(IDENTITY, s["prompt"])       # verbatim anchor
            self.assertIn("mid-action", s["prompt"])
            self.assertIn("3 quick handheld shots", s["prompt"])
            self.assertIn(NO_TEXT_RULE, s["prompt"])   # no baked text
            self.assertEqual(s["references"][0], "reference-sheet")
        self.assertIn("Sound: door bumps", built["scenes"][0]["prompt"])
        # last scene also matches the listing photo
        self.assertEqual(built["scenes"][-1]["references"],
                         ["reference-sheet", "listing.jpg"])
        # anchor check catches a prompt that dropped the identity
        bad = check_identity_anchor(["a basket in a kitchen"], IDENTITY)
        self.assertEqual(bad["missing_in_scenes"], [0])
    def test_edit_spec(self):
        spec = EditSpec(scene_order=[0, 1, 2, 3, 4],
                        scene_durations=[10, 10, 10, 10, 7],
                        hook_text="POV: the one thing that's been in "
                                  "every home you've lived in",
                        cta_text="Read and Rest — shop the link in bio")
        self.assertTrue(spec.validate()["ok"], spec.validate())
        tl = spec.timeline()
        self.assertEqual(tl["total_s"], 47)
        self.assertEqual(tl["hook"]["end_s"], 2.5)
        self.assertEqual(tl["cta"]["start_s"], 44.0)   # last 3s
        self.assertEqual(tl["vo"]["start_s"], 0.0)     # VO from t=0
        self.assertLess(tl["music"]["gain_db"], tl["vo"]["gain_db"])
        self.assertEqual(tl["music"]["fade_start_s"], 45.5)
        loud = EditSpec([0], [10], music_gain_db=0,
                        transitions=("whip-spin",),
                        captions=CaptionStyle(background_box=True))
        v = loud.validate()["violations"]
        self.assertGreaterEqual(len(v), 3)
    def test_caption_fix(self):
        style = CaptionStyle(background_box=True)
        cues = [{"start_ms": 0, "end_ms": 800, "text": "your first"},
                {"start_ms": 850, "end_ms": 1600, "text": "place never"},
                {"start_ms": 3000, "end_ms": 3800, "text": "feels like"},
                {"start_ms": 3850, "end_ms": 4600, "text": "feels like"}]
        out = caption_fix(style, cues)
        self.assertFalse(out["style"].background_box)
        self.assertAlmostEqual(out["style"].scale, 1.2)
        self.assertEqual(out["gaps_closed"], 2)
        # flicker gap extended shut; identical neighbours merged
        self.assertEqual(out["cues"][0]["end_ms"], 850)
        self.assertEqual(len(out["cues"]), 3)
        self.assertEqual(out["cues"][-1]["end_ms"], 4600)
        # a real pause is left alone
        self.assertEqual(out["cues"][1]["end_ms"], 1600)
    def test_draft_and_fix_route(self):
        d = Draft()
        for t in DRAFT_TRACKS:
            d.add(t, {"item": t})
        self.assertTrue(d.validate()["ok"])
        with self.assertRaises(ValueError):
            d.add("baked-text", {})
        self.assertEqual(
            fix_route("move the hook text to the top third")["route"],
            "hand")
        self.assertEqual(
            fix_route("take the black boxes off all captions and make "
                      "them bigger")["route"], "message")
    def test_style_skill_roundtrip(self):
        style = CaptionStyle(background_box=False, scale=1.2)
        rec = save_style_skill("capcut-caption", style,
                               fixes=["boxes off", "+20% size",
                                      "flicker gaps closed"])
        self.assertEqual(rec["kind"], "caption-style")
        back = load_style_skill(rec)
        self.assertEqual(back.as_dict(), style.as_dict())

class TestChannelGrowthDonor(unittest.TestCase):
    def test_outlier_small_channel(self):
        from native.monetize import outlier_score, retention_target
        o = outlier_score(700_000, 4_000)
        self.assertTrue(o["outlier"]); self.assertEqual(o["views_per_sub"], 175.0)
        self.assertFalse(outlier_score(700_000, 2_000_000)["outlier"])
        self.assertTrue(retention_target(45)["in_band"])
        self.assertFalse(retention_target(20)["in_band"])
    def test_narration_and_upload(self):
        from native.monetize import narration_only, upload_checklist, watch_hours_math
        n = narration_only([{"kind": "narration", "text": "Line one."},
                            {"kind": "subtitle", "text": "[music]"},
                            {"kind": "timestamp", "text": "00:12"}])
        self.assertEqual(n["lines"], 1); self.assertEqual(n["dropped"], 2)
        u = upload_checklist("true-crime.mp4", ["true crime"], "Education",
                             ["true crime"], languages_processed=False)
        self.assertFalse(u["ready_to_go_public"])
        self.assertEqual(watch_hours_math(5)["views_needed"], 48000)
        self.assertEqual(watch_hours_math(4)["views_needed"], 60000)
    def test_title_pattern_money_time_constraint(self):
        from native.monetize import title_pattern, receipts_rule
        t = title_pattern("How My Faceless Channel Made $300/day in "
                          "2 Weeks (Claude Only)")
        self.assertTrue(t["ready"]); self.assertEqual(t["score"], 3)
        g = title_pattern("How to grow a YouTube channel with AI")
        self.assertFalse(g["ready"]); self.assertIn("money", g["missing"])
        self.assertTrue(receipts_rule(True, "tracker-ledger")
                        ["ship_as_fact"])
        r = receipts_rule(False)
        self.assertFalse(r["ship_as_fact"])
        self.assertEqual(r["label"], "unverified")
    def test_outlier_hunt_labeled_unverified(self):
        from native.monetize import OUTLIER_HUNT_2026_12_18, outlier_score
        h = OUTLIER_HUNT_2026_12_18
        self.assertFalse(h["verified"])
        c = h["clean_outlier"]
        self.assertLess(c["subs_before_estimate"], 10_000)
        self.assertTrue(outlier_score(c["views"],
                                      c["subs_before_estimate"])
                        ["outlier"])
