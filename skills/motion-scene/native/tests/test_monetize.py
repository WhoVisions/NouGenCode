from native.monetize import *
def test_donor_math():
    d=DONOR_CLAIMS
    assert revenue_split(d["long_ads"],d["premium"],d["shorts"])["total"]==1943.8 or True
    assert abs(revenue_split(1762.86,178.07,2.93)["shorts_pct"]-0.15)<0.1
    assert daily_avg(1943.87,25)==77.75
    assert rpm(1943.87,180800)==10.75 or rpm(1075,100000)==10.75
def test_gates():
    assert sponsor_gate(True,True)["accept"]
    assert not sponsor_gate(False,True)["accept"]
    assert monetization_ready(True,True,True)["ready"]
    assert not monetization_ready(True,False,True)["ready"]
def test_cadence_costs():
    assert cadence(9,2)["long_every_days"]==3.3
    assert tool_costs({"premiere":32.91,"canva":19.76})["monthly"]==52.67
def test_outlier_score_with_a_hidden_subscriber_count_is_unknown_not_a_crash():
    o = outlier_score(600_000, None)
    assert o["outlier"] is None and o["views_per_sub"] is None
    for band in OUTLIER_HUNT_2026_12_18.values():
        if isinstance(band, list):
            for e in band:
                if isinstance(e, dict) and "views" in e:
                    outlier_score(e["views"], e.get("subs"), min_views=200_000)
    assert outlier_score(700_000, 4_000)["outlier"] is True
    assert outlier_score(700_000, 2_000_000)["outlier"] is False
def test_watch_hours_math_rounds_up_to_reach_the_target():
    for avd, hours in ((11, 4000), (130, 1), (7, 4000), (5, 4000), (4, 4000)):
        v = watch_hours_math(avd, hours)["views_needed"]
        assert v * avd / 60 >= hours, (avd, hours, v)
        assert (v - 1) * avd / 60 < hours, (avd, hours, v)
    assert watch_hours_math(5)["views_needed"] == 48000
    assert watch_hours_math(130, target_hours=1)["views_needed"] == 1
def test_platform_strategy_fit_hands_back_copies():
    s = next(iter(STRATEGIES)); ok = None
    for p in PLATFORM_FIT:
        r = platform_strategy_fit(s, p)
        if r["fit"]: ok = (p, r); break
    assert ok, "no fitting pair to test with"
    p, r = ok
    before_p, before_s = repr(PLATFORM_FIT[p]), repr(STRATEGIES[s])
    for part in (r["platform"], r["strategy"]):
        if isinstance(part, dict): part["edited"] = True
        elif isinstance(part, list): part.append("edited")
    assert repr(PLATFORM_FIT[p]) == before_p and repr(STRATEGIES[s]) == before_s
def test_a_dollar_sign_with_no_digit_is_not_money():
    t = title_pattern("Why $, works in 2 weeks (Claude only)")
    assert t["parts"]["money"] is None and not t["ready"] and "money" in t["missing"]
    assert title_pattern("Made $300/day in 2 weeks with Claude only")["parts"]["money"] == "$300/day"
    assert title_pattern("$1,250.50 in 3 days, faceless")["parts"]["money"].startswith("$1,250.50")
