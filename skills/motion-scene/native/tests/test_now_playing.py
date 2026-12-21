import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from now_playing import *

def test_spotify_normalize():
    t=normalize("spotify",{"is_playing":True,"progress_ms":1000,"item":
      {"name":"Song","duration_ms":200000,"artists":[{"name":"A"},{"name":"B"}],
       "album":{"name":"Alb","images":[{"url":"https://i/x.jpg"}]}}},5000)
    assert (t.title,t.artist,t.art_url)==("Song","A, B","https://i/x.jpg")
def test_nothing_playing_hides():
    assert normalize("spotify",{}) is None and normalize("youtube_music",{}) is None
def test_ytmusic_and_apple():
    assert normalize("youtube_music",{"title":"T","artist":"A"}).provider=="youtube_music"
    t=normalize("apple_music",{"attributes":{"name":"T","artistName":"A",
      "artwork":{"url":"https://i/{w}x{h}.jpg"},"durationInMillis":1000}})
    assert t.art_url=="https://i/600x600.jpg"
def test_progress_interpolates_and_clamps():
    t=Track("spotify","T","A",duration_ms=10000,progress_ms=9000,fetched_at_ms=0)
    assert t.progress_at(500)==9500 and t.progress_at(99999)==10000
def test_paused_freezes():
    t=Track("spotify","T","A",duration_ms=10000,progress_ms=100,playing=False)
    assert t.progress_at(99999)==100
def test_fake_track_refused():
    try: Track("spotify"," ","A").validate(); raise AssertionError()
    except ValueError: pass
def test_http_art_refused():
    try: Track("spotify","T","A",art_url="http://x").validate(); raise AssertionError()
    except ValueError: pass
def test_pkce_challenge():
    v,c=pkce_pair("a"*43); assert c and "=" not in c and v!=c
def test_redirect_allowlist_exact():
    try: authorize_params("spotify","id","https://evil/cb",("https://ok/cb",),"s"*20,"ch"); raise AssertionError()
    except ValueError: pass
def test_no_secret_in_authorize_params():
    p=authorize_params("spotify","id","https://ok/cb",("https://ok/cb",),"s"*20,"ch")
    assert "secret" not in str(p).lower() and p["code_challenge_method"]=="S256"
    assert p["scope"]=="user-read-currently-playing user-read-playback-state"
def test_widget_token_hash_only():
    t,h=widget_token(); assert token_ok(t,h) and not token_ok(t+"x",h) and t not in h
def test_auto_hide():
    s=WidgetSpec(auto_hide_s=10); t=Track("spotify","T","A")
    assert visible(t,s,9) and not visible(t,s,10) and not visible(None,s,0)
def test_poll_backoff_and_idle():
    s=WidgetSpec()
    assert poll_delay_ms(None,s)==10000 and poll_delay_ms(None,s,3)==24000
def test_render_no_secrets_no_provider_api():
    h=render_html(WidgetSpec())
    for bad in ("client_secret","api.spotify.com","access_token","refresh_token"):
        assert bad not in h
    assert "textContent" in h and "1200px" in h
def test_hide_art_and_hero_skin():
    h=render_html(WidgetSpec(hide_art=True,skin="hero"))
    assert "<img" not in h and "#FFD24A" in h
def test_spec_ranges():
    for bad in (WidgetSpec(auto_hide_s=-1),WidgetSpec(poll_ms=10),WidgetSpec(skin="x")):
        try: bad.validate(); raise AssertionError()
        except ValueError: pass


def test_spotify_player_state_badges():
    t=normalize("spotify",{"is_playing":True,"progress_ms":61000,"shuffle_state":True,
      "repeat_state":"track","context":{"type":"playlist"},"device":{"name":"Blade"},
      "up_next":"Next Song","actions":{"disallows":{"seeking":True}},
      "item":{"name":"S","duration_ms":200000,"explicit":True,"artists":[{"name":"A"}],
       "album":{"name":"Al","images":[]}}},0)
    assert badges(t)==("E","SHUFFLE","REPEAT TRACK","PLAYLIST","Blade")
    assert t.up_next=="Next Song" and not t.can_seek and t.can_skip_next
def test_repeat_mode_refused():
    try: Track("spotify","T","A",repeat="forever").validate(); raise AssertionError()
    except ValueError: pass
def test_fmt_and_remaining():
    assert fmt_time(61000)=="1:01" and fmt_time(3723000)=="1:02:03"
    t=Track("spotify","T","A",duration_ms=200000,progress_ms=61000,fetched_at_ms=0)
    assert remaining_ms(t,9000)==130000
def test_pick_accent_contrast_and_fallback():
    assert pick_accent((10,10,10))!="#0A0A0A" and pick_accent((300,0,0))=="#39FF14"
    assert pick_accent((57,255,20))=="#39FF14"
def test_marquee_and_lyric():
    assert marquee_needed("x"*29) and not marquee_needed("short")
    lines=[(0,"a"),(5000,"b"),(9000,"c")]
    assert current_lyric(lines,6000)=="b" and current_lyric(lines,-1)==""
    try: current_lyric([(5,"x"),(1,"y")],9); raise AssertionError()
    except ValueError: pass
def test_app_remote_transport_lifecycle():
    assert transport_for("spotify",True)=="subscribe" and transport_for("spotify")=="poll"
    assert lifecycle_ok("connected","background") and lifecycle_ok("background","connecting")
    assert not lifecycle_ok("disconnected","connected")
    assert can_play_on_demand({"can_play_on_demand":True}) and not can_play_on_demand({})
def test_render_player_bar_invariants():
    h=render_html(WidgetSpec())
    for x in ("prefers-reduced-motion","marquee","SHUFFLE","NEXT: ","paused"):
        assert x in h
    assert "api.spotify.com" not in h and "access_token" not in h

def test_refresh_coalescer():
    c=RefreshCoalescer()
    assert c.on_push(0,"track")=="refresh"
    assert c.on_push(100,"track")=="fold" and c.on_push(200,"seek")=="fold"
    assert c.read_done(500)=="wait" and c.read_done(1100)=="refresh"
    assert c.on_push(5000,"position")=="ignore" and c.on_push(5000,"volume")=="ignore"
    assert c.on_push(5000,"track",self_device=True)=="ignore"
def test_lyric_fallback_and_demo():
    assert lyric_source(True,True,True)=="spotify"
    assert lyric_source(False,True,True)=="lrclib"
    assert lyric_source(False,False,True)=="cache" and lyric_source(False,False,False)=="none"
    assert demo_track().title.startswith("DEMO")
def test_rank_devices():
    d=rank_devices([{"name":"TV","uses":9},{"name":"Blade","active":True},
                    {"name":"Phone","uses":3}])
    assert [x["name"] for x in d]==["Blade","TV","Phone"]
def test_mini_skin():
    assert render_html(WidgetSpec(skin="mini",width=640,height=200))

if __name__=="__main__":
    fns=[v for k,v in sorted(globals().items()) if k.startswith("test_")]
    for f in fns: f()
    print(f"{len(fns)}/{len(fns)} passed")


def test_render_html_endpoint_cannot_break_out_of_script():
    html = render_html(WidgetSpec(), endpoint='/np</script><script>alert(1)</script>')
    assert '</script><script>alert(1)' not in html
