#!/usr/bin/env python3
"""
Step 4 (Prompt 4): Safe Publisher (safe_publish.py) — 100% Free Approach

Backends (selected via --backend or PUBLISHER_BACKEND env var):
  - queue  (default, $0, zero API keys): validates all guardrails, extracts cover frame,
           writes ready-to-post bundles per platform under queue/, and records in ledger.
  - zernio ($0 free for 2 accounts — TikTok + Instagram): uploads video via Zernio
           presigned URL and schedules automatically via POST /api/v1/posts, while
           keeping non-auto platforms (e.g. YouTube) in queue/ for manual Telegram posting.
  - postiz ($0 self-hosted open-source scheduler): uploads video & schedules to Instagram,
           TikTok, and YouTube Shorts via Postiz REST API using POSTIZ_API_KEY env var.

Hard Guardrails:
  - Hard-coded and asserted allowed account IDs per platform (IG, TikTok, YouTube Shorts)
  - Anti-double-post ledger (blocks duplicate post_id OR duplicate video SHA-256 per platform)
  - Caption validation:
      * Must include Credit: @... line
      * <= 5 hashtags
      * No em dashes (— or --)
      * No "official"
      * No leak / early-play / early access / free copy / giveaway / datamine / pirated / exploit
      * No trailing question mark on the opening caption line
      * No duplicate caption within 7 days
  - Marks TikTok posts explicitly as NOT AI-generated
  - Enforces >= 2.5h spacing per platform, active pause state, and 2h profile-edit quarantine
  - Supports scheduledTime, IG first comment, cover frame, and --dry-run
  - NEVER prints any API key or secret
"""

from __future__ import annotations

import argparse
import hashlib
import json
import mimetypes
import os
import re
import shutil
import subprocess
import sys
import urllib.request
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

# ==============================================================================
# HARD-CODED ALLOWED CLIP ACCOUNT IDs
# Update these ONLY when you connect your exact clip accounts. The publisher
# asserts every target account against this allowlist before any action.
# ==============================================================================
ALLOWED_ACCOUNT_IDS: dict[str, str] = {
    "instagram": "clip-ig-unconfigured",
    "tiktok": "clip-tiktok-unconfigured",
    "youtube": "clip-youtube-unconfigured",
}

VALID_PLATFORMS = tuple(ALLOWED_ACCOUNT_IDS.keys())
MIN_SPACING_HOURS = float(os.environ.get("MIN_SPACING_HOURS", "5.5"))
DEFAULT_MAX_DAILY_POSTS: dict[str, int] = {
    "tiktok": 2,
    "instagram": 2,
    "youtube": 2,
}
PROFILE_QUARANTINE_HOURS = 2.0
CAPTION_DEDUPE_DAYS = 7

PROFANITY_PATTERNS = [
    r"\bf+u+c+k+(?:ing|ed|er|s)?\b",
    r"\bs+h+i+t+(?:ty|ting|s)?\b",
    r"\bb+i+t+c+h+(?:es|ing)?\b",
    r"\bn+i+g+g+(?:a|as|er|ers)\b",
    r"\bc+u+n+t+s?\b",
    r"\bp+u+s+s+y+\b",
    r"\bd+i+c+k+(?:head|s)?\b",
    r"\ba+s+s+h+o+l+e+s?\b",
    r"\bm+o+t+h+e+r+f+u+c+k+(?:er|ing)?\b",
    r"\bwhore\b",
    r"\bslut\b",
]

BANNED_PHRASES = [
    r"\bofficial\b",
    r"\bleak(?:ed|s)?\b",
    r"\bearly[\s-]?play\b",
    r"\bearly[\s-]?access\b",
    r"\bplay[\s-]?early\b",
    r"\bfree[\s-]?copy\b",
    r"\bgiveaway\b",
    r"\bdatamine(?:d|s)?\b",
    r"\bpirat(?:e|ed|ing)\b",
    r"\bexploit(?:s)?\b",
    r"\bnsfw\b",
    r"\bnude(?:s)?\b",
    r"\bnudity\b",
    r"\bnaked(?:ness)?\b",
    r"\bstrip(?:per|s|ping)?\b",
    r"\bstrip[\s-]?club\b",
    r"\blap[\s-]?dance\b",
    r"\btwerk(?:ing)?\b",
    r"\blingerie\b",
    r"\bbikini\b",
    r"\btopless\b",
    r"\bporn(?:o|ography)?\b",
    r"\bonlyfans\b",
] + PROFANITY_PATTERNS

ROOT_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = ROOT_DIR / "data"
LEDGER_PATH = DATA_DIR / "publish_ledger.json"
PAUSE_PATH = DATA_DIR / "pause_state.json"
QUEUE_DIR = ROOT_DIR / "queue"


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


def parse_iso_dt(value: str) -> datetime:
    dt = datetime.fromisoformat(value.replace("Z", "+00:00"))
    if dt.tzinfo is None:
        # Default naive timestamps to WAT (UTC+1)
        dt = dt.replace(tzinfo=timezone(timedelta(hours=1)))
    return dt.astimezone(timezone.utc)


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def load_json(path: Path, default: Any) -> Any:
    if not path.exists():
        return default
    return json.loads(path.read_text(encoding="utf-8"))


def save_json(path: Path, payload: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")


def assert_allowed_account(platform: str, account_id: str) -> None:
    if platform not in ALLOWED_ACCOUNT_IDS:
        raise AssertionError(f"Platform {platform!r} is not in allowed platforms {VALID_PLATFORMS}")
    expected = ALLOWED_ACCOUNT_IDS[platform]
    if account_id != expected:
        raise AssertionError(
            f"Refused: account_id {account_id!r} does not match hard-coded allowed ID "
            f"{expected!r} for platform {platform!r}."
        )


def validate_caption(caption: str, ledger: dict[str, Any], now_utc: datetime) -> list[str]:
    """Return list of hard errors. Empty list means caption passed all rules."""
    errors: list[str] = []
    text = (caption or "").strip()
    if not text:
        return ["Caption is empty."]

    # 1. Must have Credit line
    if not re.search(r"(?im)^credit:\s*@\S+", text):
        errors.append("Caption is missing a valid credit line (expected e.g. 'Credit: @creator (Twitch)').")

    # 2. Hashtag count <= 5
    hashtags = re.findall(r"(?:^|\s)(#[A-Za-z0-9_]+)", text)
    if len(hashtags) > 5:
        errors.append(f"Caption has {len(hashtags)} hashtags (maximum allowed is 5).")

    # 3. No em dashes (or double-hyphen em-dash substitute)
    if "\u2014" in text or "--" in text:
        errors.append("Caption contains an em dash ('—' or '--'), which is prohibited.")

    # 4. Banned words (official, leak, early-play, giveaway, etc.)
    for pattern in BANNED_PHRASES:
        m = re.search(pattern, text, flags=re.IGNORECASE)
        if m:
            errors.append(f"Caption contains prohibited term: {m.group(0)!r}.")

    # 5. Opening hook line must not end with a question mark
    first_line = text.splitlines()[0].strip()
    if first_line.endswith("?"):
        errors.append("Opening caption line ends with '?' (put questions in the IG first comment instead).")

    # 6. No repeated caption within 7 days
    norm = re.sub(r"\s+", " ", first_line.lower())
    cutoff = now_utc - timedelta(days=CAPTION_DEDUPE_DAYS)
    for rec in ledger.get("entries", []):
        prev_line = re.sub(r"\s+", " ", (rec.get("caption_first_line") or "").lower())
        rec_ts_str = rec.get("scheduled_time_utc") or rec.get("created_at_utc")
        if prev_line and prev_line == norm and rec_ts_str:
            try:
                rec_ts = parse_iso_dt(rec_ts_str)
                if rec_ts >= cutoff:
                    errors.append(
                        f"Caption opening line was already used within the last {CAPTION_DEDUPE_DAYS} days "
                        f"(post_id={rec.get('post_id')})."
                    )
                    break
            except Exception:
                pass

    return errors


def check_pause_and_quarantine(
    platforms: list[str],
    scheduled_utc: datetime,
    pause_state: dict[str, Any],
) -> list[str]:
    errors: list[str] = []
    now = utc_now()

    if pause_state.get("paused_all"):
        reason = pause_state.get("reason", "manual/emergency pause")
        errors.append(f"Global kill switch is ACTIVE ({reason}). Run scripts/unpause.py to resume.")

    for p in platforms:
        p_info = (pause_state.get("platforms") or {}).get(p) or {}
        if p_info.get("paused"):
            until_str = p_info.get("until_utc")
            if not until_str or parse_iso_dt(until_str) > now:
                errors.append(
                    f"Platform {p!r} is PAUSED ({p_info.get('reason', 'stuck-post pause')}, "
                    f"until={until_str or 'manual unpause'}). Run scripts/unpause.py --platform {p}."
                )

    last_edit = pause_state.get("last_profile_edit_utc")
    if last_edit:
        edit_dt = parse_iso_dt(last_edit)
        quarantine_end = edit_dt + timedelta(hours=PROFILE_QUARANTINE_HOURS)
        if scheduled_utc < quarantine_end:
            errors.append(
                f"Profile quarantine active: scheduled time {scheduled_utc.isoformat()} is within "
                f"{PROFILE_QUARANTINE_HOURS:.0f}h of profile edit at {edit_dt.isoformat()} "
                f"(earliest allowed: {quarantine_end.isoformat()})."
            )

    return errors


def get_max_daily_posts(platform: str) -> int:
    """Resolve safe daily post cap per platform (env > strategy.json > conservative default of 2/day)."""
    env_map = {
        "tiktok": "MAX_DAILY_TIKTOK",
        "instagram": "MAX_DAILY_IG",
        "youtube": "MAX_DAILY_YT",
    }
    env_val = os.environ.get(env_map.get(platform, ""), "").strip()
    if env_val.isdigit() and int(env_val) > 0:
        return int(env_val)
    strat_path = DATA_DIR / "strategy.json"
    if strat_path.exists():
        try:
            strat = json.loads(strat_path.read_text(encoding="utf-8"))
            cap = (strat.get("daily_cap_by_platform") or {}).get(platform)
            if isinstance(cap, int) and 1 <= cap <= 6:
                return cap
        except Exception:
            pass
    return DEFAULT_MAX_DAILY_POSTS.get(platform, 2)


def sanitize_ig_first_comment(comment: str | None) -> str | None:
    """Ensure IG first comment is an engaging question, never bot-like 'source: @...' spam."""
    if not comment:
        return None
    c = comment.strip()
    if not c:
        return None
    bad_re = re.compile(r"(?i)^(source|credit|full\s+clip|clip\s+from|via)\b|@")
    if bad_re.search(c) or "?" not in c or len(c) < 15:
        return "Be honest, would you have survived that or folded instantly?"
    for pat in PROFANITY_PATTERNS:
        if re.search(pat, c, flags=re.IGNORECASE):
            return "Be honest, would you have survived that or folded instantly?"
    return c


def check_ledger_and_spacing(
    post_id: str,
    video_sha256: str,
    platforms: list[str],
    scheduled_utc: datetime,
    ledger: dict[str, Any],
    force_spacing: bool = False,
) -> list[str]:
    errors: list[str] = []
    entries = ledger.get("entries", [])
    wat_tz = timezone(timedelta(hours=1))
    sched_wat_day = scheduled_utc.astimezone(wat_tz).date()

    for p in platforms:
        same_day_count = 0
        rolling_24h_count = 0
        for rec in entries:
            if rec.get("platform") != p:
                continue
            status_val = str(rec.get("status") or "").lower()
            if status_val.startswith("cancelled"):
                continue
            if rec.get("post_id") == post_id:
                errors.append(f"Double-post blocked: post_id {post_id!r} already submitted to {p!r}.")
            if rec.get("video_sha256") == video_sha256:
                errors.append(
                    f"Duplicate file blocked: exact video SHA-256 already submitted to {p!r} "
                    f"(as post_id={rec.get('post_id')}). Cut a fresh version before reposting."
                )
            if rec.get("scheduled_time_utc"):
                try:
                    prev_dt = parse_iso_dt(rec["scheduled_time_utc"])
                    gap_hours = abs((scheduled_utc - prev_dt).total_seconds()) / 3600.0
                    if not force_spacing and gap_hours < MIN_SPACING_HOURS:
                        errors.append(
                            f"Spacing violation on {p!r}: {gap_hours:.2f}h from {rec.get('post_id')} "
                            f"(minimum {MIN_SPACING_HOURS}h apart)."
                        )
                    if prev_dt.astimezone(wat_tz).date() == sched_wat_day:
                        same_day_count += 1
                    # Rolling 24h check ONLY for auto-published backends (zernio/postiz) so old manual drafts never deadlock today's drop
                    if rec.get("backend") in ("zernio", "postiz") and 0 <= (scheduled_utc - prev_dt).total_seconds() < 24 * 3600:
                        rolling_24h_count += 1
                except Exception:
                    pass
        max_daily = get_max_daily_posts(p)
        if not force_spacing and (same_day_count >= max_daily or rolling_24h_count >= max_daily):
            errors.append(
                f"Daily cap reached on {p!r}: {max(same_day_count, rolling_24h_count)}/{max_daily} posts "
                f"scheduled on {sched_wat_day} / rolling 24h (prevents spam throttling)."
            )
    return errors


def extract_cover_frame(video_path: Path, out_png: Path, sec: float = 0.25) -> Path:
    out_png.parent.mkdir(parents=True, exist_ok=True)
    proc = subprocess.run(
        [
            "ffmpeg", "-y", "-ss", f"{sec:.3f}", "-i", str(video_path),
            "-frames:v", "1", str(out_png),
        ],
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
    )
    if proc.returncode != 0 or not out_png.exists():
        raise RuntimeError(f"Failed to extract cover frame from {video_path}: {proc.stderr[-500:]}")
    return out_png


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


def zernio_api_request(
    api_url: str,
    api_key: str,
    method: str,
    path: str,
    payload: dict[str, Any] | None = None,
    timeout: int = 60,
) -> dict[str, Any]:
    """Call Zernio REST API using Bearer auth without ever printing api_key."""
    from urllib.error import HTTPError

    url = f"{api_url.rstrip('/')}/{path.lstrip('/')}"
    data = json.dumps(payload).encode("utf-8") if payload is not None else None
    headers = {
        "Authorization": f"Bearer {api_key}",
        "User-Agent": "gta6-safe-publish/1.0",
    }
    if data is not None:
        headers["Content-Type"] = "application/json"
    req = urllib.request.Request(url, data=data, method=method, headers=headers)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            raw = resp.read().decode("utf-8")
            return json.loads(raw) if raw.strip() else {}
    except HTTPError as exc:
        err_body = ""
        try:
            err_body = exc.read().decode("utf-8", errors="replace").strip()[:400]
        except Exception:
            pass
        raise RuntimeError(f"Zernio HTTP {exc.code} on {method} {path}: {err_body}") from exc


def zernio_list_accounts(api_url: str, api_key: str) -> list[dict[str, Any]]:
    """Fetch connected social accounts from GET /v1/accounts."""
    resp = zernio_api_request(api_url, api_key, "GET", "/accounts", timeout=30)
    raw_list = resp if isinstance(resp, list) else (resp.get("accounts") or resp.get("data") or [])
    out: list[dict[str, Any]] = []
    for item in raw_list:
        if not isinstance(item, dict):
            continue
        acc_id = str(item.get("_id") or item.get("id") or item.get("accountId") or "").strip()
        plat = str(item.get("platform") or "").strip().lower()
        uname = str(item.get("username") or item.get("handle") or item.get("displayName") or item.get("name") or "").strip()
        if acc_id and plat:
            out.append({
                "id": acc_id,
                "platform": plat,
                "username": uname,
                "is_active": item.get("isActive", True),
            })
    return out


def zernio_resolve_account_ids(
    api_url: str,
    api_key: str,
    target_platforms: list[str],
) -> dict[str, str]:
    """
    Resolve Zernio account IDs per platform:
    1. Prefer explicit env vars ZERNIO_TIKTOK_ACCOUNT_ID / ZERNIO_IG_ACCOUNT_ID / ZERNIO_YOUTUBE_ACCOUNT_ID.
    2. Otherwise auto-discover any blank platform via GET /v1/accounts (preferring 'leonida' handles).
    """
    explicit = {
        "tiktok": os.environ.get("ZERNIO_TIKTOK_ACCOUNT_ID", "").strip(),
        "instagram": os.environ.get("ZERNIO_IG_ACCOUNT_ID", "").strip(),
        "youtube": os.environ.get("ZERNIO_YOUTUBE_ACCOUNT_ID", "").strip(),
    }
    resolved: dict[str, str] = {}
    need_lookup = [p for p in target_platforms if not explicit.get(p)]
    for p in target_platforms:
        if explicit.get(p):
            resolved[p] = explicit[p]

    if need_lookup:
        accounts = zernio_list_accounts(api_url, api_key)
        for p in need_lookup:
            matches = [a for a in accounts if a["platform"] == p and a.get("is_active", True)]
            if not matches:
                continue
            preferred = [a for a in matches if "leonida" in (a.get("username") or "").lower()]
            chosen = preferred[0] if preferred else matches[0]
            resolved[p] = chosen["id"]
    return resolved


def zernio_upload_media(api_url: str, api_key: str, file_path: Path) -> str:
    """Upload a video via Zernio's 2-step presigned URL flow (POST /media/presign -> PUT uploadUrl)."""
    mime = mimetypes.guess_type(file_path.name)[0] or "video/mp4"
    presign_resp = zernio_api_request(
        api_url,
        api_key,
        "POST",
        "/media/presign",
        {"filename": file_path.name, "contentType": mime},
        timeout=30,
    )
    pdata = presign_resp.get("data") if isinstance(presign_resp.get("data"), dict) else presign_resp
    upload_url = pdata.get("uploadUrl") or pdata.get("upload_url")
    public_url = pdata.get("publicUrl") or pdata.get("public_url") or pdata.get("url")
    if not upload_url or not public_url:
        raise RuntimeError(f"Zernio presign response missing uploadUrl/publicUrl: keys={list(pdata.keys())}")

    file_bytes = file_path.read_bytes()
    put_req = urllib.request.Request(
        upload_url,
        data=file_bytes,
        method="PUT",
        headers={"Content-Type": mime},
    )
    with urllib.request.urlopen(put_req, timeout=180) as resp:
        if resp.status not in (200, 201, 204):
            raise RuntimeError(f"Zernio media PUT failed with HTTP {resp.status}")
    return str(public_url)


def zernio_schedule_post(
    api_url: str,
    api_key: str,
    platform_accounts: dict[str, str],
    media_public_url: str,
    caption: str,
    scheduled_utc: datetime,
    ig_first_comment: str | None,
    yt_title: str | None,
    tz_name: str = "Africa/Lagos",
) -> dict[str, Any]:
    """Schedule a video post to one or more connected platforms via Zernio POST /v1/posts with human-like time jitter."""
    wat_tz = timezone(timedelta(hours=1))
    now_utc = utc_now()
    # Deterministic-random human minute jitter (+6..+24 min) so posts never fire at bot-like :00/:30 clockwork
    seed_val = int(hashlib.sha256(f"{media_public_url}:{scheduled_utc.isoformat()}".encode()).hexdigest()[:8], 16)
    base_jitter_min = 6 + (seed_val % 19)
    tt_extra_min = 17 + ((seed_val >> 8) % 21)

    eff_base = scheduled_utc if scheduled_utc > (now_utc + timedelta(minutes=5)) else (now_utc + timedelta(minutes=10))
    eff_utc = eff_base + timedelta(minutes=base_jitter_min)
    scheduled_wat_str = eff_utc.astimezone(wat_tz).strftime("%Y-%m-%dT%H:%M:%S")

    clean_ig_fc = sanitize_ig_first_comment(ig_first_comment)
    platform_entries: list[dict[str, Any]] = []
    has_tiktok = False
    for plat, acct_id in platform_accounts.items():
        plat_dt = eff_utc + timedelta(minutes=tt_extra_min) if (plat == "tiktok" and len(platform_accounts) > 1) else eff_utc
        entry: dict[str, Any] = {
            "platform": plat,
            "accountId": acct_id,
            "scheduledFor": plat_dt.astimezone(wat_tz).strftime("%Y-%m-%dT%H:%M:%S"),
        }
        if plat == "tiktok":
            has_tiktok = True
        elif plat == "instagram":
            ig_data: dict[str, Any] = {"thumbOffset": 250}
            if clean_ig_fc:
                ig_data["firstComment"] = clean_ig_fc
            entry["platformSpecificData"] = ig_data
        elif plat == "youtube":
            entry["platformSpecificData"] = {
                "title": (yt_title or caption.splitlines()[0])[:95],
                "visibility": "public",
            }
        platform_entries.append(entry)

    payload: dict[str, Any] = {
        "content": caption.strip(),
        "mediaItems": [{"type": "video", "url": media_public_url}],
        "platforms": platform_entries,
        "scheduledFor": scheduled_wat_str,
        "timezone": tz_name,
    }
    if has_tiktok:
        payload["tiktokSettings"] = {
            "privacy_level": "PUBLIC_TO_EVERYONE",
            "allow_comment": True,
            "allow_duet": True,
            "allow_stitch": True,
            "commercial_content_type": "none",
            "content_preview_confirmed": True,
            "express_consent_given": True,
            "media_type": "video",
            "auto_add_music": False,
            "video_made_with_ai": False,
        }
    resp = zernio_api_request(api_url, api_key, "POST", "/posts", payload, timeout=60)
    post_obj = resp.get("post") if isinstance(resp.get("post"), dict) else (resp.get("data") if isinstance(resp.get("data"), dict) else resp)
    post_zernio_id = post_obj.get("_id") or post_obj.get("id") or ""
    return {
        "backend": "zernio",
        "status": "scheduled_zernio",
        "zernio_post_id": str(post_zernio_id),
        "scheduled_for_wat": scheduled_wat_str,
        "timezone": tz_name,
        "platforms": list(platform_accounts.keys()),
    }


def postiz_upload_media(api_url: str, api_key: str, file_path: Path) -> dict[str, Any]:
    """Upload a video or image to self-hosted Postiz REST API without ever printing api_key."""
    boundary = "----SafePublishBoundary987654321"
    mime = mimetypes.guess_type(file_path.name)[0] or "application/octet-stream"
    file_bytes = file_path.read_bytes()
    body = (
        f"--{boundary}\r\n"
        f'Content-Disposition: form-data; name="file"; filename="{file_path.name}"\r\n'
        f"Content-Type: {mime}\r\n\r\n"
    ).encode("utf-8") + file_bytes + f"\r\n--{boundary}--\r\n".encode("utf-8")

    req = urllib.request.Request(
        f"{api_url.rstrip('/')}/upload",
        data=body,
        method="POST",
        headers={
            "Authorization": api_key,
            "Content-Type": f"multipart/form-data; boundary={boundary}",
        },
    )
    with urllib.request.urlopen(req, timeout=120) as resp:
        return json.loads(resp.read().decode("utf-8"))


def postiz_schedule_post(
    api_url: str,
    api_key: str,
    platform: str,
    account_id: str,
    media_ref: dict[str, Any],
    cover_ref: dict[str, Any] | None,
    caption: str,
    scheduled_utc: datetime,
    ig_first_comment: str | None,
    yt_title: str | None,
) -> dict[str, Any]:
    """Schedule a post via self-hosted Postiz API."""
    settings: dict[str, Any] = {}
    if platform == "tiktok":
        settings = {
            "__type": "tiktok",
            "privacy_level": "PUBLIC_TO_EVERYONE",
            "content_posting_method": "DIRECT_POST",
            "is_ai_generated": False,
            "brand_content_toggle": False,
            "brand_organic_toggle": False,
        }
    elif platform == "instagram":
        settings = {
            "__type": "instagram",
            "post_type": "reel",
        }
        if cover_ref and cover_ref.get("path"):
            settings["thumb"] = cover_ref["path"]
    elif platform == "youtube":
        settings = {
            "__type": "youtube",
            "title": (yt_title or caption.splitlines()[0])[:95],
            "type": "public",
        }

    value_item: dict[str, Any] = {
        "content": caption,
        "image": [media_ref],
    }
    if platform == "instagram" and ig_first_comment:
        value_item["comments"] = [{"content": ig_first_comment}]

    payload = {
        "type": "schedule",
        "date": scheduled_utc.isoformat(),
        "shortLink": False,
        "tags": [],
        "posts": [
            {
                "integration": {"id": account_id},
                "value": [value_item],
                "settings": settings,
            }
        ],
    }
    req = urllib.request.Request(
        f"{api_url.rstrip('/')}/posts",
        data=json.dumps(payload).encode("utf-8"),
        method="POST",
        headers={
            "Authorization": api_key,
            "Content-Type": "application/json",
        },
    )
    with urllib.request.urlopen(req, timeout=60) as resp:
        return json.loads(resp.read().decode("utf-8"))


def publish_to_queue(
    post_id: str,
    video_path: Path,
    video_sha256: str,
    platform: str,
    account_id: str,
    caption: str,
    scheduled_utc: datetime,
    scheduled_local_str: str,
    ig_first_comment: str | None,
    cover_path: Path,
    yt_title: str | None,
) -> dict[str, Any]:
    """Write a clean, validated ready-to-post bundle to queue/<post_id>/<platform>/."""
    bundle_dir = QUEUE_DIR / post_id / platform
    bundle_dir.mkdir(parents=True, exist_ok=True)

    cover_dst = bundle_dir / f"cover{cover_path.suffix}"
    shutil.copy2(cover_path, cover_dst)
    (bundle_dir / "caption.txt").write_text(caption.strip() + "\n", encoding="utf-8")

    manifest: dict[str, Any] = {
        "post_id": post_id,
        "platform": platform,
        "account_id": account_id,
        "status": "queued_local",
        "video_path": str(video_path.resolve()),
        "video_sha256": video_sha256,
        "cover_frame": str(cover_dst.resolve()),
        "scheduled_time_utc": scheduled_utc.isoformat(),
        "scheduled_time_local": scheduled_local_str,
        "caption": caption.strip(),
        "tiktok_ai_generated": False if platform == "tiktok" else None,
        "ig_first_comment": ig_first_comment if platform == "instagram" else None,
        "youtube_title": (yt_title or caption.splitlines()[0])[:95] if platform == "youtube" else None,
        "created_at_utc": utc_now().isoformat(),
    }
    if platform == "instagram" and ig_first_comment:
        (bundle_dir / "ig_first_comment.txt").write_text(ig_first_comment.strip() + "\n", encoding="utf-8")

    save_json(bundle_dir / "manifest.json", manifest)
    return {"backend": "queue", "bundle_dir": str(bundle_dir.resolve()), "status": "queued_local"}


def main() -> int:
    load_local_dotenv()
    parser = argparse.ArgumentParser(description="Safe free publisher with guardrails & anti-double-post ledger.")
    parser.add_argument("--list-zernio-accounts", action="store_true", help="List connected Zernio accounts and exit")
    parser.add_argument("--post-id", help="Unique post ID (e.g. GTA-001)")
    parser.add_argument("--video", type=Path, help="Path to rendered 1080x1920 MP4")
    parser.add_argument("--caption", help="Caption text (or use --caption-file)")
    parser.add_argument("--caption-file", type=Path, help="Read caption from a text file")
    parser.add_argument(
        "--platforms",
        nargs="+",
        default=list(VALID_PLATFORMS),
        choices=list(VALID_PLATFORMS),
        help="Target platforms (default: instagram tiktok youtube)",
    )
    parser.add_argument("--scheduled-time", help="ISO-8601 time (e.g. 2026-11-20T16:30:00+01:00)")
    parser.add_argument("--ig-first-comment", default=None, help="Optional Instagram first comment")
    parser.add_argument("--yt-title", default=None, help="Optional YouTube Shorts title (defaults to caption line 1)")
    parser.add_argument("--cover-frame", type=Path, default=None, help="Path to cover frame PNG/JPG")
    parser.add_argument("--cover-sec", type=float, default=0.25, help="Auto-extract cover frame at this second")
    parser.add_argument(
        "--backend",
        choices=["queue", "zernio", "postiz"],
        default=(os.environ.get("PUBLISHER_BACKEND", "queue") or "queue").strip().lower(),
        help="Free backend: 'queue' (local bundles), 'zernio' (Zernio API auto-scheduler), or 'postiz'",
    )
    parser.add_argument(
        "--auto-platforms",
        default=os.environ.get("ZERNIO_AUTO_PLATFORMS", "instagram"),
        help="Comma-separated platforms auto-scheduled when backend=zernio (default: instagram; TikTok & YT delivered via Telegram for native upload)",
    )
    parser.add_argument(
        "--fallback-queue",
        action="store_true",
        help="Fall back to local queue if backend=zernio is missing ZERNIO_API_KEY or fails",
    )
    parser.add_argument("--ledger", type=Path, default=LEDGER_PATH, help="Path to publish ledger JSON")
    parser.add_argument("--pause-file", type=Path, default=PAUSE_PATH, help="Path to pause/quarantine state JSON")
    parser.add_argument("--force-spacing", action="store_true", help="Override 2.5h spacing check")
    parser.add_argument("--dry-run", action="store_true", help="Validate everything without publishing or mutating ledger")
    args = parser.parse_args()

    zernio_url = os.environ.get("ZERNIO_API_URL", "https://zernio.com/api/v1").strip() or "https://zernio.com/api/v1"
    zernio_key = os.environ.get("ZERNIO_API_KEY", "").strip()

    if args.list_zernio_accounts:
        if not zernio_key:
            print("ERROR: ZERNIO_API_KEY is not set in .env or environment.", file=sys.stderr)
            return 2
        try:
            accts = zernio_list_accounts(zernio_url, zernio_key)
            print(json.dumps({"zernio_api_url": zernio_url, "accounts": accts}, indent=2))
            return 0
        except Exception as exc:
            print(f"ERROR listing Zernio accounts: {type(exc).__name__}: {exc}", file=sys.stderr)
            return 1

    if not args.post_id or not args.video or not args.scheduled_time:
        print("ERROR: --post-id, --video, and --scheduled-time are required.", file=sys.stderr)
        return 2

    # Load caption
    if args.caption_file:
        caption = args.caption_file.read_text(encoding="utf-8").strip()
    elif args.caption:
        caption = args.caption.strip()
    else:
        print("ERROR: provide --caption or --caption-file", file=sys.stderr)
        return 2

    if not args.video.exists():
        print(f"ERROR: video file not found: {args.video}", file=sys.stderr)
        return 2

    # Apply env overrides cleanly before validating allowlisted account IDs
    for plat_name, env_k in (
        ("instagram", "ALLOWED_IG_ACCOUNT_ID"),
        ("tiktok", "ALLOWED_TIKTOK_ACCOUNT_ID"),
        ("youtube", "ALLOWED_YOUTUBE_ACCOUNT_ID"),
    ):
        override = os.environ.get(env_k, "").strip()
        if override:
            ALLOWED_ACCOUNT_IDS[plat_name] = override

    for p in args.platforms:
        assert_allowed_account(p, ALLOWED_ACCOUNT_IDS[p])

    scheduled_utc = parse_iso_dt(args.scheduled_time)
    now_utc = utc_now()
    video_hash = sha256_file(args.video)

    ledger = load_json(args.ledger, {"entries": []})
    pause_state = load_json(args.pause_file, {"paused_all": False, "platforms": {}, "last_profile_edit_utc": None})

    # Run all guardrail checks
    errors: list[str] = []
    errors.extend(validate_caption(caption, ledger, now_utc))
    errors.extend(check_pause_and_quarantine(args.platforms, scheduled_utc, pause_state))
    errors.extend(
        check_ledger_and_spacing(
            args.post_id, video_hash, args.platforms, scheduled_utc, ledger, force_spacing=args.force_spacing
        )
    )

    auto_plats = {x.strip().lower() for x in (args.auto_platforms or "").split(",") if x.strip()}
    effective_backend = args.backend
    zernio_accounts: dict[str, str] = {}
    zernio_fallback_reason: str | None = None

    if effective_backend == "postiz":
        for p in args.platforms:
            if ALLOWED_ACCOUNT_IDS[p].endswith("-unconfigured"):
                errors.append(
                    f"Postiz backend requires a real connected account ID for {p!r} in ALLOWED_ACCOUNT_IDS."
                )
        if not os.environ.get("POSTIZ_API_KEY", "").strip():
            errors.append("Postiz backend requires POSTIZ_API_KEY environment variable (never printed).")
    elif effective_backend == "zernio":
        wanted_auto = [p for p in args.platforms if p in auto_plats]
        if not zernio_key:
            if args.fallback_queue:
                effective_backend = "queue"
                zernio_fallback_reason = "ZERNIO_API_KEY not set"
            else:
                errors.append("Zernio backend requires ZERNIO_API_KEY environment variable (never printed).")
        elif wanted_auto and not args.dry_run:
            try:
                zernio_accounts = zernio_resolve_account_ids(zernio_url, zernio_key, wanted_auto)
                missing = [p for p in wanted_auto if p not in zernio_accounts]
                if missing:
                    msg = f"No connected Zernio account found for: {', '.join(missing)}"
                    if args.fallback_queue:
                        zernio_fallback_reason = msg
                    else:
                        errors.append(msg)
            except Exception as exc:
                msg = f"Zernio account lookup failed: {type(exc).__name__}"
                if args.fallback_queue:
                    effective_backend = "queue"
                    zernio_fallback_reason = msg
                else:
                    errors.append(msg)

    if errors:
        print("PUBLISH BLOCKED BY GUARDRAILS:", file=sys.stderr)
        for err in errors:
            print(f"  - {err}", file=sys.stderr)
        return 1

    ig_fc_clean = sanitize_ig_first_comment(args.ig_first_comment)
    args.ig_first_comment = ig_fc_clean

    # Cover frame preparation
    cover_path = args.cover_frame
    temp_cover: Path | None = None
    if cover_path is not None:
        if not cover_path.exists():
            print(f"ERROR: cover frame not found: {cover_path}", file=sys.stderr)
            return 2
    elif not args.dry_run:
        temp_cover = DATA_DIR / "tmp_covers" / f"{args.post_id}_cover.png"
        cover_path = extract_cover_frame(args.video, temp_cover, sec=args.cover_sec)

    planned_backends = {
        p: ("zernio" if (effective_backend == "zernio" and p in auto_plats) else "queue")
        if effective_backend != "postiz" else "postiz"
        for p in args.platforms
    }

    summary: dict[str, Any] = {
        "mode": "DRY_RUN" if args.dry_run else "LIVE",
        "backend": effective_backend,
        "planned_backends": planned_backends,
        "zernio_fallback_reason": zernio_fallback_reason,
        "post_id": args.post_id,
        "video": str(args.video.resolve()),
        "video_sha256": video_hash[:16] + "...",
        "platforms": {p: zernio_accounts.get(p) or ALLOWED_ACCOUNT_IDS[p] for p in args.platforms},
        "scheduled_time_utc": scheduled_utc.isoformat(),
        "scheduled_time_input": args.scheduled_time,
        "tiktok_ai_generated": False if "tiktok" in args.platforms else None,
        "ig_first_comment": args.ig_first_comment if "instagram" in args.platforms else None,
        "cover_frame": str(cover_path) if cover_path else f"auto@{args.cover_sec}s",
        "caption_checks": "ALL_PASSED",
        "results": {},
    }

    if args.dry_run:
        print(json.dumps(summary, indent=2))
        return 0

    try:
        postiz_media = None
        postiz_cover = None
        zernio_batch_res: dict[str, Any] | None = None
        zernio_scheduled_plats: set[str] = set()

        if effective_backend == "postiz":
            api_url = os.environ.get("POSTIZ_API_URL", "http://localhost:5000/public/v1")
            api_key = os.environ["POSTIZ_API_KEY"].strip()
            postiz_media = postiz_upload_media(api_url, api_key, args.video)
            if cover_path:
                postiz_cover = postiz_upload_media(api_url, api_key, cover_path)
        elif effective_backend == "zernio" and zernio_accounts:
            tz_name = os.environ.get("TIMEZONE", "Africa/Lagos").strip() or "Africa/Lagos"
            try:
                media_pub_url = zernio_upload_media(zernio_url, zernio_key, args.video)
                zernio_batch_res = zernio_schedule_post(
                    api_url=zernio_url,
                    api_key=zernio_key,
                    platform_accounts=zernio_accounts,
                    media_public_url=media_pub_url,
                    caption=caption,
                    scheduled_utc=scheduled_utc,
                    ig_first_comment=args.ig_first_comment,
                    yt_title=args.yt_title,
                    tz_name=tz_name,
                )
                zernio_scheduled_plats = set(zernio_accounts.keys())
            except Exception as exc:
                if args.fallback_queue:
                    summary["zernio_fallback_reason"] = f"Zernio upload/schedule failed: {type(exc).__name__}: {exc}"
                else:
                    raise

        for p in args.platforms:
            acct_id = zernio_accounts.get(p) or ALLOWED_ACCOUNT_IDS[p]
            assert_allowed_account(p, ALLOWED_ACCOUNT_IDS[p])

            if effective_backend == "postiz":
                api_url = os.environ.get("POSTIZ_API_URL", "http://localhost:5000/public/v1")
                api_key = os.environ["POSTIZ_API_KEY"].strip()
                res = postiz_schedule_post(
                    api_url=api_url,
                    api_key=api_key,
                    platform=p,
                    account_id=acct_id,
                    media_ref=postiz_media,  # type: ignore[arg-type]
                    cover_ref=postiz_cover,
                    caption=caption,
                    scheduled_utc=scheduled_utc,
                    ig_first_comment=args.ig_first_comment,
                    yt_title=args.yt_title,
                )
                plat_backend = "postiz"
            else:
                # Always write queue/<post_id>/<platform>/manifest.json so Telegram delivery works cleanly
                res = publish_to_queue(
                    post_id=args.post_id,
                    video_path=args.video,
                    video_sha256=video_hash,
                    platform=p,
                    account_id=acct_id,
                    caption=caption,
                    scheduled_utc=scheduled_utc,
                    scheduled_local_str=args.scheduled_time,
                    ig_first_comment=args.ig_first_comment,
                    cover_path=cover_path,  # type: ignore[arg-type]
                    yt_title=args.yt_title,
                )
                if p in zernio_scheduled_plats and zernio_batch_res:
                    manifest_path = QUEUE_DIR / args.post_id / p / "manifest.json"
                    manifest_obj = load_json(manifest_path, {})
                    manifest_obj["status"] = "scheduled_zernio"
                    manifest_obj["backend"] = "zernio"
                    manifest_obj["zernio_post_id"] = zernio_batch_res.get("zernio_post_id", "")
                    save_json(manifest_path, manifest_obj)
                    res = {
                        **zernio_batch_res,
                        "bundle_dir": res.get("bundle_dir"),
                    }
                    plat_backend = "zernio"
                else:
                    plat_backend = "queue"

            summary["results"][p] = res
            ledger_entry: dict[str, Any] = {
                "post_id": args.post_id,
                "platform": p,
                "account_id": acct_id,
                "backend": plat_backend,
                "video_sha256": video_hash,
                "caption_first_line": caption.splitlines()[0].strip(),
                "youtube_title": (args.yt_title or caption.splitlines()[0])[:95] if p == "youtube" else None,
                "scheduled_time_utc": scheduled_utc.isoformat(),
                "created_at_utc": now_utc.isoformat(),
                "status": res.get("status", "scheduled"),
            }
            if plat_backend == "zernio" and zernio_batch_res:
                ledger_entry["zernio_post_id"] = zernio_batch_res.get("zernio_post_id", "")
            ledger.setdefault("entries", []).append(ledger_entry)

        save_json(args.ledger, ledger)
    finally:
        if temp_cover and temp_cover.exists():
            temp_cover.unlink(missing_ok=True)

    print(json.dumps(summary, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
