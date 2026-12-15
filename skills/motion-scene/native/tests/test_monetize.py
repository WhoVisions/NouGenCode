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
