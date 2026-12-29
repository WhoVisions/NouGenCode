import unittest, sys, os
sys.path.insert(0, os.path.dirname(__file__))
from muse44.inventory import Item, reorder_list, order_total, validate_qr_intake, listing_fixes
from muse44.ledger import ApprovalGate, GiveawayTracker, ClaimLedger, profit_breakdown
from muse44.packets import dispute_packet, second_check, domain_migration_checklist, scam_triage, call_brief
from muse44.health import med_streak, delayed_peaks, menu_pick
from muse44.media import newscast_rundown, audio_queue, collection_checklist, fuel_fill, ScoreTrigger, shuffle_no_repeat, name_index
from muse44.handoff import handoff_manifest, manifest_diff, morning_briefing, mileage_log

class T(unittest.TestCase):
    def test_reorder_cheapest(self):
        rows=reorder_list([Item("rice",2,10,"lb",{"A":1.5,"B":1.2}),Item("oil",5,5)])
        self.assertEqual(rows[0]["vendor"],"B"); self.assertEqual(rows[0]["qty"],8)
        self.assertEqual(order_total(rows),9.6)
    def test_qr(self):
        self.assertFalse(validate_qr_intake({"driver":"x"})["ok"])
        self.assertTrue(validate_qr_intake({f:"x" for f in ["driver","company","truck","load_id","arrival_iso","phone"]})["ok"])
    def test_listings(self):
        self.assertEqual(listing_fixes([{"id":1,"photo":1}])[0]["issues"],["sizes","colors"])
    def test_gate(self):
        g=ApprovalGate(); g.draft("a","pay","$5"); g.draft("b","post","x")
        self.assertEqual(g.executable(),[]); g.approve("a")
        self.assertEqual(g.executable(),["a"]); self.assertEqual(g.pending(),["b"])
    def test_giveaway(self):
        t=GiveawayTracker(); t.add("g1","2027-01-01",50); t.add("g2","2027-01-02"); t.win("g1")
        self.assertEqual(t.stats(),{"found":2,"won":1,"win_rate":0.5,"value_won":50})
    def test_claims(self):
        c=ClaimLedger(); c.add("fact","src"); c.add("rumor")
        self.assertEqual(len(c.confirmed()),1); self.assertEqual(len(c.speculation()),1)
    def test_profit(self):
        self.assertEqual(profit_breakdown(100,{"fees":15,"cost":40})["profit"],45)
    def test_dispute(self):
        self.assertTrue(dispute_packet("collections","acct",2000,["2026-01-01"],["letter"])["ready"])
        self.assertFalse(dispute_packet("refund","",0,[],[])["ready"])
    def test_second_check(self):
        self.assertTrue(second_check("1200/3+50",450)["match"])
        self.assertFalse(second_check("1200/3+50",400)["match"])
        with self.assertRaises(ValueError): second_check("__import__('os')",0)
    def test_domain(self): self.assertEqual(len(domain_migration_checklist("x.com")),7)
    def test_scam(self):
        self.assertEqual(scam_triage("urgent gift card","evil.com","bank.com")["verdict"],"likely-scam")
        self.assertEqual(scam_triage("hello","bank.com","bank.com")["verdict"],"no-signals")
    def test_call_brief(self): self.assertIn("price",call_brief("Shop","detail",["when?"])["readback"])
    def test_med_streak(self):
        days=[(f"2026-12-{d:02d}",True,True) for d in range(1,6)]+[("2026-12-06",True,False)]
        self.assertEqual(med_streak(days),{"current":0,"best":5})
    def test_delayed_peak(self):
        r=delayed_peaks([("2026-12-29T18:00","pasta")],
                        [("2026-12-29T19:00",140),("2026-12-29T21:30",190)])
        self.assertEqual(r[0],{"meal":"pasta","peak":190,"lag_h":3.5})
    def test_menu(self):
        menu=[{"name":"salad","tags":["fresh"]},{"name":"peanut bowl","tags":["fresh","peanut"]}]
        self.assertEqual(menu_pick(menu,["fresh"],[],["peanut"]),["salad"])
    def test_newscast_ends_good(self):
        r=newscast_rundown([{"kind":"news","title":"x"}],"neighbors help")
        self.assertEqual(r[-1]["kind"],"good-news")
        with self.assertRaises(AssertionError): newscast_rundown([],"")
    def test_audio_queue(self): self.assertEqual(audio_queue([{"title":"a","words":1600}])[0]["minutes"],10.0)
    def test_collection(self):
        self.assertEqual(collection_checklist(["a","b","c","d"],["a","b"])["complete_pct"],50.0)
    def test_fuel(self): self.assertEqual(fuel_fill(0.25,16,3.0),{"gallons":12.0,"cost":36.0})
    def test_score_trigger(self):
        s=ScoreTrigger(); self.assertFalse(s.poll(0)); self.assertTrue(s.poll(7)); self.assertFalse(s.poll(7))
    def test_shuffle_no_repeat(self):
        out=shuffle_no_repeat(list(range(20)),seed=1); self.assertEqual(sorted(out),list(range(20)))
    def test_name_index(self):
        idx=name_index([{"id":1,"names":["Ann Lee","Bob"]},{"id":2,"names":["ann lee"]}])
        self.assertEqual(idx["ann lee"],[1,2])
    def test_handoff(self):
        old=handoff_manifest({"a":"hello"}); new=handoff_manifest({"a":"hello!","b":"x"})
        d=manifest_diff(old,new); self.assertEqual(d["added"],["b"]); self.assertEqual(d["changed"],["a"])
    def test_briefing(self):
        b=morning_briefing([{"id":1,"status":"draft"}],["job"],[{"amount":10.5},{"amount":2}])
        self.assertEqual(b["outstanding_total"],12.5); self.assertEqual(b["invoices_to_send"],[1])
    def test_mileage(self):
        self.assertEqual(mileage_log([{"miles":100,"fuel_cost":30}])["cost_per_mile"],0.3)

if __name__=="__main__": unittest.main()
