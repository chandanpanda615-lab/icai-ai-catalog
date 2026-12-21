#!/usr/bin/env python3
"""Pull free YouTube auto-captions (en/hi) via yt-dlp for Hackathon videos missing written text.

Saves every transcript row-by-row to SQLite table `video_transcripts`.
Skips already-fetched IDs on resume.
"""

from __future__ import annotations

import argparse
import re
import sqlite3
import subprocess
import tempfile
import time
from datetime import datetime, timezone
from pathlib import Path

DB_PATH = Path("/Users/souravkhandelwal/Documents/icai-ai-catalog/icai_ai.db")


def init_table(conn: sqlite3.Connection) -> None:
    conn.executescript(
        """
        CREATE TABLE IF NOT EXISTS video_transcripts (
            youtube_id TEXT PRIMARY KEY,
            title TEXT,
            url TEXT,
            lang TEXT,
            transcript_text TEXT,
            char_count INTEGER,
            status TEXT,
            fetched_at TEXT
        );
        """
    )
    conn.commit()


def clean_vtt(vtt_text: str) -> str:
    # Remove WEBVTT header, timestamps, positioning tags, and consecutive duplicate lines
    lines = []
    prev = ""
    for raw in vtt_text.splitlines():
        s = raw.strip()
        if not s or s.startswith("WEBVTT") or s.startswith("Kind:") or s.startswith("Language:"):
            continue
        if "-->" in s or re.fullmatch(r"\d+", s):
            continue
        s = re.sub(r"<[^>]+>", "", s)
        s = re.sub(r"\s+", " ", s).strip()
        if not s or s == prev:
            continue
        # Also skip if current line is a prefix/suffix repeat from rolling captions
        if prev and s.startswith(prev):
            lines[-1] = s
            prev = s
            continue
        lines.append(s)
        prev = s
    return " ".join(lines)


def fetch_caption(yt_id: str, url: str) -> tuple[str, str, str]:
    """Return (status, lang, clean_text)."""
    with tempfile.TemporaryDirectory(prefix="ytcap_") as td:
        out_tpl = str(Path(td) / "%(id)s.%(ext)s")
        cmd = [
            "uvx",
            "yt-dlp",
            "--skip-download",
            "--write-sub",
            "--write-auto-sub",
            "--sub-lang",
            "en-orig,en,hi-orig,hi",
            "--sub-format",
            "vtt",
            "--no-warnings",
            "--quiet",
            "-o",
            out_tpl,
            url,
        ]
        try:
            proc = subprocess.run(cmd, capture_output=True, text=True, timeout=45)
        except subprocess.TimeoutExpired:
            return "timeout", "", ""

        vtts = sorted(Path(td).glob("*.vtt"))
        if not vtts:
            err = (proc.stderr or "").strip()
            if "429" in err or "Too Many Requests" in err:
                return "rate_limited", "", ""
            return "no_captions", "", ""

        # Prefer English over Hindi
        chosen = vtts[0]
        for p in vtts:
            if ".en-orig." in p.name or ".en." in p.name:
                chosen = p
                break
        m = re.search(r"\.([a-z]{2}(?:-orig)?)\.vtt$", chosen.name)
        lang = m.group(1) if m else "unknown"
        text = clean_vtt(chosen.read_text(encoding="utf-8", errors="ignore"))
        if len(text) < 50:
            return "empty_captions", lang, text
        return "ok", lang, text


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--sleep", type=float, default=1.5)
    args = ap.parse_args()

    conn = sqlite3.connect(DB_PATH)
    init_table(conn)

    sql = """
        WITH all_hack AS (
            SELECT youtube_id, title, youtube_url AS url
            FROM portal_videos WHERE youtube_id IS NOT NULL
            UNION
            SELECT youtube_id, title, url
            FROM youtube_channel WHERE is_hackathon_match = 1
        ),
        dedup AS (
            SELECT youtube_id, MIN(title) AS title, MIN(url) AS url
            FROM all_hack
            GROUP BY youtube_id
        )
        SELECT d.youtube_id, d.title, d.url
        FROM dedup d
        WHERE d.youtube_id NOT IN (SELECT youtube_id FROM portal_usecases WHERE youtube_id IS NOT NULL)
          AND d.youtube_id NOT IN (SELECT youtube_id FROM video_transcripts WHERE status = 'ok')
        ORDER BY d.youtube_id
    """
    if args.limit > 0:
        sql += f" LIMIT {args.limit}"
    todo = conn.execute(sql).fetchall()
    print(f"Pending YouTube caption pulls: {len(todo)}", flush=True)
    if not todo:
        conn.close()
        return

    ok = 0
    no_cap = 0
    rate_lim = 0
    t0 = time.time()

    for i, (yt_id, title, url) in enumerate(todo, 1):
        status, lang, text = fetch_caption(yt_id, url)
        now = datetime.now(timezone.utc).isoformat()
        conn.execute(
            """
            INSERT OR REPLACE INTO video_transcripts
                (youtube_id, title, url, lang, transcript_text, char_count, status, fetched_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (yt_id, title, url, lang, text, len(text), status, now),
        )
        conn.commit()
        if status == "ok":
            ok += 1
        elif status == "rate_limited":
            rate_lim += 1
            print(f"  [429] Rate limited on {yt_id}; pausing 20s...", flush=True)
            time.sleep(20)
            if rate_lim >= 5:
                print("  [STOP] Too many 429s; stopping cleanly with progress saved.", flush=True)
                break
        else:
            no_cap += 1

        if i % 10 == 0 or i == len(todo) or args.limit <= 10:
            print(
                f"  [{i}/{len(todo)}] {yt_id} -> {status} ({lang}, {len(text)} chars) | "
                f"ok={ok} no_cap={no_cap} 429={rate_lim} | {time.time()-t0:.1f}s",
                flush=True,
            )
        if i < len(todo):
            time.sleep(args.sleep)

    print(f"\nDONE in {time.time()-t0:.1f}s | ok={ok} no_cap={no_cap} 429={rate_lim}")
    conn.close()


if __name__ == "__main__":
    main()
