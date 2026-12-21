#!/usr/bin/env python3
"""Deduplicate extracted use cases and build docs/data.json for GitHub Pages."""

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
    rows = conn.execute(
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
    conn.close()

    n = len(rows)
    docs_tokens = [
        tokenize(f"{r[1]} {r[2]} {r[3]} {r[4]} {r[5]} {r[6]}")
        for r in rows
    ]

    # Pure-Python TF-IDF + cosine similarity for clustering near-duplicates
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

    # Group items in the same domain with cosine >= 0.38
    adj: dict[int, list[int]] = defaultdict(list)
    for i in range(n):
        for j in range(i + 1, n):
            if rows[i][4] == rows[j][4] and cosine(i, j) >= 0.38:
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
                u = stack.pop()
                comp.append(u)
                for w in adj[u]:
                    if not visited[w]:
                        visited[w] = True
                        stack.append(w)
            clusters.append(comp)

    cluster_meta = {}
    for cid, comp in enumerate(clusters, 1):
        # Pick representative: highest novelty_score, then newest usecase_id
        comp_sorted = sorted(comp, key=lambda idx: (rows[idx][10], rows[idx][0]), reverse=True)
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
    for idx, r in enumerate(rows):
        tech = []
        try:
            tech = json.loads(r[7] or "[]")
        except Exception:
            tech = []
        meta = cluster_meta[idx]
        domain_counts[r[4]] += 1
        if r[8]:
            offline_count += 1
        items.append(
            {
                "id": r[0],
                "project_name": r[1] or r[11],
                "original_title": r[11],
                "core_problem": r[2],
                "unique_idea": r[3],
                "domain": r[4],
                "inputs": r[5],
                "outputs": r[6],
                "tech_stack": tech,
                "offline_ready": bool(r[8]),
                "target_user": r[9],
                "novelty_score": r[10],
                "author": r[12],
                "published_date": r[13],
                "youtube_url": r[14] or "",
                "portal_url": r[15] or "",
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
        "domains": [{"name": k, "count": v} for k, v in domain_counts.most_common()],
        "items": items,
    }

    OUT_JSON.parent.mkdir(parents=True, exist_ok=True)
    raw_json = json.dumps(payload, ensure_ascii=False, separators=(",", ":"))
    OUT_JSON.write_text(raw_json, encoding="utf-8")
    OUT_JS.write_text(f"window.ICAI_CATALOG_DATA = {raw_json};\n", encoding="utf-8")

    print(f"Wrote {OUT_JSON} ({OUT_JSON.stat().st_size/1024:.1f} KB) + {OUT_JS.name}")
    print(f"Total items: {len(items)} | Unique clusters: {len(clusters)} | Offline/Privacy-ready: {offline_count}")
    print("\nClean Domain Breakdown:")
    for d, cnt in domain_counts.most_common():
        print(f"  {cnt:3d}  {d}")
    print("\nNovelty distribution:")
    nov = Counter(it["novelty_score"] for it in items)
    for k in sorted(nov.keys(), reverse=True):
        print(f"  {k}★ : {nov[k]}")


if __name__ == "__main__":
    main()
