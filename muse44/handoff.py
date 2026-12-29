"""Lena-style shared-docs handoff manifest + family/ops boards."""
import hashlib, json
def handoff_manifest(docs):
    """docs {name: text} -> manifest another AI can pick up from."""
    return {name:{"sha256":hashlib.sha256(text.encode()).hexdigest()[:16],
                  "chars":len(text)} for name,text in sorted(docs.items())}

def manifest_diff(old,new):
    return {"added":sorted(set(new)-set(old)),"removed":sorted(set(old)-set(new)),
            "changed":sorted(k for k in set(old)&set(new) if old[k]!=new[k])}

def morning_briefing(invoices, schedule, outstanding):
    return {"due_today":list(schedule),
            "outstanding_total":round(sum(i["amount"] for i in outstanding),2),
            "outstanding_count":len(outstanding),
            "invoices_to_send":[i["id"] for i in invoices if i.get("status")=="draft"]}

def mileage_log(trips):
    miles=sum(t["miles"] for t in trips); fuel=sum(t.get("fuel_cost",0) for t in trips)
    return {"miles":miles,"fuel_cost":round(fuel,2),
            "cost_per_mile":round(fuel/miles,3) if miles else 0}
