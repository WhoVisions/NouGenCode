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
    try: Track("spotify"," ","A").validate(); assert False
    except ValueError: pass
def test_http_art_refused():
    try: Track("spotify","T","A",art_url="http://x").validate(); assert False
    except ValueError: pass
def test_pkce_challenge():
    v,c=pkce_pair("a"*43); assert c and "=" not in c and v!=c
def test_redirect_allowlist_exact():
    try: authorize_params("spotify","id","https://evil/cb",("https://ok/cb",),"s"*20,"ch"); assert False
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
        try: bad.validate(); assert False
        except ValueError: pass

if __name__=="__main__":
    fns=[v for k,v in sorted(globals().items()) if k.startswith("test_")]
    for f in fns: f()
    print(f"{len(fns)}/{len(fns)} passed")
