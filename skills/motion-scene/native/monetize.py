"""YouTube first-month monetization donor reversed native.
Donor numbers unverified claims, labeled; invariants are the build."""
import copy as _copy, math as _math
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
            # hidden subscriber count: unknown, not a yes and not a crash
            "outlier": (None if subs is None
                        else bool(views >= min_views and subs < max_subs)),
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
    # round up: one view short is still under the target
    views = _math.ceil(target_hours * 60 / avd_minutes)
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
_MONEY = _re.compile(r"\$\s?\d[\d,]*(?:\.\d+)?\s*(?:/\s*day|per\s+(?:day|client|month|week)|/mo|k\b)?", _re.I)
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

# --- Creator masterclass donor (EwVfILFo1wQ, reversed 2026-12-18) ---
# Invariants only; no course/workbook/Stan/BSP touched. Claims donor-unverified.
CREATOR_PHASES = {
    "build": "foundations: brand clarity, positioning, profile, owned list; "
             "skipping it starves scale",
    "scale": "growth content: research, packaging, hooks, cadence, analytics",
    "profit": "monetization: platform pay, digital products, brand collabs",
    "order": ["build", "scale", "profit"],
    "rule": "most want scale first; without build, scale has nothing to "
            "convert",
}
STRATEGIES = {
    "niche": {"rotate": "content pillars (subtopics)",
              "speed": "fastest (donor claim)",
              "proper": "who it is for + what content + how it helps; a bare "
                        "industry word is a category, not a niche"},
    "audience": {"rotate": "one particular person's interests",
                 "speed": "medium (donor claim)",
                 "proper": "pick one person, many topics positioned for them; "
                           "algorithms read human behavior"},
    "identity": {"rotate": "life pillars / recurring interests",
                 "speed": "slowest (donor claim)",
                 "proper": "you are the niche, but strategy still required; "
                           "posting whatever you want is the trap"},
}
PLATFORM_FIT = {
    "instagram": {"embedding": "account-level: whole account assigned one "
                               "topic (donor claim)",
                  "strategy": "niche required; lifestyle mix starves the "
                              "embedding",
                  "form": "vertical short-form reels",
                  "strength": "batch creators, coaches/educators, brand "
                              "collabs, digital products",
                  "pay": "platform monetization weak (donor claim)"},
    "tiktok": {"embedding": "per-video: each video categorized separately "
                            "(donor claim)",
               "strategy": "any: niche, audience, or identity",
               "form": "vertical short-form, casual face-to-camera",
               "strength": "testing/testing niches, casual creators, shop/"
                           "live/affiliates",
               "pay": "decent platform options (donor claim)"},
    "youtube": {"embedding": "search + homepage; SEO carries non-niche "
                             "strategies",
                "strategy": "any, with SEO understood",
                "form": "long-form home; packaging per video",
                "strength": "die-hard community, best platform pay "
                            "(donor claim)",
                "pay": "slowest growth, best pay (donor claim)"},
}
PLATFORM_PAIRING = {
    "focus": "one platform for strategy/effort at the start; repurpose "
             "elsewhere only with spare capacity",
    "best_pair": ["tiktok", "youtube"],
    "pair_method": "short-form tests on TikTok, repurpose as Shorts, "
                   "long-form versions on YouTube, direct viewers across",
    "weak_pair": ["instagram", "youtube"],
    "weak_reason": "IG short-form audience rarely converts to long-form "
                   "(donor observation, unverified)",
    "gut_check": "pick the platform you consume on and want to be named "
                 "for (the YouTuber / the TikToker)",
}
def platform_strategy_fit(strategy, platform):
    s, p = strategy.lower(), platform.lower()
    if s not in STRATEGIES or p not in PLATFORM_FIT:
        return {"fit": False, "reason": "unknown strategy/platform"}
    if p == "instagram" and s != "niche":
        return {"fit": False, "reason": "IG account embedding needs one "
                "topic; " + s + " mix will not embed (donor claim)"}
    # copies: a caller editing the answer must not edit the tables
    return {"fit": True, "platform": _copy.deepcopy(PLATFORM_FIT[p]),
            "strategy": _copy.deepcopy(STRATEGIES[s])}
def brand_brainstorm(known_for=None, content=None, who=None,
                     dream_brands=None):
    """Three questions; dream brands as fallback clarity source."""
    answers = {"known_for": known_for, "content": content, "who": who}
    missing = [k for k, v in answers.items() if not v]
    return {"answers": answers, "missing": missing,
            "ready": not missing,
            "fallback": None if not missing else
                "name dream brands and create content those brands would "
                "want to see" if not dream_brands else
                {"dream_brands": dream_brands,
                 "rule": "create in alignment with those brands"},
            "horizons": ["1 year", "3-5 years",
                         "podcast-intro test: how are you introduced"],
            "advice_probe": "ask people close to you what they would come "
                            "to you for advice on",
            "rule": "brainstorm is a starting point, not final; act "
                    "without full clarity, clarity follows action"}
def positioning(audience, result, method_or_timeframe, verb="help",
                cta=None, nameplate=None):
    """Unique edge: I help [audience] achieve [result] through "
    [method/timeframe]. Bio = unique edge + CTA to somewhere owned."""
    edge = f"I {verb} {audience} achieve {result} through " \
           f"{method_or_timeframe}"
    return {"unique_edge": edge, "cta": cta,
            "cta_rule": "lead to somewhere owned (email list); platforms "
                        "can disappear overnight",
            "nameplate": nameplate,
            "nameplate_rule": "bold name field is the search surface: put "
                              "the term the audience searches (e.g. "
                              "'content creator tips'); on TikTok it is "
                              "also the comment byline",
            "bio_rule": "bio is about who should follow and why, not "
                        "about you; email visible if brand collabs wanted",
            "limits": {"instagram_bio_chars": 150,
                       "tiktok_bio_chars": 80},
            "youtube_note": "profile matters less; viewers land on a "
                            "video, so title/thumbnail packaging carries "
                            "positioning"}
DONOR_CLAIMS_MASTERCLASS = {
    "source": "EwVfILFo1wQ creator masterclass transcript, "
              "Dave-uploaded 2026-12-18",
    "claims": ["100k IG followers in <6 months (students)",
               "YouTube monetized in 3 months (students)",
               "creator economy $250B 2025 to $480B+ 2027 (Goldman "
               "Sachs per donor)",
               "bio change alone brought followers in 24h (student)",
               "one email replaced a corporate job (student, 2020)",
               "reel rates $3,000/$3,500/$7,000/$10,000 examples",
               "IG pays ~5 cents on millions of views (rhetorical)"],
    "verified": False,
    "note": "all donor-reported, none independently verified; no course, "
            "workbook, Stan, Canva, or BSP touched"}

CHANNEL_TAGLINE = "Memory is the Discount. And Nou Gen is the way."
# Dave, 2026-12-18: channel tagline, closes slate #1.
