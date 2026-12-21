"""YouTube first-month monetization donor reversed native.
Donor numbers unverified claims, labeled; invariants are the build."""
def rpm(revenue,views): return round(revenue/views*1000,2) if views else 0
def revenue_split(long_ads,premium,shorts):
    total=round(long_ads+premium+shorts,2)
    return {"total":total,
      "long_pct":round(long_ads/total*100,1),"premium_pct":round(premium/total*100,1),
      "shorts_pct":round(shorts/total*100,2),
      "lesson":"shorts are funnel to long-form, not revenue"}
def daily_avg(total,days): return round(total/days,2)
def concentration(top_n_revenue,total): return round(top_n_revenue/total*100,1)
def back_catalog_share(back_revenue,total): return round(back_revenue/total*100,1)
def watch_hours_eta(current,target,daily_rate):
    if daily_rate<=0: return None
    return {"days":round((target-current)/daily_rate,1),
            "note":"one breakout video can 20x daily rate; ETA is a lens not a verdict"}
def sponsor_gate(used_it,genuinely_like):
    return {"accept":bool(used_it and genuinely_like),
            "rule":"only products actually used and genuinely liked, any price"}
def monetization_ready(adsense_address,tax_info,video_ready):
    return {"ready":all([adsense_address,tax_info,video_ready]),
      "prep":["AdSense address+tax correct before applying",
              "video ready to post the day monetization lands",
              "apply the moment eligible; approval can be next morning"]}
def cadence(long_per_month,shorts_per_month):
    return {"long_every_days":round(30/long_per_month,1) if long_per_month else None,
            "shorts":shorts_per_month,"floor":"at least one long per week, goal 2-3"}
def tool_costs(costs): return {"monthly":round(sum(costs.values()),2),"items":costs,
    "note":"tools optional; time is the bigger investment"}
def comment_loop(comments):
    """Series built from viewer comments: learn from audience, share back."""
    return {"ideas":len(comments),"loop":"comments -> video -> comments",
            "rule":"read and reply yourself; do not automate the human part"}
def channel_math(views,watch_hours,subs_gained,revenue):
    return {"rpm":rpm(revenue,views),"hours_per_1k_views":round(watch_hours/views*1000,1),
            "subs_per_1k_views":round(subs_gained/views*1000,2)}
DONOR_CLAIMS={"first_month_youtube":1943.87,"days_earning":25,"daily":77.75,
 "long_ads":1762.86,"premium":178.07,"shorts":2.93,"rpm":10.75,
 "views":360000,"watch_hours":15700,"subs_gained":2100,
 "sponsors":650,"total_with_sponsors":2593.87,"top5_pct":81,
 "back_catalog_pct":87,"tools_monthly":127,"verified":False}
