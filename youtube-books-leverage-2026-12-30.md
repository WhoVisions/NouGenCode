# YouTube Books leverage — 2026-12-30

> **Release boundary (2026-12-30):** The notes below are original donor analysis,
> not a release receipt. The installed command is now `nougencode books-plan`;
> it produces candidate-only, offline plans. Raw address collection is disabled.
> The 1,000-view rule is exploratory, motion coverage is planned not measured,
> stage records do not authenticate consent, and publishing/capture remain
> disabled pending dedicated release and consent adapters. See README.

Donor: "YouTube Books just launched! 10 ways authors can take advantage of it"
https://www.youtube.com/watch?v=h4LYmHRh9uw (transcript supplied by Dave 2026-12-30).
Reversed natively: nothing downloaded, installed, subscribed, or copied.
Nothing posted, spent, or messaged.

## Verified live (2026-12-30) vs donor-claimed vs unknown

VERIFIED (multiple live sources, launch coverage Dec 10-14, 2026):
- youtube.com/books exists: launched US-only 2026-12-10, "community-driven
  space" — official books beside recaps, TBR lists, theories, creator book
  clubs, reviews; genre shelves, To Be Read list, resume across listens.
  Sources: insidecoveraudio.com, thepressabides.com, androidauthority.com,
  massimomarinoauthor.com (all citing YouTube official blog, Steve McLendon,
  Dec 10, 2026).
- Audiobooks: YouTube's own post names INaudio + Podium; Publishers Weekly /
  Publishers Lunch widen the launch list to HarperCollins, Podium, RBmedia
  (Recorded Books), INaudio. Donor said "two distributors" — half the list.
- Listening free (ad-supported; Premium ad-free per Publishing Perspectives).
  Each audiobook = playlist, one video per chapter, on publisher channel.
- No open self-service door for an indie author as of Dec 11 coverage: entry
  runs through publisher/distributor (INaudio = ex-Findaway Voices, the indie
  route). Catalog size and per-listen payout: NOT disclosed.
- YouTube Shopping eligibility (YouTube help pages read Dec 14-26, 2026 by
  three independent guides): expanded Partner Program tier — 500 subscribers,
  3 public uploads/90 days, 3,000 watch hours/12mo OR 3M Shorts views/90d,
  eligible country (US yes). Donor's "500 subs, 3,000 watch hours" checks out.
  Ad-revenue tier rises Feb 1, 2027; Shopping tier unchanged.

DONOR-CLAIMED, NOT VERIFIED:
- Early-adopter algorithmic grace/push. Plausible platform behavior, no
  source confirms it. Treat as hypothesis, test cheap.
- Monetization of Books views assumed by donor; payout terms undisclosed.

UNKNOWN (the donor's best question, still open):
- Customer-data ownership on Shopping book sales. No live source answers it.
  Platform default: subscriber/audience graph is not exportable; owned email
  list is. Plan as if YouTube keeps the buyer data until proven otherwise.

## The 10 strategies mapped to Dave's assets

Customer-data answer for every row: discovery is rented, the list is owned.
Lead magnet delivers on an owned channel (email / tenant shard memory) —
that IS the NouGen pitch: "he who has the data has the power" is why shards
exist. Every funnel below ends in owned capture, never platform-only.

1. Chapter preview / read-along + concept logline test.
   Invariant: free opening chapters, one owned-list CTA; loglines validated
   before building. Dave asset: MRI v5 script (132 scenes) — scene 1-3
   read-along is the preview; Research Lab thesis excerpts as nonfiction
   preview. BUILD-NOW (funnel module done); recording needs Dave's voice call.
2. Companion playlist (glossary, maps, deleted scenes, family tree).
   Invariant: world material that inflates word count lives as video.
   Dave asset: Styx erased-places (maps, eviction records, family lines) and
   MRI Hotel Visions lore. BUILD-NOW (module done, spoiler-tagged).
3. Spoiler-segmented book club (chapters 1-15 / 16-30 / ...).
   Invariant: segment discussion by progress so late joiners aren't spoiled.
   Dave asset: NouGen News desk already segments editions; AI-with-Dave class
   cohorts are a ready book club. BUILD-NOW (module done).
4. Reader-theory videos / livestream.
   Invariant: invite predictions, author keeps control, correct guessers
   become community. Dave asset: MRI mystery structure; News desk theory
   segments. BUILD-NOW (ledger done).
5. Deleted scenes / exclusive content, narrated by others if needed.
   Invariant: cut material is inventory, not waste. Dave asset: Research Lab
   1.31M cumulative characters — rejected/held papers are deleted scenes with
   receipts; Christmas 1914 / SHARDS cut beats. BUILD-NOW as catalog;
   narration route needs Dave (voice rules).
6. Author recommendation videos ("if you liked X, read this") + trend-jack.
   Invariant: reader-facing comps, long-form BookTok move. Dave asset:
   NouGenAI channel + outlier desk already runs money/timeframe/constraint
   packaging. NEEDS-DAVE: which book is the product — MRI, thesis volume,
   or De'light Club brand book.
7. Visual audiobooks (soft animation over narration).
   Invariant: audiobook + visual layer for watchers/kids. HOUSE OVERRIDE:
   donor's near-still lo-fi plate violates motion-every-frame; planner module
   rejects still beats, requires parallax/push/kinetic-caption/B-roll/3D map.
   Dave asset: full video ladder (hero overlay, kinetic captions, maps).
   BUILD-NOW (planner done); render needs Dave go.
8. Collab with BookTubers (joint live, ARC review, interview, clip the moment).
   Invariant: borrow a trusted reviewer's audience. Dave asset: fleet lanes
   are reviewers already; external BookTuber outreach = messaging, NEEDS-DAVE
   word before any contact. ARC ledger built.
9. Sequel-wait content + ARC/beta recruitment from proven readers.
   Invariant: waiting readers are the feedback pool; feedback taken makes
   advocates. Dave asset: class students + News audience as beta pool;
   De'light Club samples = physical ARC analog. BUILD-NOW (ledger done).
10. Evergreen video library + 30-day experiment, packaging gate 1,000 views.
    Invariant: ideal-reader-targeted library compounds; below 1,000 views
    judge packaging (thumbnail/title), not the idea. Dave asset: NouGenAI
    channel, 3 shorts/day system, packaging law already locked.
    BUILD-NOW (library + experiment modules done).

## Built native (dependency-free, 12/12 tests)

~/workspace/proactivity/youtube-books-native/ — ytbooks package:
funnel (preview->magnet->owned list, platform delivery rejected),
club (spoiler ranges + safe room), companion (spoiler-tagged playlist),
theory (prediction ledger + leaderboard), visual (motion-required scene
planner, still plates rejected), arc (reader stages, forward-only),
library (reader-share + ideal-reader gaps), experiment (1,000-view
packaging gate + logline pick). Skill: youtube_books_native.

## Content (nothing posted)

NouGenAI short script — "YOUTUBE OWNS YOUR READERS. UNLESS."
Hook (0-3s, headline <=4 words): "WHO OWNS YOUR READER?"
Beat 1: YouTube Books launched Dec 10. Free audiobooks, warm readers,
shopping links. (B-roll: bookshelf scroll, genre shelves)
Beat 2: One question nobody answered: when your book sells, who keeps
the customer's email? (kinetic caption: DATA = POWER)
Beat 3: Platform keeps the graph. You keep what you capture. Chapter
preview free, next chapter for an email. That's the whole funnel.
Beat 4: My memory system is built on that answer — your list, your
shards, your house. NouGen. We have memory.
CTA: "Comment LIST and I'll show the funnel." (Dave approves before post)

AI-with-Dave class segment (20 min): "Rented discovery, owned list."
1. The Dec 10 launch, verified facts vs hype (5m)
2. Build the preview funnel live with the module (7m)
3. Spoiler club + companion playlist from one chapter (5m)
4. Homework: logline test, packaging gate 1,000 views (3m)

## Top 3 moves

1. MRI preview funnel: scenes 1-3 read-along on NouGenAI, scene 4 behind
   owned list. Book product decision is Dave's; funnel is built.
2. Research Lab thesis volume as the nonfiction book: 1.31M chars already
   written, deleted scenes = held/rejected papers, companion = methods.
   INaudio route is the only indie audiobook door found — check terms
   before any upload (exclusivity trap donor flagged re Audible).
3. Styx companion playlist: maps + eviction records + family lines is
   exactly the Tolkien-walks-the-map format, and nobody else has the island.
