#!/usr/bin/env python3
"""
Closed-Loop Self-Improving AI Performance Optimizer (ai_optimizer.py)

100% FREE ($0/mo) via OpenRouter free models (nvidia/nemotron-3-ultra-550b-a55b:free,
google/gemma-4-26b-a4b-it:free, nvidia/nemotron-3.5-lightning:free, nvidia/nemotron-3.5-super-vl:free)
with rich data-driven deterministic fallback.

Every day (and on every 6h sync), this script:
  1. Reads scoreboard.csv across YouTube Shorts, TikTok, and Instagram Reels.
  2. Computes TRUE closed-loop diagnostics:
       - Per-platform RECENT 10-post health (median, <20-view stuck count, tail streak, breakout rate)
       - Posting method comparison (manual vs Zernio auto-posting)
       - Granular duration buckets (12-17s vs 18-22s vs 23-35s)
       - Captions ON vs OFF performance
       - Active A/B experiment arm tracking & automatic arm rotation
       - Recent streamer median & breakout rate (not skewed by 1 old outlier)
       - Platform crisis detection (TikTok 0-view throttle, IG ceiling band, YT seed drought)
  3. Synthesizes executable strategy knobs into data/strategy.json (actually obeyed by
     daily_cloud_pipeline.py, stream_clipper_engine.py, and safe_publish.py):
       - min_virality_score (7 or 8 — no artificial cap at 7!)
       - recommended_target_sec (14-19s)
       - daily_cap_by_platform (auto-throttles to 1-2/day during recovery)
       - winning_hook_examples & banned_hook_patterns (few-shot injected into copywriter!)
       - active_experiment_arm (rotates EXP-R2-GAP / EXP-R2-CLAIM)
       - platform_alerts & daily_brief
  4. Updates learning.md with concise, non-repetitive daily insights.

Security: reads OPENROUTER_API_KEY strictly from env vars / local .env and NEVER prints keys.
"""

from __future__ import annotations

import csv
import json
import os
import re
import statistics
import urllib.request
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

ROOT_DIR = Path(__file__).resolve().parent.parent
SCOREBOARD_PATH = ROOT_DIR / "scoreboard.csv"
STRATEGY_PATH = ROOT_DIR / "data" / "strategy.json"
LEARNING_PATH = ROOT_DIR / "learning.md"
WAT = timezone(timedelta(hours=1))


def load_local_dotenv() -> None:
    env_path = ROOT_DIR / ".env"
    if not env_path.exists():
        return
    for line in env_path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        k, v = line.split("=", 1)
        os.environ.setdefault(k.strip(), v.strip().strip('"').strip("'"))


def to_int(val: str | None) -> int | None:
    if val is None or str(val).strip() == "":
        return None
    try:
        return int(float(str(val).replace(",", "").strip()))
    except ValueError:
        return None


def to_float(val: str | None) -> float:
    if val is None or str(val).strip() == "":
        return 0.0
    try:
        return float(str(val).strip())
    except ValueError:
        return 0.0


def clean_streamer_handle(credit: str) -> str:
    raw = (credit or "").split("(")[0].strip().lstrip("@").strip()
    return raw.lower()


def _effective_sort_ts(row: dict[str, str]) -> str:
    notes = row.get("notes") or ""
    m_z = re.search(r"scheduled_zernio\((\d{4}-\d{2}-\d{2})\s+(\d{2}:\d{2})\s*WAT\)", notes)
    if m_z:
        return f"{m_z.group(1)}T{m_z.group(2)}"
    d = (row.get("date") or "").strip()
    t = (row.get("time") or "").replace("WAT", "").strip() or "00:00"
    return f"{d}T{t}"


def compute_scorecard_summary(scoreboard_path: Path = SCOREBOARD_PATH) -> dict[str, Any]:
    rows: list[dict[str, str]] = []
    if scoreboard_path.exists():
        with scoreboard_path.open("r", encoding="utf-8", newline="") as f:
            rows = list(csv.DictReader(f))

    by_clip: dict[str, dict[str, Any]] = {}
    by_streamer: dict[str, list[int]] = {}
    by_platform: dict[str, dict[str, int]] = {
        p: {"views": 0, "likes": 0, "shares": 0, "comments": 0, "followers": 0, "live_posts": 0}
        for p in ("youtube", "tiktok", "instagram")
    }
    plat_live_rows: dict[str, list[dict[str, Any]]] = {p: [] for p in ("youtube", "tiktok", "instagram")}
    method_views: dict[str, dict[str, list[int]]] = {
        p: {"manual": [], "zernio": []} for p in ("youtube", "tiktok", "instagram")
    }
    captions_views: dict[str, list[int]] = {"yes": [], "no": []}
    exp_views: dict[str, list[int]] = {}
    ultra_short_views: list[int] = []  # <= 17.5s
    short_views: list[int] = []        # 17.5 - 22.5s
    medium_views: list[int] = []       # > 22.5s

    for r in rows:
        pid = (r.get("post_id") or "").strip()
        plat = (r.get("platform") or "").strip().lower()
        v72 = to_int(r.get("views_72h"))
        v24 = to_int(r.get("views_24h"))
        v12 = to_int(r.get("views_12h"))
        views_opt = v72 if v72 is not None else (v24 if v24 is not None else v12)
        views = views_opt or 0
        likes = to_int(r.get("likes")) or 0
        shares = to_int(r.get("reposts_or_shares")) or 0
        comments = to_int(r.get("replies_or_comments")) or 0
        followers = to_int(r.get("followers_at_read")) or 0
        length_sec = to_float(r.get("length_sec"))
        notes = r.get("notes") or ""
        has_url = "http" in notes
        is_live = has_url or (views_opt is not None)
        method = "zernio" if "scheduled_zernio" in notes else "manual"
        sort_ts = _effective_sort_ts(r)

        if plat in by_platform:
            bp = by_platform[plat]
            bp["views"] += views
            bp["likes"] += likes
            bp["shares"] += shares
            bp["comments"] += comments
            bp["followers"] = max(bp["followers"], followers)
            if is_live:
                bp["live_posts"] += 1
                if views_opt is not None:
                    plat_live_rows[plat].append({
                        "post_id": pid,
                        "sort_ts": sort_ts,
                        "views": views_opt,
                        "likes": likes,
                        "shares": shares,
                        "length_sec": length_sec,
                        "method": method,
                        "hook": (r.get("hook") or "").strip(),
                        "credit": (r.get("credit") or "").strip(),
                    })
                    method_views[plat][method].append(views_opt)

        if pid not in by_clip:
            by_clip[pid] = {
                "post_id": pid,
                "date": r.get("date", ""),
                "sort_ts": sort_ts,
                "credit": r.get("credit", ""),
                "streamer": clean_streamer_handle(r.get("credit", "")),
                "hook": r.get("hook", ""),
                "length_sec": length_sec,
                "test_name": (r.get("test_name") or "").strip(),
                "has_captions": "captions=yes" in notes,
                "captions_known": ("captions=yes" in notes) or ("captions=no" in notes),
                "total_views": 0,
                "yt_views": 0,
                "tt_views": 0,
                "ig_views": 0,
                "total_likes": 0,
                "total_shares": 0,
                "is_live": False,
            }
        c = by_clip[pid]
        c["total_views"] += views
        c["total_likes"] += likes
        c["total_shares"] += shares
        if plat == "youtube":
            c["yt_views"] = views
        elif plat == "tiktok":
            c["tt_views"] = views
        elif plat == "instagram":
            c["ig_views"] = views
        if is_live and views_opt is not None:
            c["is_live"] = True

    live_clips = [c for c in by_clip.values() if c["is_live"]]
    for c in live_clips:
        if c["streamer"]:
            by_streamer.setdefault(c["streamer"], []).append(c["total_views"])
        if c["captions_known"]:
            captions_views["yes" if c["has_captions"] else "no"].append(c["total_views"])
        if c["test_name"]:
            exp_views.setdefault(c["test_name"], []).append(c["total_views"])
        if c["length_sec"] > 0:
            if c["length_sec"] <= 17.5:
                ultra_short_views.append(c["total_views"])
            elif c["length_sec"] <= 22.5:
                short_views.append(c["total_views"])
            else:
                medium_views.append(c["total_views"])

    # Per-platform recent 10-post health & crisis diagnostics
    platform_recent_health: dict[str, dict[str, Any]] = {}
    platform_alerts: list[str] = []
    for p in ("tiktok", "instagram", "youtube"):
        plist = sorted(plat_live_rows[p], key=lambda x: x["sort_ts"])
        recent_10 = plist[-10:]
        rec_vs = [x["views"] for x in recent_10]
        stuck_cnt = sum(1 for v in rec_vs if v < 20)
        tail_stuck = 0
        for item in reversed(plist):
            if item["views"] < 20:
                tail_stuck += 1
            else:
                break
        breakouts = sum(1 for x in plist if x["views"] >= 500)
        man_v = method_views[p]["manual"]
        zer_v = method_views[p]["zernio"]
        platform_recent_health[p] = {
            "total_measured": len(plist),
            "recent_10_median": round(statistics.median(rec_vs), 1) if rec_vs else 0.0,
            "recent_10_stuck_under_20": stuck_cnt,
            "consecutive_tail_stuck": tail_stuck,
            "breakout_500plus_count": breakouts,
            "manual_median": round(statistics.median(man_v), 1) if man_v else None,
            "zernio_median": round(statistics.median(zer_v), 1) if zer_v else None,
            "recent_5_samples": [{"id": x["post_id"], "v": x["views"], "m": x["method"], "hook": x["hook"][:38]} for x in plist[-5:]],
        }
        if p == "tiktok" and (tail_stuck >= 3 or stuck_cnt >= 5):
            platform_alerts.append(
                f"TIKTOK_THROTTLE_CRISIS: {tail_stuck} consecutive <20-view posts ({stuck_cnt}/10 recent stuck; "
                f"recent median={platform_recent_health[p]['recent_10_median']}). Enforce 48h cooldown and cap TikTok at 1-2/day."
            )
        elif p == "instagram" and (stuck_cnt >= 4 or (rec_vs and statistics.median(rec_vs) <= 155)):
            platform_alerts.append(
                f"IG_CEILING_OR_LOW_REACH: {stuck_cnt}/10 recent IG Reels <20 views, median={platform_recent_health[p]['recent_10_median']}, "
                f"total shares={by_platform['instagram']['shares']}. Focus on Send-Test shareability, real question first-comments, and Originality Ladder."
            )
        elif p == "youtube" and stuck_cnt >= 6:
            platform_alerts.append(
                f"YT_SEED_DROUGHT: {stuck_cnt}/10 recent YT Shorts stuck <20 views. Avoid stale >24h Twitch clips already ripped by bigger channels; "
                f"use fresh <24h breakout clips, 13-17s length, and curiosity-gap titles."
            )

    live_clips.sort(key=lambda x: x["total_views"], reverse=True)
    winners = live_clips[:6]
    # Recent flops (last 20 chronologically with <= 50 views) so optimizer learns from CURRENT mistakes, not just Nov 21!
    recent_chron = sorted(live_clips, key=lambda x: x["sort_ts"])[-25:]
    recent_flops = sorted([c for c in recent_chron if c["total_views"] <= 160], key=lambda x: x["total_views"])[:6]
    if not recent_flops:
        recent_flops = sorted([c for c in live_clips if c["total_views"] <= 150], key=lambda x: x["total_views"])[:6]

    streamer_ranking = sorted(
        [
            {
                "streamer": s,
                "clips": len(vs),
                "median_views": round(statistics.median(vs), 1),
                "avg_views": round(sum(vs) / len(vs), 1),
                "max_views": max(vs),
            }
            for s, vs in by_streamer.items()
        ],
        key=lambda x: (x["median_views"], x["max_views"]),
        reverse=True,
    )

    short_combined = ultra_short_views + short_views
    median_clip_views = round(statistics.median([c["total_views"] for c in live_clips]), 1) if live_clips else 0.0
    return {
        "total_clips_live": len(live_clips),
        "total_clips_tracked": len(by_clip),
        "median_clip_views": median_clip_views,
        "by_platform": by_platform,
        "platform_recent_health": platform_recent_health,
        "platform_alerts": platform_alerts,
        "duration_comparison": {
            "ultra_short_12_17s_count": len(ultra_short_views),
            "ultra_short_12_17s_median": round(statistics.median(ultra_short_views), 1) if ultra_short_views else 0.0,
            "short_18_22s_count": len(short_views),
            "short_18_22s_median": round(statistics.median(short_views), 1) if short_views else 0.0,
            "short_12_22s_count": len(short_combined),
            "short_12_22s_median": round(statistics.median(short_combined), 1) if short_combined else 0.0,
            "medium_23_35s_count": len(medium_views),
            "medium_23_35s_median": round(statistics.median(medium_views), 1) if medium_views else 0.0,
        },
        "captions_comparison": {
            "yes_count": len(captions_views["yes"]),
            "yes_median": round(statistics.median(captions_views["yes"]), 1) if captions_views["yes"] else None,
            "no_count": len(captions_views["no"]),
            "no_median": round(statistics.median(captions_views["no"]), 1) if captions_views["no"] else None,
        },
        "experiment_arms": {
            k: {"count": len(v), "median": round(statistics.median(v), 1)}
            for k, v in exp_views.items()
        },
        "top_winners": winners,
        "recent_flops": recent_flops,
        "streamer_ranking": streamer_ranking[:8],
    }


def _choose_next_experiment_arm(summary: dict[str, Any]) -> str:
    arms = summary.get("experiment_arms") or {}
    gap_n = (arms.get("EXP-R2-GAP") or {}).get("count", 0)
    claim_n = (arms.get("EXP-R2-CLAIM") or {}).get("count", 0)
    if gap_n <= claim_n:
        return "EXP-R2-GAP"
    return "EXP-R2-CLAIM"


def _compute_daily_caps(summary: dict[str, Any]) -> dict[str, int]:
    """Dynamically cap posts/day per platform (minimum 2/day for IG & YT so consistent daily posting never deadlocks)."""
    prh = summary.get("platform_recent_health") or {}
    caps: dict[str, int] = {}
    for p in ("tiktok", "instagram", "youtube"):
        h = prh.get(p) or {}
        tail = int(h.get("consecutive_tail_stuck") or 0)
        stuck = int(h.get("recent_10_stuck_under_20") or 0)
        med = float(h.get("recent_10_median") or 0.0)
        if p == "tiktok" and (tail >= 3 or stuck >= 5):
            caps[p] = 1  # TikTok native recovery crawl: 1 killer native post/day
        elif med >= 600 and stuck == 0:
            caps[p] = 3  # Healthy momentum scaling
        else:
            caps[p] = 2  # Consistent 2/day quality cadence (never deadlocks)
    return caps


def deterministic_strategy(summary: dict[str, Any]) -> dict[str, Any]:
    winners = summary.get("top_winners") or []
    ranking = summary.get("streamer_ranking") or []
    alerts = summary.get("platform_alerts") or []
    dur_cmp = summary.get("duration_comparison") or {}
    caps = _compute_daily_caps(summary)

    # Pick optimal target duration strictly from real bucket medians (14-18s range)
    u_med = float(dur_cmp.get("ultra_short_12_17s_median") or 0.0)
    s_med = float(dur_cmp.get("short_18_22s_median") or 0.0)
    rec_sec = 15 if u_med >= s_med else 17

    # Tighten virality gate to 8/10 whenever ANY platform alert is active
    min_v = 8 if alerts else 7
    priority_streamers = [r["streamer"] for r in ranking[:6] if r.get("median_views", 0) >= 200] or [
        "ohnepixel", "jynxzi", "xqc", "penta", "caseoh_", "kaicenat"
    ]
    top_desc = (
        f"{winners[0]['post_id']} ({winners[0]['credit']}, {winners[0]['length_sec']:.0f}s) hit {winners[0]['total_views']:,} views"
        if winners else "Awaiting initial live view reads"
    )
    alert_summary = alerts[0] if alerts else "All platforms operating within normal bands."
    return {
        "updated_at_utc": datetime.now(timezone.utc).isoformat(),
        "model_used": "deterministic-analytics",
        "min_virality_score": min_v,
        "recommended_target_sec": rec_sec,
        "daily_cap_by_platform": caps,
        "active_experiment_arm": _choose_next_experiment_arm(summary),
        "priority_streamers": priority_streamers,
        "platform_alerts": alerts,
        "winning_hook_examples": [
            "HE PROMISED CHAT NO MORE CRASHING",
            "LASTED 3 SECONDS ON THAT BRIDGE",
            "GTA 6 COPS DID NOT LET THAT SLIDE",
            "BRO THOUGHT HE ESCAPED THE COPS",
        ],
        "banned_hook_patterns": [
            "STREAMER GTA 6 MOMENT",
            "STREAMER TRUCK FLIPS OVER",
            "STREAMER CHARACTER FALLS",
            "XQC VAN CHAOS",
            "PROFANITY IN OVERLAYS OR CAPTIONS",
        ],
        "winning_patterns": [
            f"Ultra-short 12-17s clips ({dur_cmp.get('ultra_short_12_17s_median', 0)} median) beat 23-35s builds ({dur_cmp.get('medium_23_35s_median', 0)} median) by driving higher completion & looping.",
            "Tension/irony hooks naming a specific failed promise or immediate disaster outperform literal 'STREAMER DOES X' descriptions across all 3 apps.",
            "Fresh <24h breakout clips (150-80k Twitch views) avoid YouTube Shorts duplicate-footage suppression from saturated 7-day-old clips.",
        ],
        "avoid_patterns": [
            "Never flood >2 posts/day on TikTok or IG via Zernio; the 8/day backlog burst triggered 14 consecutive 0-3 view TikTok posts.",
            "Reject descriptive 'STREAMER GTA 6 MOMENT' hooks, profanity in burned-in text, and robotic 'source: @...' IG first comments.",
            "Reject slow 23-30s clips, menus/trunks/walking scenes, and stale >24h Twitch clips already uploaded by larger Shorts channels.",
        ],
        "hook_style_guidance": "Write a 4-7 word ALL-CAPS irony or curiosity-gap Frame-1 hook (never 'STREAMER GTA 6 MOMENT'), with clean kinetic yellow subtitles and zero profanity.",
        "daily_brief": f"{top_desc}. Active focus: {alert_summary} Enforcing {rec_sec}s target, >={min_v}/10 quality gate, and caps {caps}.",
        "scorecard_snapshot": {
            "total_clips_live": summary["total_clips_live"],
            "median_clip_views": summary["median_clip_views"],
            "top_post_id": winners[0]["post_id"] if winners else None,
            "top_post_views": winners[0]["total_views"] if winners else 0,
            "short_vs_medium": summary["duration_comparison"],
            "platform_recent_health": summary["platform_recent_health"],
        },
    }


def synthesize_strategy_with_openrouter(summary: dict[str, Any]) -> dict[str, Any]:
    fallback = deterministic_strategy(summary)
    api_key = os.environ.get("OPENROUTER_API_KEY", "").strip()
    if not api_key or summary.get("total_clips_live", 0) == 0:
        return fallback

    models = [
        "nvidia/nemotron-3-ultra-550b-a55b:free",
        "google/gemma-4-26b-a4b-it:free",
        "nvidia/nemotron-3.5-lightning:free",
        "nvidia/nemotron-3.5-super-vl:free",
        "openrouter/free",
    ]
    prompt = (
        "You are the Chief Growth Engineer for a GTA 6 streamer clipping network (Leonida Chaos) across TikTok, Instagram Reels, and YouTube Shorts.\n"
        "Analyze this REAL multi-platform telemetry (paying special attention to platform_recent_health, platform_alerts, manual vs zernio, recent_flops, and duration_comparison — DO NOT just repeat GTA-001!):\n"
        f"{json.dumps(summary, indent=2)}\n\n"
        "Return STRICT JSON ONLY with keys:\n"
        "- winning_patterns: array of 3 crisp, specific insights backed by the recent numbers (duration, hook style, freshness, platform mechanics)\n"
        "- avoid_patterns: array of 3 concrete failure modes to eliminate immediately based on platform_alerts & recent_flops\n"
        "- priority_streamers: array of 5-6 lowercase Twitch handles to scout first (high median views & expressive reactions)\n"
        "- winning_hook_examples: array of 4 punchy 4-7 word ALL-CAPS Frame-1 hook templates (irony/curiosity-gap, NO 'STREAMER MOMENT', NO profanity)\n"
        "- banned_hook_patterns: array of 4 exact bad hook patterns to block based on recent_flops\n"
        "- hook_style_guidance: 1 concrete directive for the copywriter to lift 0.5s scroll-stop & share rate\n"
        "- min_virality_score: integer 7 or 8 (use 8 if ANY platform alert is active)\n"
        "- recommended_target_sec: integer 14 to 19 (optimal fast-loop length backed by duration_comparison)\n"
        "- daily_brief: 2 concise, plain-English sentences covering current platform health, the #1 bottleneck right now, and the exact tactical adjustment for the next drop\n"
        "No markdown fences, no emojis, strict JSON only."
    )

    for model in models:
        payload = {
            "model": model,
            "messages": [{"role": "user", "content": prompt}],
            "temperature": 0.35,
            "max_tokens": 1400,
            "reasoning": {"effort": "none"},
        }
        try:
            req = urllib.request.Request(
                "https://openrouter.ai/api/v1/chat/completions",
                data=json.dumps(payload).encode("utf-8"),
                method="POST",
                headers={
                    "Authorization": f"Bearer {api_key}",
                    "Content-Type": "application/json",
                    "HTTP-Referer": "https://github.com/MAYOR-G/gta6-clipping-page",
                    "X-Title": "Leonida Chaos Closed-Loop Optimizer",
                },
            )
            with urllib.request.urlopen(req, timeout=28) as resp:
                body = json.loads(resp.read().decode("utf-8"))
            raw = body["choices"][0]["message"].get("content") or ""
            if not raw.strip():
                continue
            m_json = re.search(r"\{.*\}", raw, flags=re.DOTALL)
            parsed = json.loads(m_json.group(0) if m_json else raw)

            win_p = [str(x).strip() for x in (parsed.get("winning_patterns") or []) if str(x).strip()][:3]
            avoid_p = [str(x).strip() for x in (parsed.get("avoid_patterns") or []) if str(x).strip()][:3]
            win_hooks = [str(x).strip().upper()[:52] for x in (parsed.get("winning_hook_examples") or []) if str(x).strip()][:4]
            ban_hooks = [str(x).strip().upper()[:52] for x in (parsed.get("banned_hook_patterns") or []) if str(x).strip()][:5]
            prio = [re.sub(r"[^a-z0-9_]", "", str(x).lower()) for x in (parsed.get("priority_streamers") or [])]
            prio = [x for x in prio if x][:6]
            min_v = int(parsed.get("min_virality_score") or fallback["min_virality_score"])
            min_v = max(7, min(8, min_v))
            if summary.get("platform_alerts"):
                min_v = 8
            rec_sec = int(parsed.get("recommended_target_sec") or fallback["recommended_target_sec"])
            rec_sec = max(14, min(19, rec_sec))

            return {
                "updated_at_utc": datetime.now(timezone.utc).isoformat(),
                "model_used": model,
                "min_virality_score": min_v,
                "recommended_target_sec": rec_sec,
                "daily_cap_by_platform": fallback["daily_cap_by_platform"],
                "active_experiment_arm": fallback["active_experiment_arm"],
                "priority_streamers": prio or fallback["priority_streamers"],
                "platform_alerts": summary.get("platform_alerts") or [],
                "winning_hook_examples": win_hooks or fallback["winning_hook_examples"],
                "banned_hook_patterns": ban_hooks or fallback["banned_hook_patterns"],
                "winning_patterns": win_p or fallback["winning_patterns"],
                "avoid_patterns": avoid_p or fallback["avoid_patterns"],
                "hook_style_guidance": str(parsed.get("hook_style_guidance") or fallback["hook_style_guidance"]).strip(),
                "daily_brief": str(parsed.get("daily_brief") or fallback["daily_brief"]).strip(),
                "scorecard_snapshot": fallback["scorecard_snapshot"],
            }
        except Exception:
            continue
    return fallback


def append_learning_log(strategy: dict[str, Any], learning_path: Path = LEARNING_PATH) -> None:
    if not learning_path.exists():
        return
    day_tag = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    marker = f"### AI Self-Improvement Review ({day_tag})"
    text = learning_path.read_text(encoding="utf-8")
    alerts_line = (
        f"- **Platform Alerts:** {' | '.join(strategy.get('platform_alerts') or [])}\n"
        if strategy.get("platform_alerts")
        else ""
    )
    entry = (
        f"\n{marker}\n"
        f"- **Model:** `{strategy.get('model_used')}` | **Quality Gate:** `>= {strategy.get('min_virality_score', 8)}/10` | "
        f"**Target Length:** `{strategy.get('recommended_target_sec', 16)}s` | "
        f"**Caps:** `{strategy.get('daily_cap_by_platform')}` | **Experiment:** `{strategy.get('active_experiment_arm')}`\n"
        f"{alerts_line}"
        f"- **Brief:** {strategy.get('daily_brief')}\n"
        f"- **Priority Creators:** {', '.join(strategy.get('priority_streamers') or [])}\n"
        f"- **Double Down:** {'; '.join(strategy.get('winning_patterns') or [])}\n"
        f"- **Reject / Avoid:** {'; '.join(strategy.get('avoid_patterns') or [])}\n"
    )
    if marker in text:
        # Replace today's existing review block cleanly so upgrades supersede earlier fallback entries
        pat = re.compile(rf"\n?{re.escape(marker)}\n(?:.*(?:\n|$))*?(?=\n### |\Z)")
        text = pat.sub("\n" + entry.lstrip("\n"), text, count=1)
        learning_path.write_text(text.rstrip() + "\n", encoding="utf-8")
        return
    learning_path.write_text(text.rstrip() + "\n" + entry, encoding="utf-8")


def run_optimizer() -> dict[str, Any]:
    load_local_dotenv()
    summary = compute_scorecard_summary()
    strategy = synthesize_strategy_with_openrouter(summary)
    STRATEGY_PATH.parent.mkdir(parents=True, exist_ok=True)
    STRATEGY_PATH.write_text(json.dumps(strategy, indent=2) + "\n", encoding="utf-8")
    append_learning_log(strategy)
    return strategy


def main() -> int:
    strategy = run_optimizer()
    print(json.dumps(strategy, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
