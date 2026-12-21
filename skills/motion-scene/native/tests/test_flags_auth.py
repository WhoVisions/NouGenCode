import os, sys, stat, tempfile
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from feature_flags import Flag, FlagProvider, Reason, bucket, StorageStatus
from spotify_auth import (RedirectReceiver, PkceFlow, TokenSet, auth_surface,
                          store_tokens_atomic, AdsRequest, preflight, CampaignDraft)

def provider():
    p = FlagProvider(fetch=lambda: {
        "overlay": Flag("overlay", {"a": {"skin": "tactical"}, "b": {"skin": "hero"}},
                        weights={"a": 50, "b": 50}),
        "msg": Flag("msg", {"on": {"message": "hi", "n": 3}}),
        "off": Flag("off", {"x": 1}, enabled=False),
        "gate": Flag("gate", {"x": "y"}, targeting={"country": "US"}),
    }, client_secret="s3cr3t")
    p.set_context({"country": "US"}, targeting_key="dave")
    return p

def test_bucket_deterministic(): assert bucket("f","dave")==bucket("f","dave")
def test_not_ready_default():
    d=provider().evaluate("msg.message","d"); assert d.value=="d" and d.reason is Reason.ERROR
def test_fetch_and_activate_dot():
    p=provider().initialise(); d=p.evaluate("msg.message","d")
    assert d.value=="hi" and d.variant=="on"
def test_type_mismatch():
    p=provider().initialise(); assert p.evaluate("msg.n","d",expected=str).error=="type mismatch"
def test_disabled_and_targeting():
    p=provider().initialise(); assert p.evaluate("off",9).reason is Reason.DISABLED
    p.set_context({"country":"SE"},targeting_key="dave")
    assert p.evaluate("gate","d").reason is Reason.DEFAULT
def test_split_stable_and_exposure_once():
    p=provider().initialise(); v1=p.evaluate("overlay.skin","d").variant
    v2=p.evaluate("overlay.skin","d").variant; assert v1==v2 and len(p.exposures)==1
def test_activate_async_stale_then_activate():
    p=provider(); p.initialise("ActivateAndFetchAsync")
    assert p.evaluate("msg.message","d").value=="d"      # stored not active
    p.activate_stored(); assert p.evaluate("msg.message","d").value=="hi"
def test_storage_status_and_strategy():
    p=provider(); assert p.storage_status(60) is StorageStatus.EMPTY
    p.initialise(); assert p.storage_status(3600) is StorageStatus.FRESH
    assert p.strategy_for(3600)=="ActivateAndFetchAsync"
    assert p.storage_status(-1) is StorageStatus.STALE
def test_visitor_id_custom_and_disabled():
    p=FlagProvider(); p.set_context({"visitor_id":"mine"}); assert p._context["visitor_id"]=="mine"
    q=FlagProvider(visitor_id_enabled=False); q.set_context({}); assert "visitor_id" not in q._context
def test_debug_snapshot_no_exposure():
    p=provider(); p.initialise("ActivateAndFetchAsync"); s=p.debug_snapshot()
    assert s["msg"]["stored"] and not s["msg"]["active"] and not p.exposures
def test_secret_not_in_repr(): assert "s3cr3t" not in repr(provider())
def test_resolver_url_gate():
    try: FlagProvider(resolve_base_url="http://evil.example"); assert False
    except ValueError: pass
    p=FlagProvider(resolve_base_url="https://resolver.example/")
    assert p.resolve_url.endswith("/v1/flags:resolve") and p.apply_url.endswith("/v1/flags:apply")
def test_track_event(): p=provider(); p.track("play",id=1); assert p.events[0]["event"]=="play"
# auth
def test_redirect_rules():
    r=RedirectReceiver("nougen","callback"); assert r.matches("nougen://callback/callback")
    for bad in [lambda: RedirectReceiver("https","x.example"),
                lambda: RedirectReceiver("http","evil.example")]:
        try: bad(); assert False
        except ValueError: pass
def test_auth_surface():
    assert auth_surface(True)=="spotify_app" and auth_surface(False)=="custom_tab"
    assert auth_surface(False,"store")=="play_store"
def test_pkce_flow():
    f=PkceFlow("cid",RedirectReceiver("nougen","callback"))
    url=f.authorize_url(); assert "code_challenge_method=S256" in url and "secret" not in url
    assert f.check_callback(f"nougen://callback/callback?code=abc&state={f._state}")=="abc"
    try: f.check_callback("nougen://callback/callback?code=abc&state=wrong"); assert False
    except ValueError: pass
def test_token_store_0600():
    with tempfile.TemporaryDirectory() as d:
        path=os.path.join(d,"t.json"); store_tokens_atomic(path,b"{}")
        assert stat.S_IMODE(os.stat(path).st_mode)==0o600
def test_token_refresh_skew(): assert TokenSet(expires_at=1000).needs_refresh(now=950)
# ads
def test_preflight():
    spec={"/campaigns":{"post":{}}}
    assert preflight(AdsRequest("POST","/campaigns",attribution={"client_id":"c"}),spec)==[]
    assert preflight(AdsRequest("DELETE","/nope"),spec)
def test_campaign_draft_gate():
    c=CampaignDraft("Promo",100,targeting={"country":"US"})
    try: c.launch(approved=False,budget_cap=200); assert False
    except PermissionError: pass
    assert c.launch(approved=True,budget_cap=200).status=="launched"
    try: CampaignDraft("X",999,targeting={"a":1}).launch(True,200); assert False
    except ValueError: pass

if __name__=="__main__":
    fns=[v for k,v in sorted(globals().items()) if k.startswith("test_")]
    for f in fns: f()
    print(f"{len(fns)}/{len(fns)} passed")

# --- web-api-ts-sdk amendment ---
from web_api_client import WebApiClient, SdkConfig, ApiError
def fake_client(responses):
    calls=[]
    def fetch(url, init):
        calls.append(url); return responses.pop(0)
    c=WebApiClient.with_user_authorization("cid","https://localhost:3000")
    c.config=SdkConfig(fetch=fetch); c.tokens=TokenSet(access="tok",expires_at=9e18)
    return c,calls
def test_client_credentials_server_only():
    try: WebApiClient.with_client_credentials("c","s",server_side=False); assert False
    except PermissionError: pass
    assert "s3cret" not in repr(WebApiClient.with_client_credentials("c","s3cret",server_side=True))
def test_redirect_gate():
    try: WebApiClient.with_user_authorization("c","http://evil.example"); assert False
    except ValueError: pass
def test_typed_endpoint_and_hooks():
    seen=[]; c,calls=fake_client([(200,{},{"item":{"name":"x"}})])
    c.config.before_request=lambda u,i: seen.append(u)
    assert c.currently_playing()["item"]["name"]=="x" and seen and "currently-playing" in calls[0]
def test_429_retry_after():
    c,calls=fake_client([(429,{"Retry-After":"0"},{}),(200,{},{"ok":1})])
    assert c.profile()=={"ok":1} and len(calls)==2
def test_401_refresh_retry():
    c,calls=fake_client([(401,{},{}),(200,{},{"ok":2})])
    c.tokens=TokenSet(access="old",refresh="r",expires_at=9e18)
    c.refresh_fn=lambda t: TokenSet(access="new",refresh="r",expires_at=9e18)
    assert c.queue()=={"ok":2}
def test_search_validation_and_paginate():
    c,_=fake_client([(200,{},{"items":[2],"next":None})])
    try: c.search("  "); assert False
    except ValueError: pass
    assert list(c.paginate({"items":[1],"next":"https://api.spotify.com/v1/x"}))==[1,2]
