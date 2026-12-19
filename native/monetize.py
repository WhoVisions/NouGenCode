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

# --- Claude YouTube automation donor (TDBOuj6bgds, Dave 2026-12-18) ---
# Invariants reversed native; no vidIQ/cutly subscription. Monetization and
# view claims donor-reported, unverified (DONOR_CLAIMS_AUTOMATION below).
def outlier_score(views, subs, min_views=500_000, max_subs=10_000):
    """Idea did the job, not the subscriber base: huge views, small channel."""
    ratio = round(views / subs, 1) if subs else None
    return {"views": views, "subs": subs, "views_per_sub": ratio,
            "outlier": bool(views >= min_views and subs < max_subs),
            "rule": "mine <10k-sub channels with 500k+ views; big-channel "
                    "virals prove audience, not idea"}
def retention_target(finish_pct):
    """Script aim: 40-50% of clickers watch to the end."""
    return {"finish_pct": finish_pct, "in_band": 40 <= finish_pct <= 50,
            "rule": "every second counts; viewer must feel skipping loses "
                    "something important"}
def narration_only(script_sections):
    """Extract voiceover text: drop subtitles/timestamps/stage directions."""
    keep = [s["text"] for s in script_sections
            if s.get("kind") == "narration" and s.get("text")]
    return {"narration": "\n".join(keep), "lines": len(keep),
            "dropped": len(script_sections) - len(keep)}
def voiceover_control(own_script, own_voice):
    return {"full_control": bool(own_script and own_voice),
            "rule": "own script + own voiceover beats idea-to-auto; "
                    "auto duration follows the voiceover length"}
def packaging_gate(title, thumbnail, idea_proven):
    return {"ready": bool(title and thumbnail and idea_proven),
            "rule": "packaging sells, but only on a proven idea; "
                    "clicks without retention do not compound"}
def upload_checklist(keyword_filename, description_keywords, category,
                     tags, languages_processed):
    checks = {"keyword_filename": bool(keyword_filename),
              "description_keywords": bool(description_keywords),
              "category": bool(category), "tags": bool(tags),
              "unlisted_until_languages_processed": bool(languages_processed)}
    return {"checks": checks, "ready_to_go_public": all(checks.values()),
            "rule": "upload unlisted; go public only after language "
                    "processing so non-English reach is not lost"}
def watch_hours_math(avd_minutes, target_hours=4000):
    """Views needed at a given average view duration. Donor math, exact."""
    if avd_minutes <= 0: return None
    views = round(target_hours * 60 / avd_minutes)
    return {"avd_minutes": avd_minutes, "target_hours": target_hours,
            "views_needed": views,
            "note": "5min AVD -> 48k views; donor rounds to ~50k"}
DONOR_CLAIMS_AUTOMATION = {"monetization_days": 3, "earning_days": "~6-7",
    "watch_hours": 4000, "subs": 1000, "first_video_views": 213,
    "avd_minutes": 5, "video_minutes": 12, "impressions": 400_000,
    "search_pct": 17, "hashtag_views": 6000, "verified": False,
    "basis": "donor-reported on screen, not independently verified"}

# --- Outlier hunt 2026-12-18 (Dave pasted lane report 21:11 EST) ---
# View/sub numbers below are lane-reported, NOT independently verified here.
# Pattern across winners: money number + timeframe + constraint.
# Generic how-to loses; specific receipts win.
import re as _re
_MONEY = _re.compile(r"\$\s?[\d,]+(?:\.\d+)?\s*(?:/\s*day|per\s+(?:day|client|month|week)|/mo|k\b)?", _re.I)
_TIME = _re.compile(r"\b(?:in\s+)?\d+\s*(?:hours?|days?|weeks?|months?|minutes?)\b|\b(?:overnight|in a week|in a month)\b", _re.I)
_CONSTRAINT = _re.compile(r"\b(?:only|faceless|claude|with a 9-?5|no\s+\w+|without\s+\w+|zero[- ]cost|free)\b", _re.I)
def title_pattern(title):
    """Gate: money number + timeframe + constraint, all three present."""
    money = _MONEY.search(title or "")
    time = _TIME.search(title or "")
    constraint = _CONSTRAINT.search(title or "")
    parts = {"money": money.group(0).strip() if money else None,
             "timeframe": time.group(0).strip() if time else None,
             "constraint": constraint.group(0).strip() if constraint else None}
    missing = [k for k, v in parts.items() if not v]
    return {"title": title, "parts": parts, "score": 3 - len(missing),
            "missing": missing, "ready": not missing,
            "rule": "money number + timeframe + constraint "
                    "($300/day + 2 weeks + Claude only); "
                    "generic how-to loses, specific receipts win"}
def receipts_rule(has_receipts, source=None):
    """A money claim ships only with receipts behind it, else labeled."""
    return {"ship_as_fact": bool(has_receipts), "source": source,
            "label": None if has_receipts else "unverified",
            "rule": "specific receipts win; no receipt = label unverified, "
                    "never present lane/donor numbers as measured",
            "unfair_version": "real fleet + real Tracker ledger + real "
                              "timeframe: show the agent fleet's actual "
                              "daily cost ledger on camera; nobody else "
                              "can, because nobody else is running one"}
OUTLIER_HUNT_2026_12_18 = {
    "clean_outlier": {"channel": "George Clicks",
        "title": "How My Faceless Channel Made $300/day in 2 Weeks "
                 "(Claude Only)",
        "views": 613_524, "subs_now": 18_300, "subs_gained_32d": 9_300,
        "subs_before_estimate": 9_000,
        "note": "~9k before growth = under the 10k gate; idea did the "
                "work, not the audience (estimate derived from "
                "lane-reported figures)"},
    "deeper_band": [
        {"channel": "Economy Media", "views": 4_120_000, "subs": 142_000,
         "views_per_sub": 29,
         "title": "How AI Became More Expensive Than The Workers It "
                  "Replaced"},
        {"channel": "Zubair Trabzada", "views": 503_000,
         "title": "The TRUTH About Selling AI Automations to Businesses"},
        {"channel": "Patrick Dang", "views": 369_000,
         "note": "AI money at night, even with a 9-5"},
        {"channel": "Sanji Nai-Chien", "views": 296_000, "subs": None,
         "note": "faceless channel, $120/day, built in 2 hours; "
                 "subs unverified"},
        {"channel": "vidIQ", "views": 307_000,
         "note": "faceless channel YouTube won't demonetize; the "
                 "originality gate is itself a proven topic"}],
    "pattern": "money number + timeframe + constraint",
    "verified": False,
    "basis": "lane-reported 2026-12-18, not independently verified; "
             "report at workspace/youtube-outlier-system/HUNT-2026-12-18.md "
             "(lane side), tail candidates unfinished"}
