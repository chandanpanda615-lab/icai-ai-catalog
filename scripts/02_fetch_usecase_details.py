#!/usr/bin/env python3
"""Stage 2A: Fetch all ai.icai.org/usecases_details.php pages and save row-by-row to SQLite."""

from __future__ import annotations

import concurrent.futures
import html as html_mod
import re
import sqlite3
import time
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

DB_PATH = Path("/Users/souravkhandelwal/Documents/icai-ai-catalog/icai_ai.db")
YT_RE = re.compile(
    r"https?://(?:www\.|m\.)?(?:youtu\.be/|youtube\.com/(?:watch\?v=|embed/|live/|shorts/))([A-Za-z0-9_-]{11})"
)
HEADERS = {"User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7)"}


def extract_detail(raw_html: str) -> tuple[str | None, str | None, str]:
    # Extract YouTube link from main body (after </header>)
    pos = raw_html.find("</header>")
    body = raw_html[pos:] if pos != -1 else raw_html
    footer_pos = body.find("<!-- Footer Section Start -->")
    if footer_pos != -1:
        body = body[:footer_pos]

    yt_m = YT_RE.search(body)
    yt_id = yt_m.group(1) if yt_m else None
    yt_url = f"https://www.youtube.com/watch?v={yt_id}" if yt_id else None

    # Extract main written content
    content_start = body.find('class="blog-content')
    if content_start != -1:
        gt = body.find(">", content_start)
        content_html = body[gt + 1 :] if gt != -1 else body[content_start:]
    else:
        content_html = body

    content_html = re.sub(r"<(script|style)[^>]*>.*?</\1>", "", content_html, flags=re.S | re.I)
    content_html = re.sub(r"</?(p|br|li|h[1-6]|div|tr)[^>]*>", "\n", content_html, flags=re.I)
    text = re.sub(r"<[^>]+>", "", content_html)
    text = html_mod.unescape(text)
    lines = [re.sub(r"\s+", " ", ln).strip() for ln in text.splitlines()]
    lines = [ln for ln in lines if ln]
    clean = "\n".join(lines)
    return yt_id, yt_url, clean


def fetch_one(item: tuple[int, str]) -> tuple[int, str | None, str | None, str | None, str | None]:
    uc_id, url = item
    last_err = None
    for attempt in range(3):
        try:
            req = urllib.request.Request(url, headers=HEADERS)
            with urllib.request.urlopen(req, timeout=20) as resp:
                raw = resp.read().decode("utf-8", errors="ignore")
            yt_id, yt_url, clean = extract_detail(raw)
            return uc_id, yt_id, yt_url, clean, None
        except Exception as e:
            last_err = str(e)
            time.sleep(1.5 * (attempt + 1))
    return uc_id, None, None, None, last_err


def main() -> None:
    conn = sqlite3.connect(DB_PATH)
    todo = conn.execute(
        "SELECT usecase_id, detail_url FROM portal_usecases WHERE fetched_at IS NULL ORDER BY usecase_id DESC"
    ).fetchall()
    print(f"Pending usecase detail pages: {len(todo)}")
    if not todo:
        conn.close()
        return

    ok = 0
    err = 0
    t0 = time.time()
    with concurrent.futures.ThreadPoolExecutor(max_workers=6) as ex:
        for i, (uc_id, yt_id, yt_url, clean, error) in enumerate(ex.map(fetch_one, todo), 1):
            if error is None:
                now = datetime.now(timezone.utc).isoformat()
                conn.execute(
                    """
                    UPDATE portal_usecases
                    SET youtube_id = ?, youtube_url = ?, description_text = ?, fetched_at = ?
                    WHERE usecase_id = ?
                    """,
                    (yt_id, yt_url, clean, now, uc_id),
                )
                conn.commit()
                ok += 1
            else:
                err += 1
                print(f"  [ERR] id={uc_id}: {error}")
            if i % 50 == 0 or i == len(todo):
                print(f"  Progress: {i}/{len(todo)} (ok={ok}, err={err}, elapsed={time.time()-t0:.1f}s)", flush=True)

    cur = conn.cursor()
    total = cur.execute("SELECT COUNT(*) FROM portal_usecases").fetchone()[0]
    with_yt = cur.execute("SELECT COUNT(*) FROM portal_usecases WHERE youtube_id IS NOT NULL").fetchone()[0]
    with_desc = cur.execute("SELECT COUNT(*) FROM portal_usecases WHERE LENGTH(COALESCE(description_text, '')) > 100").fetchone()[0]
    avg_len = cur.execute("SELECT AVG(LENGTH(COALESCE(description_text, ''))) FROM portal_usecases WHERE fetched_at IS NOT NULL").fetchone()[0] or 0
    overlap = cur.execute(
        """
        SELECT COUNT(DISTINCT u.youtube_id)
        FROM portal_usecases u
        JOIN portal_videos v ON u.youtube_id = v.youtube_id
        """
    ).fetchone()[0]
    print(f"\nDone in {time.time()-t0:.1f}s:")
    print(f"  Total usecases:        {total}")
    print(f"  With YouTube link:     {with_yt}")
    print(f"  With >100 char text:   {with_desc} (avg {avg_len:.0f} chars)")
    print(f"  Overlap with videos.php (by YT ID): {overlap}")
    conn.close()


if __name__ == "__main__":
    main()
