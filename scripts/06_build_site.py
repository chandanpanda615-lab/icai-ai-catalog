#!/usr/bin/env python3
"""Merge portal_usecases (376) + YouTube Hackathon videos (444), deduplicate, and build docs/data.json + docs/data.js."""

from __future__ import annotations

import json
import math
import re
import sqlite3
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path

BASE_DIR = Path("/Users/souravkhandelwal/Documents/icai-ai-catalog")
DB_PATH = BASE_DIR / "icai_ai.db"
OUT_JSON = BASE_DIR / "docs/data.json"
OUT_JS = BASE_DIR / "docs/data.js"

STOPWORDS = {
    "the", "and", "for", "with", "that", "this", "from", "are", "was", "were", "will",
    "can", "have", "has", "not", "but", "all", "into", "using", "used", "use", "based",
    "data", "tool", "system", "process", "solution", "also", "such", "their", "they",
    "which", "manual", "automated", "automation", "ai", "icai", "ca", "chartered",
    "accountant", "accountants", "firm", "firms", "client", "clients", "report", "reports",
    "analysis", "review", "compliance", "workflow", "platform", "application", "users",
    "files", "file", "time", "errors", "error", "hours", "slow", "tedious", "repetitive",
}


def tokenize(text: str) -> list[str]:
    words = re.findall(r"[a-z][a-z0-9_-]{2,}", text.lower())
    return [w for w in words if w not in STOPWORDS and not w.isdigit()]


def main() -> None:
    conn = sqlite3.connect(DB_PATH)

    # 1. Portal written use cases (376)
    portal_rows = conn.execute(
        """
        SELECT
            e.usecase_id,
            e.project_name,
            e.core_problem,
            e.unique_idea,
            e.domain,
            e.inputs,
            e.outputs,
            e.tech_stack_json,
            e.offline_ready,
            e.target_user,
            e.novelty_score,
            u.title,
            u.author,
            u.published_date,
            u.youtube_url,
            u.detail_url
        FROM extracted_usecases e
        JOIN portal_usecases u ON e.usecase_id = u.usecase_id
        ORDER BY e.usecase_id DESC
        """
    ).fetchall()

    # Lookup published_date and portal video link for YouTube videos if present in portal_videos
    pv_meta = {
        r[0]: (r[1], r[2])
        for r in conn.execute(
            "SELECT youtube_id, published_date, portal_id FROM portal_videos WHERE youtube_id IS NOT NULL"
        ).fetchall()
    }

    # 2. YouTube Hackathon videos (444)
    yt_rows = conn.execute(
        """
        SELECT
            e.youtube_id,
            e.project_name,
            e.core_problem,
            e.unique_idea,
            e.domain,
            e.inputs,
            e.outputs,
            e.tech_stack_json,
            e.offline_ready,
            e.target_user,
            e.novelty_score,
            t.title,
            e.author,
            t.url
        FROM extracted_videos e
        JOIN video_transcripts t ON e.youtube_id = t.youtube_id
        ORDER BY e.novelty_score DESC, e.youtube_id ASC
        """
    ).fetchall()
    conn.close()

    unified = []
    for r in portal_rows:
        unified.append(
            {
                "id": int(r[0]),
                "source": "portal",
                "project_name": r[1] or r[11],
                "original_title": r[11] or "",
                "core_problem": r[2] or "",
                "unique_idea": r[3] or "",
                "domain": r[4] or "Learning, Research & Other",
                "inputs": r[5] or "",
                "outputs": r[6] or "",
                "tech_stack_json": r[7] or "[]",
                "offline_ready": bool(r[8]),
                "target_user": r[9] or "",
                "novelty_score": int(r[10] or 3),
                "author": r[12] or "",
                "published_date": r[13] or "",
                "youtube_url": r[14] or "",
                "portal_url": r[15] or "",
            }
        )

    for idx, r in enumerate(yt_rows, start=1001):
        yt_id = r[0]
        pub_date, pv_id = pv_meta.get(yt_id, ("", None))
        portal_url = f"https://ai.icai.org/video_details.php?id={pv_id}" if pv_id else ""
        unified.append(
            {
                "id": idx,
                "source": "youtube",
                "project_name": r[1] or r[11],
                "original_title": r[11] or "",
                "core_problem": r[2] or "",
                "unique_idea": r[3] or "",
                "domain": r[4] or "Learning, Research & Other",
                "inputs": r[5] or "",
                "outputs": r[6] or "",
                "tech_stack_json": r[7] or "[]",
                "offline_ready": bool(r[8]),
                "target_user": r[9] or "",
                "novelty_score": int(r[10] or 3),
                "author": r[12] or "ICAI Hackathon Presenter",
                "published_date": pub_date or "",
                "youtube_url": r[13] or f"https://www.youtube.com/watch?v={yt_id}",
                "portal_url": portal_url,
            }
        )

    n = len(unified)
    docs_tokens = [
        tokenize(f"{u['project_name']} {u['core_problem']} {u['unique_idea']} {u['domain']} {u['inputs']} {u['outputs']}")
        for u in unified
    ]

    df: Counter[str] = Counter()
    for toks in docs_tokens:
        for w in set(toks):
            df[w] += 1

    vecs = []
    norms = []
    for toks in docs_tokens:
        tf = Counter(toks)
        v = {}
        sq = 0.0
        for w, c in tf.items():
            if df[w] < 2 or df[w] > n * 0.55:
                continue
            val = (1.0 + math.log(c)) * math.log(n / df[w])
            v[w] = val
            sq += val * val
        vecs.append(v)
        norms.append(math.sqrt(sq) or 1.0)

    def cosine(i: int, j: int) -> float:
        vi, vj = vecs[i], vecs[j]
        if len(vi) > len(vj):
            vi, vj = vj, vi
        dot = sum(val * vj[k] for k, val in vi.items() if k in vj)
        return dot / (norms[i] * norms[j])

    # Cluster near-duplicates within the same domain (cosine >= 0.38)
    adj: dict[int, list[int]] = defaultdict(list)
    for i in range(n):
        for j in range(i + 1, n):
            if unified[i]["domain"] == unified[j]["domain"] and cosine(i, j) >= 0.38:
                adj[i].append(j)
                adj[j].append(i)

    visited = [False] * n
    clusters = []
    for i in range(n):
        if not visited[i]:
            comp = []
            stack = [i]
            visited[i] = True
            while stack:
                u_idx = stack.pop()
                comp.append(u_idx)
                for w_idx in adj[u_idx]:
                    if not visited[w_idx]:
                        visited[w_idx] = True
                        stack.append(w_idx)
            clusters.append(comp)

    cluster_meta = {}
    for cid, comp in enumerate(clusters, 1):
        # Pick representative: highest novelty_score, prefer has youtube_url, then portal written, then newest id
        comp_sorted = sorted(
            comp,
            key=lambda idx: (
                unified[idx]["novelty_score"],
                1 if unified[idx]["youtube_url"] else 0,
                1 if unified[idx]["source"] == "portal" else 0,
                unified[idx]["id"],
            ),
            reverse=True,
        )
        rep = comp_sorted[0]
        for idx in comp:
            cluster_meta[idx] = {
                "cluster_id": cid,
                "cluster_size": len(comp),
                "is_unique_rep": (idx == rep),
            }

    items = []
    domain_counts: Counter[str] = Counter()
    offline_count = 0
    yt_count = 0
    for idx, u in enumerate(unified):
        try:
            tech = json.loads(u["tech_stack_json"])
        except Exception:
            tech = []
        meta = cluster_meta[idx]
        domain_counts[u["domain"]] += 1
        if u["offline_ready"]:
            offline_count += 1
        if u["youtube_url"]:
            yt_count += 1
        items.append(
            {
                "id": u["id"],
                "source": u["source"],
                "project_name": u["project_name"],
                "original_title": u["original_title"],
                "core_problem": u["core_problem"],
                "unique_idea": u["unique_idea"],
                "domain": u["domain"],
                "inputs": u["inputs"],
                "outputs": u["outputs"],
                "tech_stack": tech,
                "offline_ready": u["offline_ready"],
                "target_user": u["target_user"],
                "novelty_score": u["novelty_score"],
                "author": u["author"],
                "published_date": u["published_date"],
                "youtube_url": u["youtube_url"],
                "portal_url": u["portal_url"],
                "cluster_id": meta["cluster_id"],
                "cluster_size": meta["cluster_size"],
                "is_unique_rep": meta["is_unique_rep"],
            }
        )

    payload = {
        "generated_at": datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC"),
        "total_items": len(items),
        "unique_clusters": len(clusters),
        "offline_ready_count": offline_count,
        "youtube_count": yt_count,
        "domains": [{"name": k, "count": v} for k, v in domain_counts.most_common()],
        "items": items,
    }

    OUT_JSON.parent.mkdir(parents=True, exist_ok=True)
    raw_json = json.dumps(payload, ensure_ascii=False, separators=(",", ":"))
    OUT_JSON.write_text(raw_json, encoding="utf-8")
    OUT_JS.write_text(f"window.ICAI_CATALOG_DATA = {raw_json};\n", encoding="utf-8")

    print(f"Wrote {OUT_JSON} ({OUT_JSON.stat().st_size/1024:.1f} KB) + {OUT_JS.name}")
    print(
        f"Total items: {len(items)} (portal={len(portal_rows)}, youtube={len(yt_rows)}) | "
        f"Unique clusters: {len(clusters)} | Offline/Privacy: {offline_count} | Direct YouTube links: {yt_count}"
    )
    print("\nClean Domain Breakdown:")
    for d, cnt in domain_counts.most_common():
        print(f"  {cnt:3d}  {d}")
    print("\nNovelty distribution:")
    nov = Counter(it["novelty_score"] for it in items)
    for k in sorted(nov.keys(), reverse=True):
        print(f"  {k}★ : {nov[k]}")


if __name__ == "__main__":
    main()
