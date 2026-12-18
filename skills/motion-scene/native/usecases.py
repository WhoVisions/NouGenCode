"""41 Muse use cases reversed: pattern registry, steal scoring, gates."""
from dataclasses import dataclass

@dataclass
class UseCase:
    name:str; pattern:str; invariant:str; gate:str="approval"
    dave_has:str=""  # existing NouGen equivalent, empty = steal candidate

CASES=[
 UseCase("bill-vs-contract","dispute","check bill against own paperwork; coverage already bought writes the dispute","approval","Bluevine dispute packet"),
 UseCase("crew-orchestrator","orchestration","plan + assignments across models; never invent name/number/fact; second AI checks public/important work","second-ai-check","fleet lanes + Jensen/Opus/Fable"),
 UseCase("content-desk","orchestration","two AIs verify every quote word-for-word; nothing posts/sends/spends without owner yes","approval","news desk boards"),
 UseCase("tax-organizer","money","organize taxes year-round, claimed $30k saved (unverified)","approval","Tracker ledger"),
 UseCase("family-tree","research","425 ancestors to 1740s; email foreign government records office"),
 UseCase("direct-booking-undercut","commerce","compare platform prices, offer cheaper direct, skip fees"),
 UseCase("receipt-survey","money","take receipt surveys, harvest reward codes"),
 UseCase("inventory-sync","commerce","list/update/remove marketplace inventory daily; compliance wording upfront; playbook spaces; weekly clear-out of one-offs","approval"),
 UseCase("agent-org-chart","orchestration","7 agents GM/content/leads/clients/money/scout/watcher; spoken morning brief; watch groups hourly, draft replies","approval","Hotel Visions"),
 UseCase("back-office","commerce","store, social, clips with subtitles, back-pay fight; craft person stays on stage","approval"),
 UseCase("adhd-gatekeeper","focus","park new ideas for later, reel owner back to current work",""),
 UseCase("clip-factcheck","content","best 45s clip, every line checked against actual script; fact-check is the real work","second-ai-check","forever-watch verify"),
 UseCase("mileage-split","money","statement + timeline split work/personal miles; approve before log; claim only sure miles; toll split; monthly reconcile","approval","DoorDash/Plaid"),
 UseCase("staff-by-hat","orchestration","one Muse per hat: boss, briefs, background checks, grants","approval","fleet lanes"),
 UseCase("build-own-app","build","replace paid simple app with own build, cancel subscription; movie roulette; grocery list that knows taste",""),
 UseCase("schedule-audit","reliability","audit scheduled jobs actually ran; lazy answer -> go look it up; treat like new hire not magic",""),
 UseCase("ebook-store","commerce","store + ebooks + site, business with zero hires","approval"),
 UseCase("earn-keep","commerce","one-page sites for local businesses, own outreach/social, Pi hosting, revenue funds upgrades","approval"),
 UseCase("assistant-to-assistant","negotiation","assistants negotiate inside owner limits, book pickup, gift intel, group dinner plan; knock approval for new contacts","approval","Hotel Visions tenants"),
 UseCase("school-daycare-app","build","full year lessons 4 kids 6 subjects dyslexia reading + daycare app, zero code by owner",""),
 UseCase("offline-hobby-app","build","terrain map, species odds by time/date, fire bans, runs offline on phone",""),
 UseCase("cookbook-health","health","family recipes rated vs health targets, dinner plan vs calendar, grocery by store section, health check-in",""),
 UseCase("custom-daily-apps","build","browser/notes/clip-maker custom made, don't shop for apps",""),
 UseCase("yt-to-podcast","content","check channels every 2h, new videos to MP3 podcast feed, hard run before commute",""),
 UseCase("friends-only-feed","filter","dashboard of only personal posts, 42 of 152, skip reshares",""),
 UseCase("band-member","creative","drums/mixing/mastering from finger drums + free samples",""),
 UseCase("free-plan-stretch","orchestration","team on free plans, shared folder read/write, handoff when limit hits",""),
 UseCase("idea-mining","memory","mine old AI chats by date into one master idea list","shards recall"),
 UseCase("tailscale-leash","safety","private network, kill switch one line; scheduled jobs read-only; nothing sends/pays/books/deletes without approval; detective work vs final call","approval","node/relay + approval cards"),
 UseCase("restore-kit","memory","one file memory+personality+rules in two places; weekly live-vs-known-good check; rebuild after wipe","forever-memory loop"),
 UseCase("schedule-photo-paycheck","money","photo of schedule, read only own row, proofread, two calendars, paycheck line-by-line estimate","approval"),
 UseCase("schedule-aware-briefing","focus","briefings wait until home; tracker only when package moving; quiet while working/sleeping; token economy","proactive settings"),
 UseCase("casual-comment","content","formal bullet comments get flagged/hidden; casual same words stay up",""),
 UseCase("comment-playlist","content","daily check comments for song requests, add to playlist",""),
 UseCase("overnight-clock","focus","run on owner's shift clock; cert study, interview cheat sheet, spoken email status, valet timing",""),
 UseCase("train-fridge","home","location+train schedule crossing alert reroute; receipt freezer check; fridge countdown; food/calorie/spend log",""),
 UseCase("car-ready","home","precondition climate, camping mode, navigation set before arrival",""),
 UseCase("email-podcast","content","important email as multi-person podcast + local news podcast","generate_podcast"),
 UseCase("gas-optimization","money","exact stop + gallons to escape expensive state, fill after; free seat upgrades only; hotel total-cost breakdown","approval"),
 UseCase("shared-calendar-notepad","negotiation","far-future shared calendar event as assistant-to-assistant notepad, each updates own section",""),
 UseCase("spaces-index","memory","29 living spaces; index space tracks all spaces + update frequency incl itself","spaces"),
 UseCase("homestead-checkin","safety","machine maintenance prediction, house warm-up, route check-in points, missed check-in alerts neighbor","approval"),
 UseCase("avatar-outfits","creative","avatar outfits for holidays/weather/city/game day","avatar"),
 UseCase("repair-coach","build","private livestream repair, coach every bolt in headphones",""),
 UseCase("accessibility-independence","accessibility","typing/reading/appointments/journals for quadriplegic owner; speech-to-text+vibration bridge, hearing-aid rescue in an hour",""),
]

def steal_candidates():
    """Patterns Dave doesn't already run natively."""
    return [c for c in CASES if not c.dave_has]

def by_pattern(p): return [c for c in CASES if c.pattern==p]

def gates():
    """Hard rules that repeat across cases."""
    return {"no-invent":"never invent name, number or fact",
            "second-ai-check":"important/public work checked by a different AI than maker",
            "approval":"nothing posts, sends, spends, pays, books or deletes without owner yes",
            "read-only-jobs":"scheduled background jobs get read-only access",
            "approve-before-log":"owner approves split/estimate before it is logged",
            "conservative-claim":"claim less than sure rather than risk audit"}
