#!/usr/bin/env python3
"""Stage 2B: Load @theicai YouTube metadata into SQLite and compute exact AI video coverage."""

from __future__ import annotations

import json
import re
import sqlite3
from pathlib import Path

BASE_DIR = Path("/Users/souravkhandelwal/Documents/icai-ai-catalog")
DB_PATH = BASE_DIR / "icai_ai.db"
JSONL_PATH = BASE_DIR / "raw/theicai_videos.jsonl"

# Broad AI / Hackathon / Use Case regex (case-insensitive)
AI_RE = re.compile(
    r"(?:"
    r"hackathon"
    r"|\buse\s*case\b|\buse\s*cases\b|\buc\s*[-–—:#]?\s*\d+"
    r"|\bgenerative\s*ai\b|\bgen\s*ai\b|\bchatgpt\b|\bcopilot\b|\bca\s*gpt\b"
    r"|\bartificial\s+intelligence\b|\baica\b|\bai\s+in\s+icai\b|\bai\s+for\s+ca"
    r"|\bai\s+innovation\b|\bai\s+tool|\bai\s+agent|\bagentic\b|\bllm\b"
    r"|\bautomation\b|\bprompt\s+engineering\b"
    r"|(?:^|[^a-z])ai(?:[^a-z]|$)"
    r")",
    re.I,
)

# False-positive guard for standalone "ai" (e.g., "AI" in Hindi/other words or unrelated)
# Actually standalone \bai\b in English titles on @theicai is almost always AI, let's check!
STRICT_HACKATHON_RE = re.compile(
    r"(?:hackathon|\buse\s*case|\buc\s*[-–—:#]?\s*\d+|\bsemi\s*-?\s*final|\bgrand\s*finale|\bqualifier)",
    re.I,
)


def norm_title(s: str) -> str:
    s = s.lower()
    s = re.sub(r"[^a-z0-9]+", " ", s)
    return re.sub(r"\s+", " ", s).strip()


def main() -> None:
    conn = sqlite3.connect(DB_PATH)
    conn.executescript(
        """
        CREATE TABLE IF NOT EXISTS youtube_channel (
            youtube_id TEXT PRIMARY KEY,
            title TEXT,
            url TEXT,
            duration REAL,
            view_count INTEGER,
            is_ai_match INTEGER,
            is_hackathon_match INTEGER
        );
        """
    )

    rows = []
    with JSONL_PATH.open("r", encoding="utf-8", errors="ignore") as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            obj = json.loads(line)
            yt_id = obj.get("id")
            title = obj.get("title") or ""
            url = f"https://www.youtube.com/watch?v={yt_id}" if yt_id else None
            duration = obj.get("duration")
            views = obj.get("view_count")
            is_ai = 1 if AI_RE.search(title) else 0
            is_hack = 1 if (is_ai and STRICT_HACKATHON_RE.search(title)) else 0
            rows.append((yt_id, title, url, duration, views, is_ai, is_hack))

    conn.executemany(
        """
        INSERT INTO youtube_channel
            (youtube_id, title, url, duration, view_count, is_ai_match, is_hackathon_match)
        VALUES (?, ?, ?, ?, ?, ?, ?)
        ON CONFLICT(youtube_id) DO UPDATE SET
            title=excluded.title,
            url=excluded.url,
            duration=excluded.duration,
            view_count=excluded.view_count,
            is_ai_match=excluded.is_ai_match,
            is_hackathon_match=excluded.is_hackathon_match
        """,
        rows,
    )
    conn.commit()

    cur = conn.cursor()
    total_yt = cur.execute("SELECT COUNT(*) FROM youtube_channel").fetchone()[0]
    ai_yt = cur.execute("SELECT COUNT(*) FROM youtube_channel WHERE is_ai_match = 1").fetchone()[0]
    hack_yt = cur.execute("SELECT COUNT(*) FROM youtube_channel WHERE is_hackathon_match = 1").fetchone()[0]

    portal_vid_ids = {
        r[0] for r in cur.execute("SELECT youtube_id FROM portal_videos WHERE youtube_id IS NOT NULL")
    }
    portal_uc_ids = {
        r[0] for r in cur.execute("SELECT youtube_id FROM portal_usecases WHERE youtube_id IS NOT NULL")
    }
    yt_ai_ids = {
        r[0] for r in cur.execute("SELECT youtube_id FROM youtube_channel WHERE is_ai_match = 1")
    }
    yt_hack_ids = {
        r[0] for r in cur.execute("SELECT youtube_id FROM youtube_channel WHERE is_hackathon_match = 1")
    }

    union_all_ai = portal_vid_ids | portal_uc_ids | yt_ai_ids
    extra_on_yt = yt_ai_ids - portal_vid_ids - portal_uc_ids
    extra_hack_on_yt = yt_hack_ids - portal_vid_ids - portal_uc_ids

    print(f"@theicai/videos total:          {total_yt}")
    print(f"@theicai/videos AI-matched:     {ai_yt}")
    print(f"@theicai/videos Hackathon/UC:   {hack_yt}")
    print(f"portal_videos (videos.php):     {len(portal_vid_ids)}")
    print(f"portal_usecases w/ YT link:     {len(portal_uc_ids)} (out of 376 total written use cases)")
    print(f"UNION of all AI YouTube IDs:    {len(union_all_ai)}")
    print(f"  - Extra AI videos on YT not on portal:         {len(extra_on_yt)}")
    print(f"  - Extra Hackathon/UC videos on YT not on portal: {len(extra_hack_on_yt)}")

    print("\nSample 15 extra Hackathon/UC videos on YouTube (not in videos.php/usecases.php):")
    for row in cur.execute(
        f"""
        SELECT youtube_id, duration, title
        FROM youtube_channel
        WHERE is_hackathon_match = 1
          AND youtube_id NOT IN (SELECT youtube_id FROM portal_videos WHERE youtube_id IS NOT NULL)
          AND youtube_id NOT IN (SELECT youtube_id FROM portal_usecases WHERE youtube_id IS NOT NULL)
        LIMIT 15
        """
    ):
        dur = f"{int(row[1]//60)}m{int(row[1]%60):02d}s" if row[1] else "?"
        print(f"  {row[0]} ({dur:>6s}) | {row[2][:85]}")

    print("\nSample 15 non-Hackathon AI videos on YouTube (to check false positives):")
    for row in cur.execute(
        """
        SELECT youtube_id, duration, title
        FROM youtube_channel
        WHERE is_ai_match = 1 AND is_hackathon_match = 0
        LIMIT 15
        """
    ):
        dur = f"{int(row[1]//60)}m{int(row[1]%60):02d}s" if row[1] else "?"
        print(f"  {row[0]} ({dur:>6s}) | {row[2][:85]}")

    # Check how many portal_videos are NOT in youtube_channel (e.g. unlisted or on another channel or /streams)
    not_in_theicai = portal_vid_ids - {
        r[0] for r in cur.execute("SELECT youtube_id FROM youtube_channel")
    }
    print(f"\nportal_videos NOT found in @theicai/videos: {len(not_in_theicai)}")

    conn.close()


if __name__ == "__main__":
    main()
