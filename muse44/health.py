"""Tao-style meal/med log + delayed peak; menu recommender. Not medical advice."""
from datetime import datetime, timedelta
def med_streak(days):
    """Longest/current consecutive both-doses streak from [(date,morning,evening)]."""
    cur=best=0
    for _,m,e in sorted(days):
        cur = cur+1 if (m and e) else 0; best=max(best,cur)
    return {"current":cur,"best":best}

def delayed_peaks(meals, readings, window_h=4):
    """meals [(iso,name)], readings [(iso,value)] -> peak value+lag per meal."""
    out=[]
    for t,name in meals:
        start=datetime.fromisoformat(t); best=None
        for rt,val in readings:
            r=datetime.fromisoformat(rt)
            if start<=r<=start+timedelta(hours=window_h):
                lag=(r-start).total_seconds()/3600
                if best is None or val>best[0]: best=(val,round(lag,2))
        out.append({"meal":name,"peak":best[0] if best else None,"lag_h":best[1] if best else None})
    return out

def menu_pick(menu, likes, dislikes, allergens=()):
    """Score menu items against known prefs; allergens hard-excluded."""
    scored=[]
    for item in menu:
        tags=set(item.get("tags",[]))
        if tags & set(allergens): continue
        score=len(tags & set(likes))-2*len(tags & set(dislikes))
        scored.append((score,item["name"]))
    return [n for _,n in sorted(scored,reverse=True)]
