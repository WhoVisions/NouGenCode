"""Steal-candidate reflexes from 41 use cases, built native + then some.
Pure logic; surfaces (chat, cron, browser) consume state. Approval gates kept."""
import re
from dataclasses import dataclass, field

# ADHD gatekeeper: park ideas, reel back to current build
@dataclass
class Gatekeeper:
    current:str=""; parked:list=field(default_factory=list)
    def start(self,task): self.current=task; return task
    def new_idea(self,idea):
        if self.current and idea!=self.current:
            self.parked.append(idea); return {"parked":idea,"back_to":self.current}
        self.current=idea; return {"started":idea}
    def finish(self):
        done,self.current=self.current,(self.parked.pop(0) if self.parked else "")
        return {"done":done,"next":self.current}

# Direct-booking undercut: cheaper direct, skip platform fees
def direct_price(platform_price,fee_pct,undercut_pct=5):
    direct=round(platform_price*(1-undercut_pct/100),2)
    fee_saved=round(platform_price*fee_pct/100,2)
    return {"platform":platform_price,"direct":direct,
            "guest_saves":round(platform_price-direct,2),"fee_avoided":fee_saved,
            "owner_net_gain":round(fee_saved-(platform_price-direct),2)}

# Inventory sync: list/update/remove, compliance upfront
def inventory_diff(listed,current):
    return {"add":[k for k in current if k not in listed],
            "remove":[k for k in listed if k not in current],
            "reprice":[k for k in current if k in listed and current[k]!=listed[k]]}
def listing_ok(ad):
    return bool(ad.get("real_photo") and ad.get("price") and ad.get("info") and ad.get("compliance_first"))

# Schedule-photo paycheck: only own row, proofread, line-by-line
def own_row(rows,name): return [r for r in rows if r.get("name")==name]
def paycheck(hours,rate,sunday_hours=0,sunday_premium=0.5,dues=0):
    base=round(hours*rate,2); prem=round(sunday_hours*rate*sunday_premium,2)
    return {"base":base,"sunday_premium":prem,"dues":-dues,"net":round(base+prem-dues,2),
            "proofread_required":True}

# Train crossing + fridge countdown
def crossing_alert(eta_min,train_min,window=6):
    return {"alert":abs(eta_min-train_min)<=window,
            "action":"reroute" if abs(eta_min-train_min)<=window else "proceed"}
def fridge_countdown(items,today_day):
    return sorted(({"item":n,"days_left":exp-today_day} for n,exp in items),
                  key=lambda x:x["days_left"])

# Casual comment: formal bullets get hidden, casual stays
def casualize(text):
    lines=[re.sub(r'^\s*[-*•]\s*','',l).strip() for l in text.splitlines() if l.strip()]
    out=" ".join(lines)
    return out[0].lower()+out[1:] if out else out

# Gas optimization: gallons to escape expensive zone
def gas_escape(distance_mi,mpg,tank_gal,current_gal,price_here,price_there):
    need=max(0.0,distance_mi/mpg-current_gal); need=min(need,tank_gal-current_gal)
    return {"buy_here_gal":round(need,2),"fill_there_gal":round(tank_gal-current_gal-need,2),
            "saved":round((tank_gal-current_gal-need)*(price_here-price_there),2)}

# Receipt survey harvest
def survey_queue(receipts): return [r for r in receipts if r.get("survey_code") and not r.get("done")]

# Family tree frontier
def tree_frontier(people):
    return [p for p in people if not p.get("father") or not p.get("mother")]

# Build-own-app decision: subscription vs build
def build_or_pay(monthly,build_hours,hour_value=50):
    payback=round(build_hours*hour_value/monthly,1) if monthly else None
    return {"payback_months":payback,"build":payback is not None and payback<=12}

# Schedule audit: did jobs actually run
def audit_jobs(expected,ran):
    return {"missed":[j for j in expected if j not in ran],"ran":sorted(set(expected)&set(ran))}

# Earn-keep outreach pipeline (approval before send)
@dataclass
class EarnKeep:
    leads:list=field(default_factory=list); approved:bool=False
    def draft(self,business): 
        d={"business":business,"offer":"one-page site","status":"draft-needs-approval"}
        self.leads.append(d); return d
    def sendable(self): return [l for l in self.leads if self.approved]

# Offline hobby app spec / school / cookbook / feed filter / yt-podcast
def offline_pack(features): return {"offline":True,"features":features,"sync_when_online":True}
def lesson_plan(kids,subjects,weeks=36,dyslexia=True):
    return {"lessons":kids*subjects*weeks,"dyslexia_reading":dyslexia}
def recipe_score(salt_g,sugar_g,salt_max=6,sugar_max=50):
    return {"salt_ok":salt_g<=salt_max,"sugar_ok":sugar_g<=sugar_max}
def friends_only(posts): return [p for p in posts if p.get("personal")]
def yt_podcast_due(channels,last_check_h,interval_h=2):
    return [c for c in channels if last_check_h.get(c,99)>=interval_h]
def free_plan_handoff(usage,limits):
    return [a for a in usage if usage[a]>=limits.get(a,100)]
def comment_playlist(comments,marker="for the playlist"):
    return [c["song"] for c in comments if marker in c.get("text","").lower() and c.get("song")]
def shared_notepad(sections,mine,update):
    sections=dict(sections); sections[mine]=update; return sections
def checkin_watch(points,hit,alert_after_missed=1):
    missed=[p for p in points if p not in hit]
    return {"missed":missed,"alert_neighbor":len(missed)>=alert_after_missed}
def avatar_outfit(occasion):
    return {"holiday":"festive","weather":"rain gear","game":"team jersey",
            "city":"local style","gym":"trainer"}.get(occasion,"default")
