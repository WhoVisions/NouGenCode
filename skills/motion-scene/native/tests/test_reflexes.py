from native.reflexes import *
def test_gatekeeper():
    g=Gatekeeper(); g.start("documentary")
    assert g.new_idea("new app")["back_to"]=="documentary"
    assert g.finish()["next"]=="new app"
def test_money():
    d=direct_price(200,15); assert d["direct"]==190 and d["owner_net_gain"]==20
    p=paycheck(40,20,sunday_hours=8,dues=30); assert p["net"]==850
    assert gas_escape(300,30,12,2,5.0,3.5)["buy_here_gal"]==8
def test_home_and_style():
    assert crossing_alert(10,12)["alert"]
    assert fridge_countdown([("milk",3),("eggs",9)],1)[0]["item"]=="milk"
    assert casualize("- Great video\n- Loved it").startswith("great")
def test_ops():
    assert inventory_diff({"a":1,"b":2},{"a":3,"c":4})=={"add":["c"],"remove":["b"],"reprice":["a"]}
    assert audit_jobs(["a","b"],["a"])["missed"]==["b"]
    e=EarnKeep(); e.draft("barber"); assert e.sendable()==[]
    assert build_or_pay(20,2)["build"]
    assert checkin_watch(["a","b"],["a"])["alert_neighbor"]
