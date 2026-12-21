import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", ".."))
from native import videostudy as v

def test_plan_frames():
    p = v.study_plan("https://youtube.com/watch?v=x")
    assert p["passes"][0] == "pass0" and p["frames"]["per_window"] == 12
    assert "429" in p["frames"]["fallthrough_on"]

def test_ground_drops_uncited_precise():
    r = v.ground_claims([
        {"text": "cut at 1200ms", "precise": True, "citations": []},
        {"text": "cut at 1200ms", "precise": True, "citations": ["u1"]},
        {"text": "feels fast", "precise": False, "citations": []}])
    assert len(r["kept"]) == 1 and len(r["dropped"]) == 2

def test_export_honest():
    e = v.export_targets()
    assert e["targets_total_reported"] == 17
    assert len(e["targets_named"]) == 4  # rest unknown, not invented

def test_verified_vs_reported():
    assert "26278@db1" in v.PIPELINE["verified_shards"]
    assert "34494@db7" in v.PIPELINE["reported_shards"]

if __name__ == "__main__":
    for n, f in sorted(globals().items()):
        if n.startswith("test_"):
            f(); print("ok", n)
