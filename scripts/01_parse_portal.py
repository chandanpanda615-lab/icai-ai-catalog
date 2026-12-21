#!/usr/bin/env python3
"""Stage 1: Parse cached ai.icai.org videos.html and usecases.html into SQLite."""

import html as html_mod
import re
import sqlite3
from pathlib import Path

BASE_DIR = Path("/Users/souravkhandelwal/Documents/icai-ai-catalog")
RAW_DIR = BASE_DIR / "raw"
DB_PATH = BASE_DIR / "icai_ai.db"


def clean_text(s: str) -> str:
    s = re.sub(r"<[^>]+>", "", s)
    s = html_mod.unescape(s)
    return re.sub(r"\s+", " ", s).strip()


def init_db(conn: sqlite3.Connection) -> None:
    conn.executescript(
        """
        CREATE TABLE IF NOT EXISTS portal_videos (
            portal_id INTEGER PRIMARY KEY,
            youtube_id TEXT,
            youtube_url TEXT,
            title TEXT,
            category TEXT,
            views TEXT,
            published_date TEXT
        );

        CREATE TABLE IF NOT EXISTS portal_usecases (
            usecase_id INTEGER PRIMARY KEY,
            detail_url TEXT,
            title TEXT,
            category TEXT,
            author TEXT,
            views TEXT,
            published_date TEXT,
            youtube_id TEXT,
            youtube_url TEXT,
            description_text TEXT,
            fetched_at TEXT
        );
        """
    )
    conn.commit()


def parse_videos(conn: sqlite3.Connection) -> int:
    raw = (RAW_DIR / "videos.html").read_text(errors="ignore")
    pattern = re.compile(
        r'<a\s+href="video_details\.php\?id=(\d+)">\s*'
        r'<div\s+class="video\s+anim"[^>]*>(.*?)</div>\s*</a>',
        re.S | re.I,
    )
    rows = []
    for m in pattern.finditer(raw):
        portal_id = int(m.group(1))
        block = m.group(2)

        yt_m = re.search(r"i\.ytimg\.com/vi/([A-Za-z0-9_-]{11})/", block)
        yt_id = yt_m.group(1) if yt_m else None
        yt_url = f"https://www.youtube.com/watch?v={yt_id}" if yt_id else None

        cat_m = re.search(r'<div\s+class="video-by[^"]*">(.*?)</div>', block, re.S)
        name_m = re.search(r'<div\s+class="video-name">(.*?)</div>', block, re.S)
        view_m = re.search(
            r'<div\s+class="video-view">(.*?)<span[^>]*></span>(.*?)</div>',
            block,
            re.S,
        )

        category = clean_text(cat_m.group(1)) if cat_m else ""
        title = clean_text(name_m.group(1)) if name_m else ""
        views = clean_text(view_m.group(1)) if view_m else ""
        pub_date = clean_text(view_m.group(2)) if view_m else ""

        rows.append((portal_id, yt_id, yt_url, title, category, views, pub_date))

    conn.executemany(
        """
        INSERT INTO portal_videos
            (portal_id, youtube_id, youtube_url, title, category, views, published_date)
        VALUES (?, ?, ?, ?, ?, ?, ?)
        ON CONFLICT(portal_id) DO UPDATE SET
            youtube_id=excluded.youtube_id,
            youtube_url=excluded.youtube_url,
            title=excluded.title,
            category=excluded.category,
            views=excluded.views,
            published_date=excluded.published_date
        """,
        rows,
    )
    conn.commit()
    return len(rows)


def parse_usecases(conn: sqlite3.Connection) -> int:
    raw = (RAW_DIR / "usecases.html").read_text(errors="ignore")
    pattern = re.compile(
        r'<a\s+href="usecases_details\.php\?id=(\d+)"[^>]*>(.*?)</a>',
        re.S | re.I,
    )
    rows = []
    for m in pattern.finditer(raw):
        uc_id = int(m.group(1))
        block = m.group(2)

        tag_m = re.search(r'<span\s+class="tag-news">(.*?)</span>', block, re.S)
        name_m = re.search(r'<h4\s+class="name">(.*?)</h4>', block, re.S)
        desc_m = re.search(r'<p\s+class="desc">(.*?)<', block, re.S)
        date_m = re.search(r'<span\s+class="date"[^>]*>(.*?)</span>', block, re.S)
        view_m = re.search(r'<span\s+class="video-view[^"]*">(.*?)</span>', block, re.S)

        category = clean_text(tag_m.group(1)) if tag_m else ""
        title = clean_text(name_m.group(1)) if name_m else ""
        author = clean_text(desc_m.group(1)) if desc_m else ""
        author = re.sub(r"^Author:\s*", "", author, flags=re.I)
        pub_date = clean_text(date_m.group(1)) if date_m else ""
        views = clean_text(view_m.group(1)) if view_m else ""
        detail_url = f"https://ai.icai.org/usecases_details.php?id={uc_id}"

        rows.append((uc_id, detail_url, title, category, author, views, pub_date))

    conn.executemany(
        """
        INSERT INTO portal_usecases
            (usecase_id, detail_url, title, category, author, views, published_date)
        VALUES (?, ?, ?, ?, ?, ?, ?)
        ON CONFLICT(usecase_id) DO UPDATE SET
            detail_url=excluded.detail_url,
            title=excluded.title,
            category=excluded.category,
            author=excluded.author,
            views=excluded.views,
            published_date=excluded.published_date
        """,
        rows,
    )
    conn.commit()
    return len(rows)


def main() -> None:
    conn = sqlite3.connect(DB_PATH)
    init_db(conn)
    n_vid = parse_videos(conn)
    n_uc = parse_usecases(conn)

    cur = conn.cursor()
    distinct_yt = cur.execute(
        "SELECT COUNT(DISTINCT youtube_id) FROM portal_videos WHERE youtube_id IS NOT NULL"
    ).fetchone()[0]
    missing_yt = cur.execute(
        "SELECT COUNT(*) FROM portal_videos WHERE youtube_id IS NULL"
    ).fetchone()[0]
    hack_vids = cur.execute(
        "SELECT COUNT(*) FROM portal_videos WHERE title LIKE '%Hackathon%' OR title LIKE '%UC %' OR title LIKE '%Use Case%'"
    ).fetchone()[0]

    print(f"DB saved: {DB_PATH}")
    print(f"portal_videos parsed:   {n_vid} (distinct YouTube IDs: {distinct_yt}, missing YT ID: {missing_yt})")
    print(f"  - Hackathon/UC titles: {hack_vids}")
    print(f"portal_usecases parsed: {n_uc}")

    print("\nTop 10 video categories:")
    for cat, cnt in cur.execute(
        "SELECT category, COUNT(*) FROM portal_videos GROUP BY category ORDER BY COUNT(*) DESC LIMIT 10"
    ):
        print(f"  {cnt:4d}  {cat}")

    print("\nTop 10 usecase categories:")
    for cat, cnt in cur.execute(
        "SELECT category, COUNT(*) FROM portal_usecases GROUP BY category ORDER BY COUNT(*) DESC LIMIT 10"
    ):
        print(f"  {cnt:4d}  {cat}")

    print("\nSample 5 latest usecases:")
    for row in cur.execute(
        "SELECT usecase_id, published_date, author, title FROM portal_usecases ORDER BY usecase_id DESC LIMIT 5"
    ):
        print(f"  [{row[0]}] {row[1]} | {row[2]} | {row[3][:75]}")

    conn.close()


if __name__ == "__main__":
    main()
