import pathlib, sys
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))
from tactical_hud import HudSpec, Metric, Panel, cache_savings, render_html

def spec(**kw):
    p = Panel("TOKENS // LEDGER", "ESTIMATED · DEC 19",
              metrics=[Metric("CACHED SHARE", "85.12%", "neon", estimated=True)],
              feed=["> recall verified"], meter_pct=68.2,
              meter_label="SAVED BY CACHE · ESTIMATED")
    return HudSpec(panels=[p], lower_title="MEMORY THAT WORKS",
                   lower_sub="real tokens · real shards", **kw)

def test_render_self_contained():
    h = render_html(spec())
    assert "http://" not in h and "https://" not in h and "<script src" not in h
    assert "Mister Who" in h and "ESTIMATED" in h

def test_deterministic():
    assert render_html(spec()) == render_html(spec())

def test_provenance_required():
    s = spec(); s.panels[0].provenance = ""
    assert any("provenance" in e for e in s.validate())

def test_estimated_must_say_so():
    s = spec(); s.panels[0].provenance = "DEC 19"
    s.panels[0].metrics[0].label = "CACHED SHARE"
    assert any("ESTIMATED" in e for e in s.validate())

def test_empty_panel_refused():
    s = HudSpec(panels=[Panel("X", "SRC")])
    assert any("empty" in e for e in s.validate())

def test_bloom_range():
    assert spec(bloom=2.0).validate()
    assert not spec(bloom=1.7).validate()

def test_panel_cap():
    s = spec(); s.panels = s.panels * 5
    assert any("at most 4" in e for e in s.validate())

def test_cache_math():
    r = cache_savings(287_899_820, 225_452_642)
    assert r["fresh"] == 62_447_178
    assert r["cached_share_pct"] == 78.31
    assert r["label"] == "ESTIMATED" and r["saved"] > 0

def test_cache_rejects_impossible():
    try:
        cache_savings(100, 101); raise AssertionError()
    except ValueError:
        pass

def test_html_escaped():
    s = spec(); s.panels[0].feed = ["<script>alert(1)</script>"]
    h = render_html(s)
    assert "<script>alert" not in h and "&lt;script&gt;" in h

def test_mic_never_auto():
    h = render_html(spec())
    assert "Audio Bars: Sim" in h
    # getUserMedia only inside the click handler
    assert h.index("btn-mic") < h.index("getUserMedia")

def test_lower_third_and_beam():
    h = render_html(spec())
    assert 'id="lt"' in h and "conic-gradient" in h and "4200" in h

if __name__ == "__main__":
    fns = [v for k, v in sorted(globals().items()) if k.startswith("test_")]
    for fn in fns:
        fn(); print("ok", fn.__name__)
    print(f"{len(fns)}/{len(fns)} passed")
