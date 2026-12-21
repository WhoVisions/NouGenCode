from native.proofs41 import *
def test_money():
    assert price_compare([{"seller":"a","price":100,"fees":20},{"seller":"b","price":110}])[0]["seller"]=="b"
    assert money_leaks([{"name":"x","monthly":10},{"name":"x","monthly":10}])[0]["annual"]==120
    assert travel_cost([{"price":100,"fees":25}])["total"]==125
def test_gates():
    assert agent_office_gate("send",False,False)=="REJECTED"
    assert agent_office_gate("publish",True,False)=="REJECTED"
    assert agent_office_gate("read",False,False,read_only_job=True)=="OK"
    assert quote_check("hello world","say hello world now")["similarity"]==1.0
    a=cron_audit([{"name":"a","runs_per_day":288,"quiet":True},{"name":"b","runs_per_day":4}])
    assert a["total_runs_day"]==292 and a["no_quiet_rule"]==["b"]
def test_memory():
    m=restore_manifest({"MEMORY.md":b"abc"})
    assert restore_verify(m,{"MEMORY.md":b"abc"})["ok"]
    assert restore_verify(m,{"MEMORY.md":b"xyz"})["drift"]==["MEMORY.md"]
    assert "[email]" in redact("mail me a@b.com")
    assert len(idea_miner([{"idea":"App"},{"idea":"app"}]))==1
def test_bill():
    c=bill_clauses("damage repair is covered\nTire damage is excluded and not covered")
    assert len(c["coverage"])==1 and len(c["exclusions"])==1
    assert bill_amounts("bill $3,585.00 and $150.00")==[3585.0,150.0]
def test_daily_commerce():
    assert package_quiet(23,True)["suppressed"]
    assert playlist_vote(["a","b","a"])==["a","b"]
    assert store_draft([])["checkout_enabled"] is False
    assert receipt_rewards([{"value":2}])["survey_bot"]=="REJECTED"
    assert job_leash([{"name":"j","scheduled":True,"write_access":True}])["violations"]==["j"]
