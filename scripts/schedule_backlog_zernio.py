#!/usr/bin/env python3
"""
Backlog Auto-Scheduler via Zernio (schedule_backlog_zernio.py)

Finds previously delivered clips that have NOT been posted to TikTok / Instagram yet
(defaulting to GTA-033 onward, or explicit --post-ids), locates or re-renders each MP4
cleanly from log.md, uploads to Zernio once, and schedules TikTok + Instagram spaced >= 2.6h apart
(avoiding the 05:30-07:00 WAT window and any collision with data/publish_ledger.json).

Usage:
  python3 scripts/schedule_backlog_zernio.py --list
  python3 scripts/schedule_backlog_zernio.py --count 5 --dry-run
  python3 scripts/schedule_backlog_zernio.py --count 6
"""

from __future__ import annotations

import argparse
import csv
import json
import os
import re
import subprocess
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

ROOT_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT_DIR / "scripts"))

from clip import probe_duration, render_clip  # noqa: E402
from daily_cloud_pipeline import (  # noqa: E402
    build_grid_frame_b64,
    compute_stack_crops,
    detect_facecam_with_openrouter,
    download_clip,
)
from safe_publish import (  # noqa: E402
    BANNED_PHRASES,
    LEDGER_PATH,
    PAUSE_PATH,
    QUEUE_DIR,
    check_pause_and_quarantine,
    get_max_daily_posts,
    load_json,
    load_local_dotenv,
    sanitize_ig_first_comment,
    save_json,
    sha256_file,
    zernio_resolve_account_ids,
    zernio_schedule_post,
    zernio_upload_media,
)
from stream_clipper_engine import (  # noqa: E402
    build_dead_air_free_keep_ranges,
    detect_silences,
    transcribe_with_words,
    words_to_kinetic_srt,
)

WAT = timezone(timedelta(hours=1))
SCOREBOARD_CSV = ROOT_DIR / "scoreboard.csv"
LOG_MD = ROOT_DIR / "log.md"
CROPS_PATH = ROOT_DIR / "data" / "streamer_crops.json"
TMP_RAW_DIR = ROOT_DIR / "raw" / "backlog_tmp"
TMP_SPEC_DIR = ROOT_DIR / "specs" / "backlog_tmp"
TMP_RENDER_DIR = ROOT_DIR / "renders" / "backlog_tmp"

PREFERRED_WAT_SLOTS = [
    (13, 30),
    (19, 30),
    (22, 30),
    (16, 30),
    (10, 30),
]


def parse_post_num(post_id: str) -> int:
    m = re.match(r"^GTA-(\d+)$", (post_id or "").strip())
    return int(m.group(1)) if m else -1


def parse_log_entries(log_path: Path = LOG_MD) -> dict[str, dict[str, str]]:
    """Extract source URL, hook, yt_title, punchline, credit, and IG first comment per GTA-### from log.md."""
    if not log_path.exists():
        return {}
    text = log_path.read_text(encoding="utf-8")
    sections = re.split(r"(?m)^###\s+(GTA-\d+)\b[^\n]*\n", text)
    out: dict[str, dict[str, str]] = {}
    for i in range(1, len(sections) - 1, 2):
        pid = sections[i].strip()
        body = sections[i + 1]
        info: dict[str, str] = {"post_id": pid}
        for key, pat in (
            ("hook", r"\*\*Hook \(Frame 1\):\*\*\s*`([^`]+)`"),
            ("yt_title", r"\*\*YouTube Shorts Title:\*\*\s*`([^`]+)`"),
            ("punchline", r"\*\*Punchline:\*\*\s*`([^`]+)`"),
            ("source_url", r"\*\*Source URL[^:]*:\*\*\s*`([^`]+)`"),
            ("credit", r"\*\*Credit:\*\*\s*`([^`]+)`"),
            ("ig_first_comment", r"\*\*IG First Comment:\*\*\s*`([^`]+)`"),
            ("duration_str", r"\*\*Duration:\*\*\s*([0-9.]+)s"),
        ):
            m = re.search(pat, body)
            if m:
                info[key] = m.group(1).strip()
        out[pid] = info
    return out


def find_backlog_items(
    from_id: str = "GTA-033",
    explicit_ids: list[str] | None = None,
    target_platforms: tuple[str, ...] = ("tiktok", "instagram"),
) -> list[dict[str, Any]]:
    if not SCOREBOARD_CSV.exists():
        return []
    ledger = load_json(LEDGER_PATH, {"entries": []})
    ledger_map: dict[tuple[str, str], dict[str, Any]] = {}
    for e in ledger.get("entries", []):
        pid = (e.get("post_id") or "").strip()
        plat = (e.get("platform") or "").strip().lower()
        if pid and plat:
            ledger_map[(pid, plat)] = e

    log_meta = parse_log_entries()
    min_num = parse_post_num(from_id)
    explicit_set = {x.strip().upper() for x in explicit_ids} if explicit_ids else None

    grouped: dict[str, dict[str, Any]] = {}
    with SCOREBOARD_CSV.open("r", encoding="utf-8", newline="") as f:
        for r in csv.DictReader(f):
            pid = (r.get("post_id") or "").strip().upper()
            plat = (r.get("platform") or "").strip().lower()
            if plat not in target_platforms:
                continue
            if explicit_set is not None:
                if pid not in explicit_set:
                    continue
            else:
                if parse_post_num(pid) < min_num:
                    continue

            notes = r.get("notes") or ""
            has_live = ("http" in notes) or any(
                (r.get(col) or "").strip() != ""
                for col in ("views_12h", "views_24h", "views_72h")
            )
            l_entry = ledger_map.get((pid, plat)) or {}
            already_zernio = (l_entry.get("backend") == "zernio") or (l_entry.get("status") == "scheduled_zernio") or ("scheduled_zernio" in notes)
            if has_live or already_zernio:
                continue

            item = grouped.setdefault(pid, {
                "post_id": pid,
                "date": r.get("date", ""),
                "hook": r.get("hook", ""),
                "credit": r.get("credit", ""),
                "length_sec": float(r["length_sec"]) if (r.get("length_sec") or "").strip() else 18.0,
                "missing_platforms": [],
                "log": log_meta.get(pid, {}),
                "ledger": l_entry,
            })
            if plat not in item["missing_platforms"]:
                item["missing_platforms"].append(plat)

    items = list(grouped.values())
    items.sort(key=lambda x: (parse_post_num(x["post_id"]), x["post_id"]))
    return items


def build_clean_caption(item: dict[str, Any]) -> str:
    pid = item["post_id"]
    log = item.get("log") or {}
    l_entry = item.get("ledger") or {}
    hook = (log.get("hook") or item.get("hook") or "wild gta 6 moment").strip()
    yt_title = (log.get("yt_title") or "").strip()
    first_line = (l_entry.get("caption_first_line") or yt_title or hook.lower()).strip()
    first_line = first_line.replace("\u2014", " ").replace("--", " ").rstrip("?").strip()
    for pat in BANNED_PHRASES:
        if re.search(pat, first_line, flags=re.I):
            first_line = "bro did not expect this in gta 6 💀"
            break

    credit = (log.get("credit") or item.get("credit") or "@streamer (Twitch)").strip()
    handle = re.sub(r"[^a-z0-9]", "", credit.split("(")[0].lstrip("@").lower()) or "gta6"
    q_cap = QUEUE_DIR / pid / "tiktok" / "caption.txt"
    if q_cap.exists():
        txt = q_cap.read_text(encoding="utf-8").strip()
        if txt:
            return txt
    return f"{first_line}\n\nCredit: {credit}\n\n#gta6 #{handle} #vicecity #gaming #funnymoments"


def find_existing_mp4(pid: str, mp4_dir: Path | None) -> Path | None:
    candidates = []
    if mp4_dir:
        candidates.append(mp4_dir / f"{pid}.mp4")
    candidates.extend([
        ROOT_DIR / "renders" / f"{pid}.mp4",
        ROOT_DIR / "renders" / "cloud" / f"{pid}.mp4",
    ])
    for c in candidates:
        if c.exists() and c.is_file():
            return c
    return None


def render_from_log_source(item: dict[str, Any]) -> Path:
    """Download the Twitch clip URL recorded in log.md and render the vertical 1080x1920 MP4."""
    pid = item["post_id"]
    log = item.get("log") or {}
    source_url = (log.get("source_url") or "").strip()
    if not source_url:
        raise RuntimeError(f"No source_url found in log.md for {pid}")

    TMP_RAW_DIR.mkdir(parents=True, exist_ok=True)
    TMP_SPEC_DIR.mkdir(parents=True, exist_ok=True)
    TMP_RENDER_DIR.mkdir(parents=True, exist_ok=True)

    raw_mp4 = TMP_RAW_DIR / f"{pid}.mp4"
    download_clip(source_url, raw_mp4)
    src_dur = probe_duration(raw_mp4)
    src_w, src_h = [
        int(x) for x in subprocess.check_output([
            "ffprobe", "-v", "error", "-select_streams", "v:0",
            "-show_entries", "stream=width,height", "-of", "csv=s=x:p=0", str(raw_mp4),
        ], text=True, timeout=15).strip().splitlines()[0].split("x")
    ]

    credit = (log.get("credit") or item.get("credit") or "@streamer (Twitch)").strip()
    streamer = credit.split("(")[0].lstrip("@").strip().lower()
    crops = load_json(CROPS_PATH, {})
    grid_b64 = build_grid_frame_b64(raw_mp4, src_dur)
    cam_info = detect_facecam_with_openrouter(grid_b64, streamer)

    facecam_crop: list[int] | None = None
    game_crop: list[int] | None = None
    if cam_info.get("has_facecam") and cam_info.get("facecam_box_pct"):
        facecam_crop, game_crop = compute_stack_crops(src_w, src_h, cam_info["facecam_box_pct"])
    elif streamer in crops and crops[streamer].get("layout") == "stack":
        sx, sy = src_w / 1920.0, src_h / 1080.0
        fc, gc = crops[streamer]["facecam"], crops[streamer]["game"]
        facecam_crop = [int(fc[0] * sx) // 2 * 2, int(fc[1] * sy) // 2 * 2, int(fc[2] * sx) // 2 * 2, int(fc[3] * sy) // 2 * 2]
        game_crop = [int(gc[0] * sx) // 2 * 2, int(gc[1] * sy) // 2 * 2, int(gc[2] * sx) // 2 * 2, int(gc[3] * sy) // 2 * 2]

    target_sec = max(14.0, min(26.0, float(item.get("length_sec") or 18.0)))
    payoff_end = max(13.0, min(src_dur - 0.2, min(src_dur - 0.25, max(target_sec + 3.0, 22.0))))
    teaser_dur = 2.0
    teaser_start = max(2.0, payoff_end - teaser_dur - 0.35)
    teaser_end = min(payoff_end, teaser_start + teaser_dur)
    body_start = max(0.0, payoff_end - max(10.5, target_sec - teaser_dur - 0.8))

    silences = detect_silences(raw_mp4)
    transcript = transcribe_with_words(raw_mp4)
    words = transcript.get("words") or []
    keep_ranges = build_dead_air_free_keep_ranges(
        window_start=body_start,
        window_end=payoff_end,
        silences=silences,
        words=words,
        protected_window=(max(body_start, payoff_end - 3.0), payoff_end),
    )

    srt_path = None
    if words:
        srt_cand = TMP_SPEC_DIR / f"{pid}.srt"
        srt_path = words_to_kinetic_srt(words, srt_cand, max_words=3, max_dur=1.35, uppercase=True)

    use_stack = bool(facecam_crop and game_crop)
    out_mp4 = TMP_RENDER_DIR / f"{pid}.mp4"
    spec: dict[str, Any] = {
        "src": str(raw_mp4.resolve()),
        "out": str(out_mp4.resolve()),
        "credit": credit,
        "layout": "stack" if use_stack else "full",
        "teaser": {"start": round(teaser_start, 2), "end": round(teaser_end, 2)},
        "teaser_text": (log.get("hook") or item.get("hook") or "GTA 6 CHAOS").strip(),
        "keep": keep_ranges,
        "slowmo": [],
        "punchlines": [
            {
                "start": round(max(keep_ranges[0][0] + 1.0, payoff_end - 2.2), 2),
                "end": round(keep_ranges[-1][1], 2),
                "text": (log.get("punchline") or "WAIT FOR THE END").strip(),
            }
        ],
        "caption_style": "kinetic",
        "loudnorm": True,
        "volume": 1.25,
    }
    if srt_path and srt_path.exists():
        spec["subtitles"] = str(srt_path.resolve())
    if use_stack:
        spec["facecam"] = facecam_crop
        spec["game"] = game_crop

    spec_path = TMP_SPEC_DIR / f"{pid}.json"
    save_json(spec_path, spec)
    render_clip(spec_path, make_qa=False, make_sheet=False)
    raw_mp4.unlink(missing_ok=True)
    return out_mp4


def compute_future_slots(count: int, spacing_hours: float, start_in_hours: float, max_per_day: int = 2) -> list[datetime]:
    """Generate `count` WAT slots spaced >= spacing_hours apart, capping at `max_per_day` per WAT calendar day."""
    ledger = load_json(LEDGER_PATH, {"entries": []})
    now_utc = datetime.now(timezone.utc)
    booked: list[datetime] = []
    day_counts: dict[str, int] = {}
    for e in ledger.get("entries", []):
        if str(e.get("status") or "").lower().startswith("cancelled"):
            continue
        ts = e.get("scheduled_time_utc")
        if ts:
            try:
                dt = datetime.fromisoformat(ts.replace("Z", "+00:00")).astimezone(timezone.utc)
                if dt > now_utc - timedelta(hours=24):
                    booked.append(dt)
                    dk = dt.astimezone(WAT).strftime("%Y-%m-%d")
                    day_counts[dk] = day_counts.get(dk, 0) + 1
            except Exception:
                pass

    now_wat = datetime.now(WAT)
    earliest_utc = (now_wat + timedelta(hours=max(0.5, start_in_hours))).astimezone(timezone.utc)
    candidate_pool: list[datetime] = []
    for day_offset in range(0, 21):
        d = (now_wat + timedelta(days=day_offset)).date()
        for hh, mm in sorted(PREFERRED_WAT_SLOTS):
            dt_wat = datetime(d.year, d.month, d.day, hh, mm, tzinfo=WAT)
            if dt_wat.astimezone(timezone.utc) >= earliest_utc:
                candidate_pool.append(dt_wat)
    candidate_pool.sort()

    min_sec = max(5.5, spacing_hours) * 3600
    chosen: list[datetime] = []
    for cand_wat in candidate_pool:
        if len(chosen) >= count:
            break
        dk = cand_wat.strftime("%Y-%m-%d")
        if day_counts.get(dk, 0) >= max_per_day:
            continue
        c_utc = cand_wat.astimezone(timezone.utc)
        if all(abs((c_utc - b).total_seconds()) >= min_sec for b in booked):
            chosen.append(cand_wat)
            booked.append(c_utc)
            day_counts[dk] = day_counts.get(dk, 0) + 1
    return chosen


def update_ledger_and_scoreboard(
    post_id: str,
    platforms: list[str],
    acct_map: dict[str, str],
    video_hash: str,
    caption: str,
    yt_title: str | None,
    slot_wat: datetime,
    zernio_post_id: str,
) -> None:
    now_iso = datetime.now(timezone.utc).isoformat()
    slot_utc_iso = slot_wat.astimezone(timezone.utc).isoformat()
    slot_tag = slot_wat.strftime("%Y-%m-%d %H:%M WAT")
    first_line = caption.splitlines()[0].strip()

    ledger = load_json(LEDGER_PATH, {"entries": []})
    entries = ledger.setdefault("entries", [])
    for p in platforms:
        rec = next((e for e in entries if e.get("post_id") == post_id and e.get("platform") == p), None)
        payload = {
            "post_id": post_id,
            "platform": p,
            "account_id": acct_map[p],
            "backend": "zernio",
            "video_sha256": video_hash,
            "caption_first_line": first_line,
            "youtube_title": yt_title if p == "youtube" else None,
            "scheduled_time_utc": slot_utc_iso,
            "created_at_utc": (rec or {}).get("created_at_utc") or now_iso,
            "status": "scheduled_zernio",
            "zernio_post_id": zernio_post_id,
        }
        if rec is not None:
            rec.update(payload)
        else:
            entries.append(payload)
    save_json(LEDGER_PATH, ledger)

    if SCOREBOARD_CSV.exists():
        with SCOREBOARD_CSV.open("r", encoding="utf-8", newline="") as f:
            reader = csv.DictReader(f)
            fields = reader.fieldnames or []
            rows = list(reader)
        for r in rows:
            if (r.get("post_id") or "").strip().upper() == post_id and (r.get("platform") or "").strip().lower() in platforms:
                parts = [tok.strip() for tok in (r.get("notes") or "").split("|") if tok.strip()]
                parts = [tok for tok in parts if tok != "delivered_telegram" and not tok.startswith("scheduled_zernio")]
                r["notes"] = " | ".join([f"scheduled_zernio({slot_tag})"] + parts)
        with SCOREBOARD_CSV.open("w", encoding="utf-8", newline="") as f:
            writer = csv.DictWriter(f, fieldnames=fields)
            writer.writeheader()
            writer.writerows(rows)


def main() -> int:
    load_local_dotenv()
    parser = argparse.ArgumentParser(description="Auto-schedule unposted TikTok & Instagram backlog clips via Zernio.")
    parser.add_argument("--list", action="store_true", help="List all unposted backlog clips and exit")
    parser.add_argument("--from", dest="from_id", default="GTA-033", help="Start scanning backlog from this ID (default: GTA-033)")
    parser.add_argument("--post-ids", nargs="*", help="Explicit post IDs to schedule (overrides --from)")
    parser.add_argument("--count", type=int, default=2, help="Max number of backlog clips to schedule in this run (default: 2)")
    parser.add_argument("--platforms", nargs="+", default=["tiktok", "instagram"], choices=["tiktok", "instagram"])
    parser.add_argument("--spacing-hours", type=float, default=6.0, help="Hours between scheduled slots (min 5.5h, default: 6.0)")
    parser.add_argument("--start-in-hours", type=float, default=1.0, help="Earliest slot offset from now in hours (default: 1.0)")
    parser.add_argument("--mp4-dir", type=Path, default=None, help="Optional folder containing pre-rendered <POST_ID>.mp4 files")
    parser.add_argument("--dry-run", action="store_true", help="Preview schedule without downloading, rendering, or posting")
    args = parser.parse_args()

    pause_state = load_json(PAUSE_PATH, {"paused_all": False, "platforms": {}, "last_profile_edit_utc": None})
    active_target_plats = [
        p for p in args.platforms
        if not check_pause_and_quarantine([p], datetime.now(timezone.utc) + timedelta(hours=args.start_in_hours), pause_state)
    ]
    if not active_target_plats:
        print(json.dumps({"scheduled": 0, "message": "All requested platforms are currently paused/quarantined in data/pause_state.json."}, indent=2))
        return 0
    args.platforms = active_target_plats

    items = find_backlog_items(
        from_id=args.from_id,
        explicit_ids=args.post_ids,
        target_platforms=tuple(args.platforms),
    )

    if args.list:
        out = [
            {
                "post_id": it["post_id"],
                "date": it["date"],
                "missing_platforms": it["missing_platforms"],
                "credit": it["credit"],
                "hook": it["hook"],
                "has_source_url": bool((it.get("log") or {}).get("source_url")),
                "local_mp4": str(find_existing_mp4(it["post_id"], args.mp4_dir) or ""),
            }
            for it in items
        ]
        print(json.dumps({"backlog_count": len(out), "clips": out}, indent=2))
        return 0

    selected = items[:max(0, args.count)]
    if not selected:
        print(json.dumps({"scheduled": 0, "message": "No eligible unposted TikTok/Instagram backlog clips found."}, indent=2))
        return 0

    daily_cap = min(get_max_daily_posts(p) for p in args.platforms)
    slots = compute_future_slots(len(selected), args.spacing_hours, args.start_in_hours, max_per_day=daily_cap)
    plan = []
    for it, slot_wat in zip(selected, slots):
        cap = build_clean_caption(it)
        log = it.get("log") or {}
        plan.append({
            "post_id": it["post_id"],
            "platforms": it["missing_platforms"],
            "scheduled_wat": slot_wat.strftime("%Y-%m-%d %H:%M WAT"),
            "scheduled_iso": slot_wat.isoformat(),
            "caption_first_line": cap.splitlines()[0],
            "ig_first_comment": sanitize_ig_first_comment(log.get("ig_first_comment")) or "",
            "source": str(find_existing_mp4(it["post_id"], args.mp4_dir) or log.get("source_url") or ""),
            "_item": it,
            "_slot_wat": slot_wat,
            "_caption": cap,
        })

    if args.dry_run:
        preview = [{k: v for k, v in p.items() if not k.startswith("_")} for p in plan]
        print(json.dumps({"mode": "DRY_RUN", "scheduled_count": len(preview), "plan": preview}, indent=2))
        return 0

    api_key = os.environ.get("ZERNIO_API_KEY", "").strip()
    api_url = os.environ.get("ZERNIO_API_URL", "https://zernio.com/api/v1").strip() or "https://zernio.com/api/v1"
    tz_name = os.environ.get("TIMEZONE", "Africa/Lagos").strip() or "Africa/Lagos"
    if not api_key:
        print("ERROR: ZERNIO_API_KEY is not set in .env or environment.", file=sys.stderr)
        return 2

    needed_plats = sorted({plat for p in plan for plat in p["platforms"]})
    acct_map = zernio_resolve_account_ids(api_url, api_key, needed_plats)
    missing_accts = [plat for plat in needed_plats if plat not in acct_map]
    if missing_accts:
        print(f"ERROR: Connect {', '.join(missing_accts)} on https://zernio.com first (no active account found).", file=sys.stderr)
        return 2

    results = []
    for step in plan:
        it = step["_item"]
        pid = it["post_id"]
        slot_wat = step["_slot_wat"]
        cap = step["_caption"]
        target_plats = [plat for plat in step["platforms"] if plat in acct_map]
        existing_mp4 = find_existing_mp4(pid, args.mp4_dir)
        rendered_temp = False
        try:
            mp4_path = existing_mp4 or render_from_log_source(it)
            rendered_temp = existing_mp4 is None
            v_hash = sha256_file(mp4_path)
            pub_url = zernio_upload_media(api_url, api_key, mp4_path)
            z_res = zernio_schedule_post(
                api_url=api_url,
                api_key=api_key,
                platform_accounts={plat: acct_map[plat] for plat in target_plats},
                media_public_url=pub_url,
                caption=cap,
                scheduled_utc=slot_wat.astimezone(timezone.utc),
                ig_first_comment=step["ig_first_comment"] or None,
                yt_title=(it.get("log") or {}).get("yt_title"),
                tz_name=tz_name,
            )
            update_ledger_and_scoreboard(
                post_id=pid,
                platforms=target_plats,
                acct_map=acct_map,
                video_hash=v_hash,
                caption=cap,
                yt_title=(it.get("log") or {}).get("yt_title"),
                slot_wat=slot_wat,
                zernio_post_id=z_res.get("zernio_post_id", ""),
            )
            results.append({"post_id": pid, "status": "scheduled_zernio", "platforms": target_plats, "slot": step["scheduled_wat"], "zernio_post_id": z_res.get("zernio_post_id")})
            if rendered_temp and mp4_path.exists():
                mp4_path.unlink(missing_ok=True)
        except Exception as exc:
            results.append({"post_id": pid, "status": "failed", "error": f"{type(exc).__name__}: {exc}"})

    print(json.dumps({"mode": "LIVE", "results": results}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
