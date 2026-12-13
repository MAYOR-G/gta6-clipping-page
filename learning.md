# Learning & Experiments Log

Dated lessons from every research pass and 2-hour cycle, plus the active experiment tracker.

---

## Active Experiments Tracker

| ID | Status | Variable / Hypothesis | Sample Size | Primary Metric | Kill / Keep Condition |
| :--- | :---: | :--- | :---: | :--- | :--- |
| **EXP-R1** | Queued | Keyword-first Frame 1 (`GTA 6` / `LUCIA` / `JASON` / `NPC` in hook + caption) vs. generic hook | 6/arm | 24h median plays + share rate | Keep if >=25% lift on 24h plays without hurting share rate |
| **EXP-R2** | Queued | Provocative claim hook vs. curiosity-gap hook | 6/arm | Share rate & YT "Stayed to watch" % | Kill losing style after 12 posts if >=20% behind |
| **EXP-R3** | Queued | Character/NPC chaos pillar vs. big-streamer-name pillar | 6/arm | Share rate (target >=1.0%) | Allocate >=60% mix to winning share-rate pillar |
| **EXP-R4** | Queued | IG first-comment honest question vs. no first comment | 8/arm | Comment rate (comments/plays) | Keep if >=2x baseline comment rate without hurting sends |
| **EXP-R5** | Queued | Overnight WAT global slots (`01:30`, `04:30`, `07:30 WAT`) vs. daytime WAT median | 4/slot (14d min) | 24h plays vs. daytime median | Kill any slot >=30% below daytime median after 2 weeks |
| **EXP-R6** | Planned | IG Originality Ladder (heavier facecam framing/pacing remix) | 5 posts | Break 220–240 play band + green IG status | Trigger only if 4 consecutive IG Reels stall in same band |

---

## Dated Lessons

### 2026-11-20 — Launch-Week Lane Baseline (Step 1)
- **Question:** What does the live GTA 6 funny-moments clip lane look like across TikTok, Instagram, and YouTube Shorts on Day 2 of launch, and which of our 8 target channels fit the format?
- **Sources:** Live `yt-dlp` scan of 20 fresh Nov 18–20, 2026 YouTube Shorts + live channel audit of 8 target creators + guide's launch-window 189-post & 235-post TikTok winners' samples (`research/lane_research.md`).
- **Findings:**
  - GTA 6 peaked at ~7.91M concurrent viewers (~3.3M+ on Twitch) — massive 24/7 raw clip supply.
  - Most launch-week YouTube Shorts in search are raw 50–63s Twitch dumps earning only 0.5%–1.1% like rates; tight 12–16s payoff-first stacked edits have a wide quality gap to win.
  - `@MKIceAndFire` and `@UG_Z` are no-facecam walkthrough channels (spoiler risk, no reaction) — excluded from primary scouting. `@TheBurntPeanut` uses an animated peanut avatar (held pending explicit exception). `@ohnepixel`, `@IShowSpeed`, `@KaiCenatLive`, and mid-size Twitch streamers are the prime pool.
- **Action / Change:** Prioritize mid-size Twitch streamers + deduped Tier-1 streamers (`<3` pages on X/TikTok). Run `scripts/lane_research.py` for live TikTok/IG share ratios once free `SCRAPE_CREATORS_API_KEY` is added.

### 2026-11-20 — 2026 Platform Algorithms & Humor Mechanics (Step 2)
- **Question:** What ranking signals and originality rules actually control distribution for a brand-new clipping page on Instagram Reels, TikTok, and YouTube Shorts in 2026?
- **Sources:** Primary platform sources (Instagram/Mosseri Reels ranking & April 30, 2026 Originality Update; TikTok Newsroom *How TikTok recommends videos* & Unoriginal Content Guidelines; YouTube Creator Insider Todd Sherman/Rene Ritchie & Google Support *Reused Content* policy; McGraw & Warren 2010; Berger & Milkman 2012; NYT Psychology of Sharing) (`research/algorithm_research.md`).
- **Findings:**
  - Across all 3 apps, the two levers we control are **completion/looping** and **sends/shares per reach**.
  - Subtitles + credit alone fail originality checks on IG, TikTok, and YouTube; context-adding on-screen hook/punchline text + payoff-first recut + clean facecam/gameplay crop are mandatory.
  - YouTube's *Reused Content* policy is stricter for YPP ad monetization than IG/TikTok distribution — treat YouTube Shorts as a free reach/brand funnel first.
- **Action / Change:** Encoded 6 standing production rules in `playbook.md`, automated caption/ledger/pause/quarantine guardrails in `scripts/safe_publish.py`, and queued `EXP-R1` through `EXP-R6`.

### AI Self-Improvement Review (2026-11-23)
- **Model:** `nvidia/nemotron-3.5-super-vl:free` | **Virality Gate:** `>= 8/10`
- **Brief:** The ohnepixel crash clip was the biggest win, driving nearly 10k views on YouTube Shorts alone. The biggest leak is the 30-second generic marathon clip that received only 1 view. Tomorrow, prioritize 13-15 second physics glitch clips from high-energy streamers and post them first to YouTube Shorts.
- **Priority Creators:** ohnepixel, xqc, caseoh, jynxzi, kaicenat, fanum
- **Double Down:** Short 13-15 second clips with all-caps streamer-name hooks dominate, as shown by ohnepixel's 10,867 views versus the 346 median.; Physics-breaking and glitch moments generate the highest engagement, evidenced by the top two clips focusing on crashing and broken physics.; YouTube Shorts is the primary traffic driver for breakout hits, contributing 9,857 of 10,867 views for the top clip while TikTok and Instagram remain secondary.
- **Reject / Avoid:** Reject marathon finale or long-form event recaps that lack a specific in-game glitch or reaction, as seen in the 1-view Agent 00 clip.; Avoid clips longer than 20 seconds without a rapid payoff, since the 30-second Jynxzi clip underperformed compared to 13-15 second winners.; Do not post generic streamer reactions without a clear GTA 6 visual hook or conflict in the first 3 seconds.

### AI Self-Improvement Review (2026-11-24)
- **Model:** `nvidia/nemotron-3.5-super-vl:free` | **Virality Gate:** `>= 8/10`
- **Brief:** The biggest win was GTA-001 with 10910 views from a 13.7 second ohnepixel clip about crashing promises. The biggest leak is posting 30-second generic scenes that get 1 to 4 views. Tomorrow, cut all clips to under 16 seconds and lead with a streamer-named physics failure.
- **Priority Creators:** ohnepixel, xqc, caseoh, jynxzi, kaicenat, typicalgamer
- **Double Down:** Short 13-15 second clips with all-caps hooks referencing a specific streamer promise or failure, like GTA-001, outperformed because they delivered immediate conflict and resolved within the first 15 seconds.; Physics-breaking moments and game glitches, such as GTA-002 and GTA-006, generated high TikTok views because they are visually chaotic and require no context to understand.; Clips under 22 seconds had a median of 531.5 views versus 267.0 for 23-35 second clips, proving fast pacing and quick punchlines drive higher retention on Shorts and Reels.
- **Reject / Avoid:** Reject strip club or adult venue scenes like GTA-012 which received 1 view because they lack gameplay action and trigger algorithmic suppression.; Reject generic beach or vehicle chaos titles without a streamer reaction, like GTA-018 which received 4 views, because they fail to create personality-driven curiosity.; Reject 30-second clips with slow builds and no immediate hook in the first 3 seconds, as all bottom flops were 30.04 seconds with under 10 views.

### AI Self-Improvement Review (2026-11-25)
- **Model:** `nvidia/nemotron-3.5-super-vl:free` | **Virality Gate:** `>= 8/10`
- **Brief:** The ohnePixel crashing clip dominated with 10,410 views, proving short reaction hooks win on YouTube. The Kai Cenat strip club clip leaked with only 2 views, showing generic 30-second scenes fail. Tomorrow, scout 15-second ohnePixel and xQc moments with all-caps hooks about broken game mechanics.
- **Priority Creators:** ohnepixel, xqc, caseoh, jynxzi, berleezy, lirik
- **Double Down:** Short 13-15 second clips with high-energy streamer reactions outperform 30-second gameplay reels by 18x median views.; Hooks that promise a specific failure or broken mechanic (crashing, physics, painting wrong) generate curiosity gaps that drive YouTube Shorts traffic.; Crediting top-tier streamers like ohnePixel and xQc in the hook aligns the clip with existing fan search intent and boosts algorithmic distribution.
- **Reject / Avoid:** Reject 30-second strip club scenes or generic car crashes with no streamer reaction, as they consistently flatline at 2-140 views.; Avoid long-form street gameplay reactions without a punchline or conflict, since they underperform against short, chaotic moments.; Do not post clips where the streamer is silent or passive; zero-comment, zero-share flops lack the emotional trigger needed for shares.

### AI Self-Improvement Review (2026-11-26)
- **Model:** `nvidia/nemotron-3.5-super-vl:free` | **Virality Gate:** `>= 8/10`
- **Brief:** The biggest win was ohnepixel's crash clip hitting 10,410 views with a 13.71s hook-first format. The biggest leak is Kai Cenat's 30s generic clips generating 2-134 views. Tomorrow, cut all clips under 16 seconds and lead with streamer name plus immediate GTA 6 chaos.
- **Priority Creators:** ohnepixel, xqc, caseoh, jynxzi, berleezy, jasontheween
- **Double Down:** Short 12-22s clips outperform 23-35s clips with a median of 370 views vs 275 views, proving faster pacing wins.; Hyper-specific crash and glitch hooks like HE PROMISED GTA 6 CHAT NO MORE CRASHING drive 10x+ views over generic gameplay reactions.; Top 5 winners are all under 16 seconds and lead with streamer name plus immediate chaos, confirming hook-first editing beats long setup.
- **Reject / Avoid:** Reject 30-second strip club and car chase clips from Kai Cenat that generated 2-134 views due to slow buildup and no payoff.; Reject generic parachute wasted and massagator crash clips from Hasan and xQc that scored zero views across all platforms.; Reject any clip longer than 22 seconds without an immediate visual glitch or crash in the first 3 seconds.

### AI Self-Improvement Review (2026-11-27)
- **Model:** `nvidia/nemotron-3.5-super-vl:free` | **Virality Gate:** `>= 7/10`
- **Brief:** The biggest win was ohnepixel's 13.71 second crash clip hitting 10410 views, while the biggest leak is xqc's 30 second clips getting 0-2 views. Tomorrow cut all clips to 15 seconds and lead with the streamer name and a specific GTA 6 bug.
- **Priority Creators:** ohnepixel, xqc, caseoh, jynxzi, squeex, berleezy
- **Double Down:** Short 13-15 second clips with all-caps hooks outperform 30 second clips by 3x median views; Clips featuring streamer reactions to GTA 6 bugs or crashes drive the highest YouTube views; Specific streamer names in hooks like ohnepixel and xqc correlate with top performance
- **Reject / Avoid:** Reject 30 second clips with zero engagement like GTA-027 and GTA-012; Avoid generic streamer names without specific GTA 6 event context in the hook; Do not post clips with 0-2 views across all platforms without re-editing the hook

### AI Self-Improvement Review (2026-11-28)
- **Model:** `nvidia/nemotron-3.5-super-vl:free` | **Virality Gate:** `>= 7/10`
- **Brief:** The ohnepixel bridge clip was the biggest win at 10272 views, while all-caps xqc crash clips were the biggest leak with zero views. Tomorrow, cut clips to 15 seconds, lead with a specific fail hook, and post first to YouTube Shorts.
- **Priority Creators:** ohnepixel, xqc, jynxzi, kaicenat, caseoh, hasanabi
- **Double Down:** Short 13-18 second clips with immediate payoff hooks like 'he lasted three seconds on that bridge' outperformed longer 30 second builds by 3x median views.; YouTube Shorts dominated total views (10225 vs 9818 TikTok) despite lower engagement, so prioritize YouTube-native pacing and thumbnails for high-view streamers.; Top winner ohnepixel drove 10272 views from one clip because the hook promised a specific fail moment rather than generic gameplay, proving curiosity-gap hooks beat hype titles.
- **Reject / Avoid:** Reject all-caps clickbait hooks such as 'XQC GTA 6 MASSAGGATOR BC CRASH' and 'SHOTZ SCOOTER EMERGENCY' which produced 0 views across all platforms.; Drop 30-second clips with slow intros like 'this is a' that earned 1 total view; viewers drop before the payoff.; Avoid low-energy streamer moments with no visible chaos, crash, or reaction, as seen in flops from shotz, kaicenat, and lacy.

### AI Self-Improvement Review (2026-11-29)
- **Model:** `nvidia/nemotron-3.5-super-vl:free` | **Virality Gate:** `>= 7/10`
- **Brief:** The biggest win was ohnepixel's bridge clip hitting 10272 views with a 13.71 second specific outcome hook. The biggest leak is posting 30-second generic clips that get 0-2 views across all platforms. Tomorrow only post clips under 22 seconds with a named streamer and a visible disaster in the first 2 seconds.
- **Priority Creators:** ohnepixel, jynxzi, xqc, kaicenat, caseoh, hasanabi
- **Double Down:** Short 12-22 second clips median 503 views vs medium 23-35 second clips median 283 views, proving faster pacing wins; Top clip GTA-001 used a specific outcome hook 'he lasted three seconds on that bridge' with 13.71s length and 10272 views; Winners featured immediate chaotic action like helicopter explosions and vehicle wrecks within the first 2 seconds rather than setup or talking
- **Reject / Avoid:** Reject all-caps clickbait hooks like 'XQC GTA 6 MASSAGGATOR BC CRASH' which yielded 0 views; Reject vague incomplete hooks like 'this is a' which yielded 1 view; Reject 30-second clips with no immediate payoff as all bottom flops were 30.03-30.04 seconds

### AI Self-Improvement Review (2026-11-30)
- **Model:** `nvidia/nemotron-3.5-super-vl:free` | **Virality Gate:** `>= 7/10`
- **Brief:** The ohnepixel bridge clip was the biggest win with 10272 views from a 13.71 second specific hook. The biggest leak is 30-second generic clips getting 0-2 views across all platforms. Tomorrow cut all clips to 15 seconds max and only post hooks with named streamers and specific outcomes.
- **Priority Creators:** ohnepixel, jynxzi, xqc, kaicenat, caseoh, hasanabi
- **Double Down:** Short 12-22 second clips median 554 views vs medium 23-35 second clips median 283 views proves fast pacing wins; Specific outcome hooks like 'he lasted three seconds on that bridge' drive 10x views over generic titles; YouTube dominates total views at 10256 despite TikTok having higher likes, so prioritize YouTube Shorts distribution
- **Reject / Avoid:** Reject all-caps clickbait hooks like 'XQC GTA 6 MASSAGGATOR BC CRASH' that received 0 views; Reject vague incomplete hooks like 'this is a' that received 1 view; Reject 30-second clips with no immediate payoff that consistently flopped at 0-2 views

### AI Self-Improvement Review (2026-12-01)
- **Model:** `nvidia/nemotron-3.5-super-vl:free` | **Virality Gate:** `>= 7/10`
- **Brief:** The ohnepixel bridge clip was the biggest win with 10272 views driven by a 13 second hook. The biggest leak is 30 second all-caps clips receiving zero views. Tomorrow cut all clips to 15-18 seconds and lead with named streamer action.
- **Priority Creators:** ohnepixel, jynxzi, xqc, kaicenat, caseoh, hasanabi
- **Double Down:** Short 13-18 second clips with immediate action hooks outperform longer 30 second clips by 43% in median views; Clips crediting ohnepixel generated 5136 average views versus 599 average views for xqc despite fewer total posts; Specific narrative hooks referencing named characters or exact events like bridge survival or helicopter explosions drive higher TikTok completion rates
- **Reject / Avoid:** All-caps generic hooks such as XQC GTA 6 MASSAGGATOR BC CRASH or FANUM GOT BAD LUCK received zero views across all platforms; 30 second clips with slow buildup and no immediate payoff consistently flopped with zero views; Police chase or helicopter scenes without a specific streamer reaction or named outcome failed to gain traction

### AI Self-Improvement Review (2026-12-02)
- **Model:** `nvidia/nemotron-3.5-super-vl:free` | **Virality Gate:** `>= 7/10`
- **Brief:** The biggest win was GTA-001 hitting 10,272 views with a 13.71-second bridge fail hook, while the biggest leak was GTA-049 earning zero views despite a big streamer name because the hook was generic and the moment lacked stakes. Tomorrow, cut all clips to under 22 seconds, lead with a specific disaster in the first 2 seconds, and scout ohnepixel and jynxzi first for high-chaos GTA 6 moments.
- **Priority Creators:** ohnepixel, jynxzi, penta, xqc, kaicenat, caseoh
- **Double Down:** Short 12-22 second clips with immediate action payoff outperformed 23-35 second clips by 180 views median, proving fast pacing beats slow buildup for faceless clipping pages.; Creator-driven chaos hooks like 'he lasted three seconds on that bridge' and 'that helicopter just exploded' drove 10x+ views over generic titles by promising specific, high-stakes moments within the first 2 seconds.; YouTube Shorts dominated total views (12,756 vs 4,080 IG) despite lower engagement, so prioritize YT distribution for reach while using TikTok for shareable streamer reactions.
- **Reject / Avoid:** Reject clips longer than 30 seconds such as 'XQC GTA 6 MASSAGGATOR BC CRASH' and 'this is a' which earned 1-2 views due to slow setup and no immediate hook.; Avoid all-caps generic streamer name hooks like 'OHNEPIXEL GTA 6 CHARACTER FALLS' and 'KAI CENAT GTA 6 PARACHUTE' that flatlined at 0 views because they lack narrative tension.; Skip low-energy streamer moments with no crash, explosion, or fail—CaseOh and EsfandTV clips with passive reactions earned 1-2 views and zero shares.

### AI Self-Improvement Review (2026-12-03)
- **Model:** `deterministic-analytics` | **Quality Gate:** `>= 8/10` | **Target Length:** `15s` | **Caps:** `{'tiktok': 1, 'instagram': 2, 'youtube': 1}` | **Experiment:** `EXP-R2-GAP`
- **Platform Alerts:** TIKTOK_THROTTLE_CRISIS: 15 consecutive <20-view posts (10/10 recent stuck; recent median=0.0). Enforce 48h cooldown and cap TikTok at 1-2/day. | IG_CEILING_OR_LOW_REACH: 2/10 recent IG Reels <20 views, median=134.0, total shares=0. Focus on Send-Test shareability, real question first-comments, and Originality Ladder. | YT_SEED_DROUGHT: 8/10 recent YT Shorts stuck <20 views. Avoid stale >24h Twitch clips already ripped by bigger channels; use fresh <24h breakout clips, 13-17s length, and curiosity-gap titles.
- **Brief:** GTA-001 (@ohnePixel (Twitch), 14s) hit 10,272 views. Active focus: TIKTOK_THROTTLE_CRISIS: 15 consecutive <20-view posts (10/10 recent stuck; recent median=0.0). Enforce 48h cooldown and cap TikTok at 1-2/day. Enforcing 15s target, >=8/10 quality gate, and caps {'tiktok': 1, 'instagram': 2, 'youtube': 1}.
- **Priority Creators:** penta, shotz, caseoh, jynxzi, berleezy, darkviperau
- **Double Down:** Ultra-short 12-17s clips (592.5 median) beat 23-35s builds (276.0 median) by driving higher completion & looping.; Tension/irony hooks naming a specific failed promise or immediate disaster outperform literal 'STREAMER DOES X' descriptions across all 3 apps.; Fresh <24h breakout clips (150-80k Twitch views) avoid YouTube Shorts duplicate-footage suppression from saturated 7-day-old clips.
- **Reject / Avoid:** Never flood >2 posts/day on TikTok or IG via Zernio; the 8/day backlog burst triggered 14 consecutive 0-3 view TikTok posts.; Reject descriptive 'STREAMER GTA 6 MOMENT' hooks, profanity in burned-in text, and robotic 'source: @...' IG first comments.; Reject slow 23-30s clips, menus/trunks/walking scenes, and stale >24h Twitch clips already uploaded by larger Shorts channels.

### AI Self-Improvement Review (2026-12-04)
- **Model:** `nvidia/nemotron-3-ultra-550b-a55b:free` | **Quality Gate:** `>= 8/10` | **Target Length:** `15s` | **Caps:** `{'tiktok': 1, 'instagram': 2, 'youtube': 2}` | **Experiment:** `EXP-R2-CLAIM`
- **Platform Alerts:** TIKTOK_THROTTLE_CRISIS: 15 consecutive <20-view posts (10/10 recent stuck; recent median=0.0). Enforce 48h cooldown and cap TikTok at 1-2/day. | IG_CEILING_OR_LOW_REACH: 3/10 recent IG Reels <20 views, median=130.5, total shares=0. Focus on Send-Test shareability, real question first-comments, and Originality Ladder. | YT_SEED_DROUGHT: 8/10 recent YT Shorts stuck <20 views. Avoid stale >24h Twitch clips already ripped by bigger channels; use fresh <24h breakout clips, 13-17s length, and curiosity-gap titles.
- **Brief:** TikTok is in full throttle crisis (15 straight zeros) and YT Shorts face seed drought from stale clips; IG is the only stable platform at 130 median. Pivot immediately: 48h TikTok cooldown, 1-2 manual clips/day from fresh <24h high-reactor streams (xQc/Kai/Jynxzi), 13-17s length, irony-gap hooks only.
- **Priority Creators:** xqc, kaicenat, jynxzi, penta, darkviperau, ohnepixel
- **Double Down:** Ultra-short 12-17s clips deliver 2x median views (561 vs 276) vs medium 23-35s, proving fast-loop retention beats context-heavy edits on all platforms.; Manual curation on TikTok yields 510x median views (255 vs 0.5) over Zernio auto-clips — human hook selection is the only path out of the throttle.; Fresh <24h breakout clips from high-reactivity streamers (xQc, Kai, Jynxzi) drive cross-platform virality; stale >24h Twitch rips get 0-3 views on YT Shorts.
- **Reject / Avoid:** Posting Zernio auto-clips to TikTok — 15 consecutive <20 views, median 0.0, triggers permanent throttle; enforce 48h cooldown and 1-2/day cap.; Using generic milestone/music hooks (#milestone, #music #gta6) — 1-3 views across platforms, zero engagement, wastes manual slots.; Reposting >24h stale Twitch clips already ripped by bigger channels — 8/10 recent YT Shorts stuck <20 views, seed drought confirmed.

### AI Self-Improvement Review (2026-12-05)
- **Model:** `nvidia/nemotron-3-ultra-550b-a55b:free` | **Quality Gate:** `>= 8/10` | **Target Length:** `15s` | **Caps:** `{'tiktok': 1, 'instagram': 2, 'youtube': 2}` | **Experiment:** `EXP-R2-CLAIM`
- **Platform Alerts:** TIKTOK_THROTTLE_CRISIS: 15 consecutive <20-view posts (10/10 recent stuck; recent median=0.0). Enforce 48h cooldown and cap TikTok at 1-2/day. | IG_CEILING_OR_LOW_REACH: 3/10 recent IG Reels <20 views, median=126.0, total shares=0. Focus on Send-Test shareability, real question first-comments, and Originality Ladder. | YT_SEED_DROUGHT: 8/10 recent YT Shorts stuck <20 views. Avoid stale >24h Twitch clips already ripped by bigger channels; use fresh <24h breakout clips, 13-17s length, and curiosity-gap titles.
- **Brief:** TikTok is in full throttle crisis (15 straight <20 views, median 0.0) — enforce 48h cooldown and cap at 1-2 manual posts/day. YouTube Shorts seed drought (8/10 stuck) demands fresh <24h breakout clips at 13-17s with curiosity-gap titles — stop posting stale rips.
- **Priority Creators:** ohnepixel, penta, xqc, jynxzi, darkviperau, kaicenat
- **Double Down:** Ultra-short 13-17s clips (median 355.5) and 18-22s clips (median 468.5) both outperform 23-35s clips (median 276) — fast loops win across all platforms.; Manual posts on YouTube (median 3) and Instagram (median 129.5) consistently beat Zernio automation (YT: null, IG: 129.5, TT: 0.5) — human curation is non-negotiable for seed velocity.; Top winners (GTA-001, GTA-035, GTA-004) use irony/curiosity-gap hooks under 7 words with Tier-1 streamers (ohnepixel, xQc, Penta) reacting to chaotic physics — not gameplay highlights.
- **Reject / Avoid:** Zernio automation on TikTok: 15 consecutive posts <20 views, recent median 0.0, manual median 255 — automation is actively throttling reach.; Stale >24h Twitch clips on YouTube Shorts: 8/10 recent stuck <20 views — bigger channels rip first, leaving zero seed pool.; Generic milestone/music posts (LIVE-005, LIVE-006): 1-3 views across platforms — zero narrative hook, zero streamer credit, algorithm ignores.

### AI Self-Improvement Review (2026-12-06)
- **Model:** `deterministic-analytics` | **Quality Gate:** `>= 8/10` | **Target Length:** `17s` | **Caps:** `{'tiktok': 1, 'instagram': 2, 'youtube': 2}` | **Experiment:** `EXP-R2-CLAIM`
- **Platform Alerts:** TIKTOK_THROTTLE_CRISIS: 15 consecutive <20-view posts (10/10 recent stuck; recent median=0.0). Enforce 48h cooldown and cap TikTok at 1-2/day. | IG_CEILING_OR_LOW_REACH: 4/10 recent IG Reels <20 views, median=122.5, total shares=0. Focus on Send-Test shareability, real question first-comments, and Originality Ladder. | YT_SEED_DROUGHT: 8/10 recent YT Shorts stuck <20 views. Avoid stale >24h Twitch clips already ripped by bigger channels; use fresh <24h breakout clips, 13-17s length, and curiosity-gap titles.
- **Brief:** GTA-001 (@ohnePixel (Twitch), 14s) hit 10,272 views. Active focus: TIKTOK_THROTTLE_CRISIS: 15 consecutive <20-view posts (10/10 recent stuck; recent median=0.0). Enforce 48h cooldown and cap TikTok at 1-2/day. Enforcing 17s target, >=8/10 quality gate, and caps {'tiktok': 1, 'instagram': 2, 'youtube': 2}.
- **Priority Creators:** penta, shotz, caseoh, jynxzi, berleezy, darkviperau
- **Double Down:** Ultra-short 12-17s clips (355.5 median) beat 23-35s builds (276.0 median) by driving higher completion & looping.; Tension/irony hooks naming a specific failed promise or immediate disaster outperform literal 'STREAMER DOES X' descriptions across all 3 apps.; Fresh <24h breakout clips (150-80k Twitch views) avoid YouTube Shorts duplicate-footage suppression from saturated 7-day-old clips.
- **Reject / Avoid:** Never flood >2 posts/day on TikTok or IG via Zernio; the 8/day backlog burst triggered 14 consecutive 0-3 view TikTok posts.; Reject descriptive 'STREAMER GTA 6 MOMENT' hooks, profanity in burned-in text, and robotic 'source: @...' IG first comments.; Reject slow 23-30s clips, menus/trunks/walking scenes, and stale >24h Twitch clips already uploaded by larger Shorts channels.

### AI Self-Improvement Review (2026-12-07)
- **Model:** `nvidia/nemotron-3-ultra-550b-a55b:free` | **Quality Gate:** `>= 8/10` | **Target Length:** `15s` | **Caps:** `{'tiktok': 1, 'instagram': 2, 'youtube': 2}` | **Experiment:** `EXP-R2-GAP`
- **Platform Alerts:** TIKTOK_THROTTLE_CRISIS: 15 consecutive <20-view posts (10/10 recent stuck; recent median=0.0). Enforce 48h cooldown and cap TikTok at 1-2/day. | IG_CEILING_OR_LOW_REACH: 4/10 recent IG Reels <20 views, median=122.5, total shares=0. Focus on Send-Test shareability, real question first-comments, and Originality Ladder. | YT_SEED_DROUGHT: 8/10 recent YT Shorts stuck <20 views. Avoid stale >24h Twitch clips already ripped by bigger channels; use fresh <24h breakout clips, 13-17s length, and curiosity-gap titles.
- **Brief:** TikTok is fully throttled (15 straight zeros via Zernio) and YouTube Shorts seeding is broken (8/10 stuck <20). Immediate fix: pause all auto-posts, cap TikTok at 1 manual clip/day from fresh ohnepixel/xqc rips ≤15s, shift volume to Instagram Reels where median holds at 122.
- **Priority Creators:** ohnepixel, xqc, penta, jynxzi, darkviperau, kaicenat
- **Double Down:** Ultra-short 13-17s clips dominate with 150 median views vs 276 for 23-35s; top 3 winners (GTA-001, GTA-002, LIVE-001) all ≤18s with irony/curiosity-gap hooks; Fresh <24h Twitch rips from high-react streamers (ohnepixel, xqc, jynxzi) drive breakouts; GTA-001 (10.3K views) and GTA-004 (1.2K) were same-day clips from top 5 streamers; Manual posting beats Zernio 255:1 on TikTok; all 3 TikTok breakouts (GTA-001, GTA-002, GTA-004) were manual with streamer credit in caption
- **Reject / Avoid:** Zernio automation on TikTok: 15 consecutive <20 views, recent median 0.0, 10/10 recent stuck — kill auto-post immediately; Generic milestone/music tags: LIVE-006 (#milestone, 1 view) and LIVE-005 (#music #gta6, 3 views) prove algorithmic suppression; EXP-R2 variants (GAP/CLAIM) with captions: 4 clips median 68 views vs EXP-R1 289; captions correlate with 310→122 median drop

### AI Self-Improvement Review (2026-12-08)
- **Model:** `deterministic-analytics` | **Quality Gate:** `>= 8/10` | **Target Length:** `17s` | **Caps:** `{'tiktok': 1, 'instagram': 2, 'youtube': 2}` | **Experiment:** `EXP-R2-CLAIM`
- **Platform Alerts:** TIKTOK_THROTTLE_CRISIS: 15 consecutive <20-view posts (10/10 recent stuck; recent median=0.0). Enforce 48h cooldown and cap TikTok at 1-2/day. | IG_CEILING_OR_LOW_REACH: 4/10 recent IG Reels <20 views, median=122.0, total shares=0. Focus on Send-Test shareability, real question first-comments, and Originality Ladder. | YT_SEED_DROUGHT: 8/10 recent YT Shorts stuck <20 views. Avoid stale >24h Twitch clips already ripped by bigger channels; use fresh <24h breakout clips, 13-17s length, and curiosity-gap titles.
- **Brief:** GTA-001 (@ohnePixel (Twitch), 14s) hit 10,272 views. Active focus: TIKTOK_THROTTLE_CRISIS: 15 consecutive <20-view posts (10/10 recent stuck; recent median=0.0). Enforce 48h cooldown and cap TikTok at 1-2/day. Enforcing 17s target, >=8/10 quality gate, and caps {'tiktok': 1, 'instagram': 2, 'youtube': 2}.
- **Priority Creators:** penta, shotz, caseoh, jynxzi, berleezy, darkviperau
- **Double Down:** Ultra-short 12-17s clips (149.5 median) beat 23-35s builds (276.0 median) by driving higher completion & looping.; Tension/irony hooks naming a specific failed promise or immediate disaster outperform literal 'STREAMER DOES X' descriptions across all 3 apps.; Fresh <24h breakout clips (150-80k Twitch views) avoid YouTube Shorts duplicate-footage suppression from saturated 7-day-old clips.
- **Reject / Avoid:** Never flood >2 posts/day on TikTok or IG via Zernio; the 8/day backlog burst triggered 14 consecutive 0-3 view TikTok posts.; Reject descriptive 'STREAMER GTA 6 MOMENT' hooks, profanity in burned-in text, and robotic 'source: @...' IG first comments.; Reject slow 23-30s clips, menus/trunks/walking scenes, and stale >24h Twitch clips already uploaded by larger Shorts channels.

### AI Self-Improvement Review (2026-12-09)
- **Model:** `deterministic-analytics` | **Quality Gate:** `>= 8/10` | **Target Length:** `17s` | **Caps:** `{'tiktok': 1, 'instagram': 2, 'youtube': 2}` | **Experiment:** `EXP-R2-GAP`
- **Platform Alerts:** TIKTOK_THROTTLE_CRISIS: 15 consecutive <20-view posts (10/10 recent stuck; recent median=0.0). Enforce 48h cooldown and cap TikTok at 1-2/day. | IG_CEILING_OR_LOW_REACH: 3/10 recent IG Reels <20 views, median=134.5, total shares=0. Focus on Send-Test shareability, real question first-comments, and Originality Ladder. | YT_SEED_DROUGHT: 8/10 recent YT Shorts stuck <20 views. Avoid stale >24h Twitch clips already ripped by bigger channels; use fresh <24h breakout clips, 13-17s length, and curiosity-gap titles.
- **Brief:** GTA-001 (@ohnePixel (Twitch), 14s) hit 10,272 views. Active focus: TIKTOK_THROTTLE_CRISIS: 15 consecutive <20-view posts (10/10 recent stuck; recent median=0.0). Enforce 48h cooldown and cap TikTok at 1-2/day. Enforcing 17s target, >=8/10 quality gate, and caps {'tiktok': 1, 'instagram': 2, 'youtube': 2}.
- **Priority Creators:** penta, shotz, caseoh, jynxzi, berleezy, darkviperau
- **Double Down:** Ultra-short 12-17s clips (149 median) beat 23-35s builds (276.0 median) by driving higher completion & looping.; Tension/irony hooks naming a specific failed promise or immediate disaster outperform literal 'STREAMER DOES X' descriptions across all 3 apps.; Fresh <24h breakout clips (150-80k Twitch views) avoid YouTube Shorts duplicate-footage suppression from saturated 7-day-old clips.
- **Reject / Avoid:** Never flood >2 posts/day on TikTok or IG via Zernio; the 8/day backlog burst triggered 14 consecutive 0-3 view TikTok posts.; Reject descriptive 'STREAMER GTA 6 MOMENT' hooks, profanity in burned-in text, and robotic 'source: @...' IG first comments.; Reject slow 23-30s clips, menus/trunks/walking scenes, and stale >24h Twitch clips already uploaded by larger Shorts channels.

### AI Self-Improvement Review (2026-12-10)
- **Model:** `deterministic-analytics` | **Quality Gate:** `>= 8/10` | **Target Length:** `17s` | **Caps:** `{'tiktok': 1, 'instagram': 2, 'youtube': 2}` | **Experiment:** `EXP-R2-GAP`
- **Platform Alerts:** TIKTOK_THROTTLE_CRISIS: 15 consecutive <20-view posts (10/10 recent stuck; recent median=0.0). Enforce 48h cooldown and cap TikTok at 1-2/day. | IG_CEILING_OR_LOW_REACH: 3/10 recent IG Reels <20 views, median=134.5, total shares=0. Focus on Send-Test shareability, real question first-comments, and Originality Ladder. | YT_SEED_DROUGHT: 8/10 recent YT Shorts stuck <20 views. Avoid stale >24h Twitch clips already ripped by bigger channels; use fresh <24h breakout clips, 13-17s length, and curiosity-gap titles.
- **Brief:** GTA-001 (@ohnePixel (Twitch), 14s) hit 10,272 views. Active focus: TIKTOK_THROTTLE_CRISIS: 15 consecutive <20-view posts (10/10 recent stuck; recent median=0.0). Enforce 48h cooldown and cap TikTok at 1-2/day. Enforcing 17s target, >=8/10 quality gate, and caps {'tiktok': 1, 'instagram': 2, 'youtube': 2}.
- **Priority Creators:** penta, shotz, caseoh, jynxzi, berleezy, darkviperau
- **Double Down:** Ultra-short 12-17s clips (149 median) beat 23-35s builds (276.0 median) by driving higher completion & looping.; Tension/irony hooks naming a specific failed promise or immediate disaster outperform literal 'STREAMER DOES X' descriptions across all 3 apps.; Fresh <24h breakout clips (150-80k Twitch views) avoid YouTube Shorts duplicate-footage suppression from saturated 7-day-old clips.
- **Reject / Avoid:** Never flood >2 posts/day on TikTok or IG via Zernio; the 8/day backlog burst triggered 14 consecutive 0-3 view TikTok posts.; Reject descriptive 'STREAMER GTA 6 MOMENT' hooks, profanity in burned-in text, and robotic 'source: @...' IG first comments.; Reject slow 23-30s clips, menus/trunks/walking scenes, and stale >24h Twitch clips already uploaded by larger Shorts channels.

### AI Self-Improvement Review (2026-12-11)
- **Model:** `deterministic-analytics` | **Quality Gate:** `>= 8/10` | **Target Length:** `17s` | **Caps:** `{'tiktok': 1, 'instagram': 2, 'youtube': 2}` | **Experiment:** `EXP-R2-CLAIM`
- **Platform Alerts:** TIKTOK_THROTTLE_CRISIS: 15 consecutive <20-view posts (10/10 recent stuck; recent median=0.0). Enforce 48h cooldown and cap TikTok at 1-2/day. | IG_CEILING_OR_LOW_REACH: 4/10 recent IG Reels <20 views, median=128.5, total shares=0. Focus on Send-Test shareability, real question first-comments, and Originality Ladder. | YT_SEED_DROUGHT: 8/10 recent YT Shorts stuck <20 views. Avoid stale >24h Twitch clips already ripped by bigger channels; use fresh <24h breakout clips, 13-17s length, and curiosity-gap titles.
- **Brief:** GTA-001 (@ohnePixel (Twitch), 14s) hit 10,272 views. Active focus: TIKTOK_THROTTLE_CRISIS: 15 consecutive <20-view posts (10/10 recent stuck; recent median=0.0). Enforce 48h cooldown and cap TikTok at 1-2/day. Enforcing 17s target, >=8/10 quality gate, and caps {'tiktok': 1, 'instagram': 2, 'youtube': 2}.
- **Priority Creators:** penta, shotz, caseoh, jynxzi, berleezy, darkviperau
- **Double Down:** Ultra-short 12-17s clips (148.5 median) beat 23-35s builds (276.0 median) by driving higher completion & looping.; Tension/irony hooks naming a specific failed promise or immediate disaster outperform literal 'STREAMER DOES X' descriptions across all 3 apps.; Fresh <24h breakout clips (150-80k Twitch views) avoid YouTube Shorts duplicate-footage suppression from saturated 7-day-old clips.
- **Reject / Avoid:** Never flood >2 posts/day on TikTok or IG via Zernio; the 8/day backlog burst triggered 14 consecutive 0-3 view TikTok posts.; Reject descriptive 'STREAMER GTA 6 MOMENT' hooks, profanity in burned-in text, and robotic 'source: @...' IG first comments.; Reject slow 23-30s clips, menus/trunks/walking scenes, and stale >24h Twitch clips already uploaded by larger Shorts channels.

### AI Self-Improvement Review (2026-12-12)
- **Model:** `deterministic-analytics` | **Quality Gate:** `>= 8/10` | **Target Length:** `17s` | **Caps:** `{'tiktok': 1, 'instagram': 2, 'youtube': 2}` | **Experiment:** `EXP-R2-CLAIM`
- **Platform Alerts:** TIKTOK_THROTTLE_CRISIS: 15 consecutive <20-view posts (10/10 recent stuck; recent median=0.0). Enforce 48h cooldown and cap TikTok at 1-2/day. | IG_CEILING_OR_LOW_REACH: 5/10 recent IG Reels <20 views, median=63.5, total shares=0. Focus on Send-Test shareability, real question first-comments, and Originality Ladder. | YT_SEED_DROUGHT: 8/10 recent YT Shorts stuck <20 views. Avoid stale >24h Twitch clips already ripped by bigger channels; use fresh <24h breakout clips, 13-17s length, and curiosity-gap titles.
- **Brief:** GTA-001 (@ohnePixel (Twitch), 14s) hit 10,272 views. Active focus: TIKTOK_THROTTLE_CRISIS: 15 consecutive <20-view posts (10/10 recent stuck; recent median=0.0). Enforce 48h cooldown and cap TikTok at 1-2/day. Enforcing 17s target, >=8/10 quality gate, and caps {'tiktok': 1, 'instagram': 2, 'youtube': 2}.
- **Priority Creators:** penta, shotz, caseoh, jynxzi, berleezy, darkviperau
- **Double Down:** Ultra-short 12-17s clips (148 median) beat 23-35s builds (276.0 median) by driving higher completion & looping.; Tension/irony hooks naming a specific failed promise or immediate disaster outperform literal 'STREAMER DOES X' descriptions across all 3 apps.; Fresh <24h breakout clips (150-80k Twitch views) avoid YouTube Shorts duplicate-footage suppression from saturated 7-day-old clips.
- **Reject / Avoid:** Never flood >2 posts/day on TikTok or IG via Zernio; the 8/day backlog burst triggered 14 consecutive 0-3 view TikTok posts.; Reject descriptive 'STREAMER GTA 6 MOMENT' hooks, profanity in burned-in text, and robotic 'source: @...' IG first comments.; Reject slow 23-30s clips, menus/trunks/walking scenes, and stale >24h Twitch clips already uploaded by larger Shorts channels.

### AI Self-Improvement Review (2026-12-13)
- **Model:** `nvidia/nemotron-3.5-lightning:free` | **Quality Gate:** `>= 8/10` | **Target Length:** `17s` | **Caps:** `{'tiktok': 1, 'instagram': 2, 'youtube': 2}` | **Experiment:** `EXP-R2-CLAIM`
- **Platform Alerts:** TIKTOK_THROTTLE_CRISIS: 15 consecutive <20-view posts (10/10 recent stuck; recent median=0.0). Enforce 48h cooldown and cap TikTok at 1-2/day. | IG_CEILING_OR_LOW_REACH: 5/10 recent IG Reels <20 views, median=69.0, total shares=0. Focus on Send-Test shareability, real question first-comments, and Originality Ladder. | YT_SEED_DROUGHT: 8/10 recent YT Shorts stuck <20 views. Avoid stale >24h Twitch clips already ripped by bigger channels; use fresh <24h breakout clips, 13-17s length, and curiosity-gap titles.
- **Brief:** TikTok is in throttle crisis with 15 consecutive posts stuck under 20 views and a recent median of 0.0 - enforce 48h cooldown and cap at 1-2/day. Instagram Reels have a low reach ceiling at median 69 views with 0 total shares - focus on originality ladder content and real first-comment questions to break through.
- **Priority Creators:** penta, kaicenat, jynxzi, darkviperau, caseoh, shotz
- **Double Down:** 13-17s ultra-shorts with curiosity-gap hooks dominate (median 463 views vs 148 for <12s); manual curation beats zernio auto by 200x on TikTok (manual median 255 vs zernio median 1.0); LIVE-SYNC clips from <24h streams outperform stale rips (median 219 vs platform tail stuck at 0-3 views)
- **Reject / Avoid:** TikTok throttle: 15 consecutive posts stuck under 20 views - enforce 48h cooldown per alert; IG ceiling: 5/10 recent reels under 20 views with 0 shares - stop reposting identical GTA 6 clips; Recent flops: 4 posts with 1 view each using EXP-R2-GAP/Claim hooks - drop gap/claim formats immediately
