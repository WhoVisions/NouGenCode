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
    try: FlagProvider(resolve_base_url="http://evil.example"); raise AssertionError()
    except ValueError: pass
    p=FlagProvider(resolve_base_url="https://resolver.example/")
    assert p.resolve_url.endswith("/v1/flags:resolve") and p.apply_url.endswith("/v1/flags:apply")
def test_track_event(): p=provider(); p.track("play",id=1); assert p.events[0]["event"]=="play"
# auth
def test_redirect_rules():
    r=RedirectReceiver("nougen","callback"); assert r.matches("nougen://callback/callback")
    for bad in [lambda: RedirectReceiver("https","x.example"),
                lambda: RedirectReceiver("http","evil.example")]:
        try: bad(); raise AssertionError()
        except ValueError: pass
def test_auth_surface():
    assert auth_surface(True)=="spotify_app" and auth_surface(False)=="custom_tab"
    assert auth_surface(False,"store")=="play_store"
def test_pkce_flow():
    f=PkceFlow("cid",RedirectReceiver("nougen","callback"))
    url=f.authorize_url(); assert "code_challenge_method=S256" in url and "secret" not in url
    assert f.check_callback(f"nougen://callback/callback?code=abc&state={f._state}")=="abc"
    try: f.check_callback("nougen://callback/callback?code=abc&state=wrong"); raise AssertionError()
    except ValueError: pass
def test_token_store_0600():
    with tempfile.TemporaryDirectory() as d:
        path=os.path.join(d,"t.json"); store_tokens_atomic(path,b"{}")
        assert open(path,"rb").read()==b"{}"
        assert os.listdir(d)==["t.json"]                # no temp file left behind
        store_tokens_atomic(path,b"[1]")                # replaces in place
        assert open(path,"rb").read()==b"[1]" and os.listdir(d)==["t.json"]
        if os.name!="nt":                               # Windows has no mode bits: see the docstring
            assert stat.S_IMODE(os.stat(path).st_mode)==0o600
def test_token_store_cleans_up_when_the_write_fails():
    with tempfile.TemporaryDirectory() as d:
        try: store_tokens_atomic(os.path.join(d,"t.json"),"not bytes")
        except TypeError: pass
        else: raise AssertionError("expected TypeError")
        assert os.listdir(d)==[]                        # handle closed, temp file removed
def test_token_refresh_skew():
    assert TokenSet(expires_at=1000).needs_refresh(now=950)
    assert not TokenSet(expires_at=1000).needs_refresh(now=0)   # now=0 is a time, not "not given"
# ads
def test_preflight():
    spec={"/campaigns":{"post":{}}}
    assert preflight(AdsRequest("POST","/campaigns",attribution={"client_id":"c"}),spec)==[]
    assert preflight(AdsRequest("DELETE","/nope"),spec)
def test_campaign_draft_gate():
    c=CampaignDraft("Promo",100,targeting={"country":"US"})
    try: c.launch(approved=False,budget_cap=200); raise AssertionError()
    except PermissionError: pass
    assert c.launch(approved=True,budget_cap=200).status=="launched"
    try: CampaignDraft("X",999,targeting={"a":1}).launch(True,200); raise AssertionError()
    except ValueError: pass

# --- web-api-ts-sdk amendment ---
from web_api_client import ApiError, WebApiClient, SdkConfig
def fake_client(responses):
    calls=[]
    def fetch(url, init):
        calls.append(url); return responses.pop(0)
    c=WebApiClient.with_user_authorization("cid","https://localhost:3000")
    c.config=SdkConfig(fetch=fetch); c.tokens=TokenSet(access="tok",expires_at=9e18)
    return c,calls
def test_client_credentials_server_only():
    try: WebApiClient.with_client_credentials("c","s",server_side=False); raise AssertionError()
    except PermissionError: pass
    assert "s3cret" not in repr(WebApiClient.with_client_credentials("c","s3cret",server_side=True))
def test_redirect_gate():
    try: WebApiClient.with_user_authorization("c","http://evil.example"); raise AssertionError()
    except ValueError: pass
def test_typed_endpoint_and_hooks():
    seen=[]; c,calls=fake_client([(200,{},{"item":{"name":"x"}})])
    c.config.before_request=lambda u,i: seen.append(u)
    assert c.currently_playing()["item"]["name"]=="x" and seen and "currently-playing" in calls[0]
def test_429_retry_after():
    c,calls=fake_client([(429,{"Retry-After":"0"},{}),(200,{},{"ok":1})])
    assert c.profile()=={"ok":1} and len(calls)==2
def test_429_long_wait_goes_to_the_caller():
    c,calls=fake_client([(429,{"Retry-After":"30"},{}),(200,{},{"ok":1})])
    try: c.profile(); raise AssertionError("retried early")
    except ApiError as e: assert e.status==429 and len(calls)==1
def test_client_redirect_is_https_or_loopback_ip():
    for ok in ("https://a.example/cb","http://127.0.0.1:8000/callback","http://[::1]:8000/callback"):
        WebApiClient.with_user_authorization("cid",ok)
    for bad in ("http://localhost:8000/callback","http://127.0.0.1.example.com/cb","http://a.example/cb","https:///cb"):
        try: WebApiClient.with_user_authorization("cid",bad)
        except ValueError: continue
        raise AssertionError(bad)
def test_token_store_needs_no_fchmod():
    import spotify_auth
    saved=getattr(os,"fchmod",None)
    if saved: del os.fchmod              # as on Windows
    try:
        with tempfile.TemporaryDirectory() as d:
            f=os.path.join(d,"t"); spotify_auth.store_tokens_atomic(f,b"new")
            assert open(f,"rb").read()==b"new" and os.listdir(d)==["t"]
            if os.name!="nt": assert stat.S_IMODE(os.stat(f).st_mode)==0o600
    finally:
        if saved: os.fchmod=saved
def test_null_spotify_progress_is_zero():
    from now_playing import normalize
    t=normalize("spotify",{"item":{"name":"x","duration_ms":None,"artists":[]},"progress_ms":None,"is_playing":True})
    assert t.progress_ms==0 and t.duration_ms==0
def test_401_refresh_retry():
    c,calls=fake_client([(401,{},{}),(200,{},{"ok":2})])
    c.tokens=TokenSet(access="old",refresh="r",expires_at=9e18)
    c.refresh_fn=lambda t: TokenSet(access="new",refresh="r",expires_at=9e18)
    assert c.queue()=={"ok":2}
def test_search_validation_and_paginate():
    c,_=fake_client([(200,{},{"items":[2],"next":None})])
    try: c.search("  "); raise AssertionError()
    except ValueError: pass
    assert list(c.paginate({"items":[1],"next":"https://api.spotify.com/v1/x"}))==[1,2]

# --- confidence-sdk-rust amendment ---
from feature_flags import (EvaluationContext, OpenFeatureRegistry,
                           normalize_region, ErrorCode)
def test_region_normalize():
    assert normalize_region("europe")=="EU" and normalize_region("USA")=="US"
    try: normalize_region("moon"); raise AssertionError()
    except ValueError: pass
def test_context_immutable_builder():
    c=EvaluationContext().with_targeting_key("dave").with_custom_field("country","US")
    c2=c.with_custom_field("country","SE")
    assert c.as_dict()["country"]=="US" and c2.as_dict()["country"]=="SE"
    try: c.with_custom_field("x",{"a":1}); raise AssertionError()
    except ValueError: pass
def test_singleton_client_typed_and_context_isolation():
    OpenFeatureRegistry.reset_for_tests()
    reg=OpenFeatureRegistry.singleton(); p=provider().initialise()
    reg.set_provider(p)
    try: reg.set_provider(p); raise AssertionError()
    except RuntimeError: pass
    client=reg.create_client("overlay")
    ctx=EvaluationContext().with_targeting_key("dave").with_custom_field("country","SE")
    assert client.get_string_details("gate","d",ctx).value=="d"  # targeting miss
    assert p._context["country"]=="US"  # shared context untouched
    assert client.get_string_details("msg.message","d").value=="hi"
    assert client.get_int_details("msg.n",0).value==3
    assert client.get_string_details("msg.n","d").error==ErrorCode.TYPE_MISMATCH.value
    assert client.get_string_details("nope.x","d").error==ErrorCode.FLAG_NOT_FOUND.value
    OpenFeatureRegistry.reset_for_tests()

# --- confidence-sdk-python amendment ---
from feature_flags import ProviderConfig, Telemetry
def test_provider_config_timeout_region_url():
    c=ProviderConfig(region="eu",timeout_ms=500,resolve_base_url="https://r.example/")
    assert c.region=="EU" and c.resolve_url.endswith("/v1/flags:resolve")
    assert c.disable_telemetry is True  # native default off
    for bad in [lambda: ProviderConfig(timeout_ms=1),
                lambda: ProviderConfig(resolve_base_url="http://evil.example")]:
        try: bad(); raise AssertionError()
        except ValueError: pass
def test_logger_redacts_and_telemetry_opt_in():
    seen=[]
    class L:
        def info(self,m): seen.append(m)
    safe=ProviderConfig(logger=L()).log("info","resolve",flag="x",client_secret="no",targeting_key="dave")
    assert safe=={"flag":"x"} and "no" not in seen[0] and "dave" not in seen[0]
    t=Telemetry(); assert t.record(5,"ok") is None and t.summary()=={"count":0}
    t2=Telemetry(enabled=True); t2.record(10,"ok"); t2.record(20,"error")
    assert t2.summary()=={"count":2,"avg_ms":15.0,"errors":1}

# --- confidence-ai-plugins + confidence-sdk-js ---
from feature_flags import (MigrationPlan, telemetry_allowed, agent_telemetry_event,
                           mcp_call_allowed, FlagBundle, csp_connect_src, provider_secret_gate)
def test_migration_plan_first():
    m=MigrationPlan("optimizely",{"a":"b"})
    assert m.phases[0]=="access"
    try: m.execute(); raise AssertionError()
    except PermissionError: pass
    assert m.execute(approved=True)["flags_migrated"]==1
def test_plugin_telemetry_and_mcp_gates():
    assert not telemetry_allowed({"CONFIDENCE_TELEMETRY":"false"})
    assert not telemetry_allowed({"CI":"1"}) and telemetry_allowed({})
    try: agent_telemetry_event("s","x","done",error="boom happened"); raise AssertionError()
    except ValueError: pass
    assert mcp_call_allowed("docs",write=False) and not mcp_call_allowed("docs",write=True,approved=True)
    assert not mcp_call_allowed("flags",write=True) and mcp_call_allowed("flags",write=True,approved=True)
def test_flag_bundle_pure_evaluate():
    b=FlagBundle({"promo":{"value":{"title":"Hi","n":2},"variant":"a","reason":"SPLIT","should_apply":True}})
    assert b.evaluate("promo.title","d").value=="Hi" and b.should_apply("promo.title")
    assert b.evaluate("promo.n","d").error=="TYPE_MISMATCH"
    assert b.evaluate("nope","d").error=="FLAG_NOT_FOUND"
def test_csp_and_secret_gate():
    assert "https://*.confidence.dev" in csp_connect_src("EU")
    assert provider_secret_gate("server",True) and not provider_secret_gate("web",True)
    assert provider_secret_gate("web",False)


def test_loopback_redirect_follows_spotify_rules():
    for host, uri in (("127.0.0.1", "http://127.0.0.1:8888/callback"), ("::1", "http://[::1]:8888/callback")):
        r = RedirectReceiver("http", host, port=8888)
        assert r.uri == uri and r.matches(uri + "?code=a")
        assert not r.matches(uri.replace("8888", "9999"))
        assert not r.matches(uri.replace(":8888", ""))
        assert not r.matches(uri.replace("8888", "bad"))
    for bad in (lambda: RedirectReceiver("http", "localhost", port=8888),
                lambda: RedirectReceiver("http", "127.0.0.1", port=0)):
        try: bad(); raise AssertionError("accepted")
        except ValueError: pass


def test_resolver_url_checks_the_real_host():
    from feature_flags import ProviderConfig
    for ok in ("https://r.example","http://127.0.0.1:8080","http://localhost:8080","http://[::1]:8080"):
        ProviderConfig(resolve_base_url=ok)
    for bad in ("http://127.0.0.1.evil.example","http://localhost.evil.example","http://127.0.0.1@evil.example",
                "http://localhostevil.example:8080","https://","http://evil.example"):
        try: ProviderConfig(resolve_base_url=bad)
        except ValueError: continue
        raise AssertionError(bad)
def test_provider_log_drops_every_credential_field():
    from feature_flags import ProviderConfig
    out=ProviderConfig().log("info","x",access_token="a",refresh_token="b",Authorization="c",password="d",client_secret="e",status=200)
    assert out=={"status":200}
def test_csp_custom_base_cannot_add_directives():
    from feature_flags import csp_connect_src
    assert csp_connect_src(custom_base="https://a.example:8443/v1/").endswith(" https://a.example:8443/v1")
    for bad in ("https://a.example; script-src *","https://a.example *","https://a.example\nx","http://a.example"):
        try: csp_connect_src(custom_base=bad)
        except ValueError: continue
        raise AssertionError(bad)
def test_bundle_reason_by_name_or_value():
    from feature_flags import FlagBundle, Reason
    for raw,want in (("TARGETING",Reason.TARGETING),("TARGETING_MATCH",Reason.TARGETING),("SPLIT",Reason.SPLIT),("odd",Reason.DEFAULT),(None,Reason.DEFAULT)):
        assert FlagBundle({"f":{"value":1,"reason":raw}}).evaluate("f",0).reason is want
def test_loopback_redirect_needs_a_port():
    try: WebApiClient.with_user_authorization("cid","http://127.0.0.1/callback")
    except ValueError: return
    raise AssertionError("no port accepted")
def _client(replies):
    calls=[]
    def fetch(url,init): calls.append(url); return replies[len(calls)-1]
    return WebApiClient("cid","access_token",config=SdkConfig(fetch=fetch)),calls
def test_retry_after_any_case_or_a_date():
    import time
    from email.utils import formatdate
    for h in ({"retry-after":"30"},{"Retry-After":formatdate(time.time()+60,usegmt=True)},{"Retry-After":"soon"},{"Retry-After":"nan"}):
        c,calls=_client([(429,h,{}),(200,{},{"ok":1})])
        try: c.profile()
        except ApiError as e: assert e.status==429 and len(calls)==1; continue
        raise AssertionError(h)
def test_refresh_token_survives_a_reply_without_one():
    import time
    from spotify_auth import TokenSet
    c,_=_client([(200,{},{})])
    c.tokens=TokenSet("a","keep",0); c.refresh_fn=lambda t: TokenSet("b","",time.time()+3600)
    c.profile(); assert (c.tokens.access,c.tokens.refresh)==("b","keep")
def test_budget_cap_refuses_nan():
    from spotify_auth import CampaignDraft
    nan=float("nan")
    for budget,cap in ((nan,10),(5,nan),(float("inf"),float("inf"))):
        try: CampaignDraft("n",budget,targeting={"a":1}).launch(True,cap)
        except ValueError: continue
        raise AssertionError((budget,cap))


def test_launch_needs_a_real_yes():
    from spotify_auth import CampaignDraft
    for approved in ("no", "false", "yes", 1, None, 0):
        d=CampaignDraft("n",5,targeting={"a":1})
        try: d.launch(approved,10)
        except PermissionError: assert d.status=="draft"; continue
        raise AssertionError(repr(approved))
    assert CampaignDraft("n",5,targeting={"a":1}).launch(True,10).status=="launched"


if __name__=="__main__":
    fns=[v for k,v in sorted(globals().items()) if k.startswith("test_")]
    for f in fns: f()
    print(f"{len(fns)}/{len(fns)} passed")
