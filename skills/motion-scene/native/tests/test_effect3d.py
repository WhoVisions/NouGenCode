import math, os, sys
import pytest
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from effect3d import *

W, H = 1920.0, 1080.0
def close(a, b, eps=1e-6): return abs(a-b) < eps

def test_identity_corners():
    assert corners(Effect3D(), W, H) == ((0,0),(W,0),(W,H),(0,H))
def test_identity_homography():
    h = homography(Effect3D(), W, H)
    assert apply_homography(h, 100, 200) == (100, 200)
def test_scale_percent():
    cs = corners(Effect3D(scale_x=50, scale_y=50), W, H)
    assert cs[0] == (W/4, H/4) and cs[2] == (3*W/4, 3*H/4)
def test_scale_zero_collapses_center():
    assert all(c == (W/2, H/2) for c in corners(PRESETS["spin_in_start"], W, H))
def test_position_offset():
    cs = corners(Effect3D(position_x=10, position_y=-20), W, H)
    assert cs[0] == (10, -20)
def test_rotation_y_perspective_foreshorten():
    cs = corners(Effect3D(rotation_y=30), W, H)
    left_h = cs[3][1]-cs[0][1]; right_h = cs[2][1]-cs[1][1]
    assert left_h != right_h  # perspective: near edge taller
def test_orthographic_no_perspective_divide():
    cs = corners(Effect3D(mode="orthographic", rotation_y=60), W, H)
    assert close(cs[3][1]-cs[0][1], cs[2][1]-cs[1][1])  # parallel edges equal
    assert close(cs[1][0]-cs[0][0], W*0.5, 1e-6)         # cos60 foreshorten
def test_rotation_z_90_swaps_axes():
    cs = corners(Effect3D(rotation_z=90), W, H)
    assert close(cs[1][0]-cs[0][0], 0, 1e-6)
    assert close(abs(cs[1][1]-cs[0][1]), W, 1e-6)
def test_fov_wider_more_distortion():
    narrow = corners(Effect3D(rotation_y=20, fov_deg=20), W, H)
    wide = corners(Effect3D(rotation_y=20, fov_deg=90), W, H)
    assert narrow != wide
    # extreme FOV + wide source: corner crosses camera plane -> guard fires
    try: corners(Effect3D(rotation_y=30, fov_deg=120), W, H); raise AssertionError()
    except ValueError: pass
def test_position_z_toward_viewer_grows():
    cs = corners(Effect3D(position_z=200), W, H)
    assert cs[1][0] > W and cs[0][0] < 0
def test_camera_plane_guard():
    try: corners(Effect3D(position_z=10**7), W, H); raise AssertionError()
    except ValueError: pass
def test_donor_rotation_limit():
    try: Effect3D(rotation_x=181).validate(); raise AssertionError()
    except ValueError: pass
def test_bad_mode_and_fov():
    for fx in (Effect3D(mode="cornerpin"), Effect3D(fov_deg=0)):
        try: fx.validate(); raise AssertionError()
        except ValueError: pass
def test_homography_matches_corners():
    fx = Effect3D(rotation_x=20, rotation_y=-15, rotation_z=5)
    h = homography(fx, W, H)
    for (sx, sy), (dx, dy) in zip(((0,0),(W,0),(W,H),(0,H)), corners(fx, W, H)):
        px, py = apply_homography(h, sx, sy)
        assert close(px, dx, 1e-6) and close(py, dy, 1e-6)
def test_shear():
    cs = corners(Effect3D(shear_x=0.5), W, H)
    assert cs[0][0] < 0 and cs[2][0] > W
def test_tween_endpoints():
    a, b = PRESETS["spin_in_start"], PRESETS["spin_in_end"]
    assert tween(a, b, 0).scale_x == 0 and tween(a, b, 1).scale_x == 100
    assert tween(a, b, 0.5).scale_x == 50
def test_tween_angle_shortest_seam():
    mid = tween(Effect3D(rotation_z=170), Effect3D(rotation_z=-170), 0.5, "linear")
    assert abs(abs(mid.rotation_z) - 180) < 1e-9  # through 180, not back through 0
def test_tween_mode_mismatch():
    try: tween(Effect3D(), Effect3D(mode="orthographic"), .5); raise AssertionError()
    except ValueError: pass
def test_wrap_deg():
    assert wrap_deg(270) == -90 and wrap_deg(-180) == 180 and wrap_deg(45) == 45
def test_backface():
    assert Effect3D(rotation_y=120).backface and not Effect3D(rotation_y=45).backface
def test_presets_valid():
    for p in PRESETS.values(): p.validate()
def test_diagnostics_overflow_and_order():
    d = diagnostics(Effect3D(rotation_y=40, position_x=500), W, H, filter_index=0, filter_count=3)
    assert any("overflow" in f for f in d["fixes"])
    assert any("filter order" in f for f in d["fixes"])
def test_diagnostics_identity_clean():
    d = diagnostics(Effect3D(), W, H, filter_index=2, filter_count=3)
    assert d["fixes"] == [] and d["supersample"] == 1 and close(d["area_ratio"], 1)
def test_diagnostics_supersample_minified():
    d = diagnostics(Effect3D(scale_x=30, scale_y=30), W, H)
    assert d["supersample"] == 4 and any("antialias" in f for f in d["fixes"])
def test_diagnostics_edge_bleed_guard():
    d = diagnostics(Effect3D(rotation_y=10), W, H)
    assert any("edge bleed" in f for f in d["fixes"])
def test_deterministic():
    fx = Effect3D(rotation_x=10, rotation_y=20)
    assert corners(fx, W, H) == corners(fx, W, H)


def test_homography_of_a_source_scaled_to_nothing():
    from effect3d import PRESETS, apply_homography, homography
    for name in ("spin_in_start", "spin_out_end"):
        h = homography(PRESETS[name], W, H)
        assert all(abs(a-b) < 1e-9 for x, y in ((0, 0), (W, H), (3, 7))
                   for a, b in zip(apply_homography(h, x, y), (W/2, H/2)))
    h = homography(Effect3D(scale_x=0), W, H)
    assert abs(apply_homography(h, 0, 5)[0] - W/2) < 1e-9 and abs(apply_homography(h, 0, 5)[1] - 5) < 1e-9

def test_homography_hits_the_corners():
    from effect3d import apply_homography, homography
    fx = Effect3D(rotation_x=30, rotation_y=-40, rotation_z=50, position_x=9, position_y=-4, position_z=50,
                  scale_x=80, scale_y=120, shear_x=.3, shear_y=-.2)
    for src, want in zip(((0, 0), (W, 0), (W, H), (0, H)), corners(fx, W, H)):
        assert all(abs(a-b) < 1e-6 for a, b in zip(apply_homography(homography(fx, W, H), *src), want))

def test_not_a_number_is_refused_everywhere():
    nan = float("nan")
    calls = [lambda n=n: Effect3D(**{n: nan}).validate() for n in ("shear_x", "position_y", "position_z", "fov_deg", "scale_x")]
    for call in calls + [lambda: corners(Effect3D(), nan, H), lambda: corners(Effect3D(), W, float("inf"))]:
        try: call()
        except ValueError: continue
        raise AssertionError()

def test_backface_turned_over_twice_faces_front():
    assert not Effect3D(rotation_x=180, rotation_y=180).backface
    assert Effect3D(rotation_x=180).backface and Effect3D(shear_x=1.5, shear_y=1.5).backface


if __name__ == "__main__":
    fns = [v for k, v in sorted(globals().items()) if k.startswith("test_")]
    for f in fns: f()
    print(f"{len(fns)}/{len(fns)} passed")

def test_tween_refuses_a_time_that_is_not_a_number():
    with pytest.raises(ValueError):
        tween(Effect3D(), Effect3D(rotation_y=90), math.nan)

def test_a_sideways_move_grows_as_the_source_comes_nearer():
    near = corners(Effect3D(position_x=100, position_z=200), 1280, 720)
    focal = 360 / math.tan(math.radians(30))
    assert sum(x for x, _ in near)/4 == pytest.approx(640 + 100*focal/(focal - 200))
