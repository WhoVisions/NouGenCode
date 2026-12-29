"""Captain/crew approval gate, giveaway tracker, fact-vs-speculation ledger."""
class ApprovalGate:
    """Nothing sends/posts/pays without captain approval. Crew drafts only."""
    def __init__(self): self.items={}
    def draft(self, id, kind, summary):
        assert kind in ("send","post","pay","change")
        self.items[id]={"kind":kind,"summary":summary,"status":"draft"}
    def approve(self,id): self.items[id]["status"]="approved"
    def reject(self,id): self.items[id]["status"]="rejected"
    def executable(self): return [i for i,v in self.items.items() if v["status"]=="approved"]
    def pending(self): return [i for i,v in self.items.items() if v["status"]=="draft"]

class GiveawayTracker:
    def __init__(self): self.entries=[]
    def add(self,name,deadline,value=0): self.entries.append({"name":name,"deadline":deadline,"value":value,"won":False})
    def win(self,name):
        for e in self.entries:
            if e["name"]==name: e["won"]=True
    def stats(self):
        won=[e for e in self.entries if e["won"]]
        return {"found":len(self.entries),"won":len(won),
                "win_rate":round(len(won)/len(self.entries),4) if self.entries else 0,
                "value_won":sum(e["value"] for e in won)}

class ClaimLedger:
    """Fact vs speculation: confirmed needs a source, else speculation."""
    def __init__(self): self.claims=[]
    def add(self,text,source=None):
        self.claims.append({"text":text,"source":source,
                            "status":"confirmed" if source else "speculation"})
    def confirmed(self): return [c for c in self.claims if c["status"]=="confirmed"]
    def speculation(self): return [c for c in self.claims if c["status"]=="speculation"]

def profit_breakdown(price, costs):
    total=sum(costs.values()); profit=round(price-total,2)
    return {"price":price,"costs":costs,"total_cost":round(total,2),
            "profit":profit,"margin_pct":round(100*profit/price,2) if price else 0}
