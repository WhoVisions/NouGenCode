import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from showcase import *
from player_surface import *

def _e(slug="a"): return ShowcaseEntry(slug,"T<","B","https://x.dev","music")
def test_hand_picked_only():
    try: ShowcaseEntry("a","T","B","https://x",hand_picked=False).validate(); raise AssertionError()
    except ValueError: pass
def test_generated_never_creates_or_overrides():
    e=_e(); merged,dropped=merge_generated([e],[{"slug":"a","stars":5,"title":"HACK"},
      {"slug":"zzz","stars":9}],1000)
    assert e.stars==5 and e.title=="T<" and dropped==["zzz"]
def test_stale_labeled():
    e=_e(); e.stars=3; e.stats_fetched_at_ms=0
    assert e.stats_stale(10**12) and "stale" in render_showcase([e],10**12)
def test_render_escaped_deterministic():
    out=render_showcase([_e("b"),_e("a")])
    assert "T&lt;" in out and out.index('data-category')>=0
    assert render_showcase([_e("b"),_e("a")])==out
def test_refresh_plan_env_name_only():
    p=refresh_plan(); assert p["generated_file_committed"] is False
    try: refresh_plan("bad name"); raise AssertionError()
    except ValueError: pass
def test_source_switch_preserves():
    s=SourceSwitch("spotify",("q1",),42000).switch("youtube_music")
    assert s.queue==("q1",) and s.position_ms==42000
def test_glass_lite_and_ranges():
    assert GlassSkin(lite=True).effective_blur()==0.0
    try: GlassSkin(blur=99).validate(); raise AssertionError()
    except ValueError: pass
def test_quality_badge_real_only():
    assert quality_badge("FLAC",1411,downloaded=True)=="FLAC 1411kbps"
    assert quality_badge("OGG",320)=="OGG"
def test_sleep_timer():
    assert sleep_timer(end_of_song=True)["fade_s"]==5
    try: sleep_timer(3); raise AssertionError()
    except ValueError: pass
def test_lyric_delay_and_translation():
    lines=[LyricLine(0,"a","A"),LyricLine(1000,"b","B","rom")]
    assert lyric_at(lines,1200,output_delay_ms=500).text=="a"
    assert lyric_at(lines,1200).romanization=="rom"
def test_wrapped_and_credits():
    h=[{"artist":"A","title":"T","ms":120000},{"artist":"A","title":"U","ms":60000}]
    w=wrapped_stats(h); assert w["top_artist"]=="A" and w["minutes"]==3
    assert "writers: W" in credits_line({"writers":["W"],"producers":[]})
def test_effect_preset_state_only():
    assert effect_preset("karaoke")["vocal"]==0.2
