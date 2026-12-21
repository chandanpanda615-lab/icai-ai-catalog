#!/usr/bin/env python3
"""Extract structured JSON metadata from ICAI written use cases via Vertex AI Gemini 2.5 Flash-Lite.

Safety guardrails (Behavior 6):
- Saves each result row-by-row to SQLite immediately on arrival.
- Skips already-extracted usecase_id rows on rerun.
- Enforces a hard --max-usd cap using real usageMetadata tokens.
- Supports --limit 1 for single-item end-to-end verification before a batch.
"""

from __future__ import annotations

import argparse
import concurrent.futures
import json
import re
import sqlite3
import subprocess
import threading
import time
import urllib.error
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

DB_PATH = Path("/Users/souravkhandelwal/Documents/icai-ai-catalog/icai_ai.db")

# Pricing per 1M tokens (USD) for gemini-3.8-flash (conservative Flash rates)
PRICE_IN_PER_1M = 0.30
PRICE_OUT_PER_1M = 2.50

DOMAINS = [
    "Statutory Audit & Financial Reporting",
    "Tax Audit & Income Tax",
    "GST & Indirect Tax",
    "Internal Audit & Risk",
    "Accounting, Tally & Bookkeeping",
    "MCA, Corporate Law & IBC",
    "FP&A, Valuation & Advisory",
    "Practice Management & Client Ops",
    "Data Privacy & Offline AI",
    "Learning, Research & Other",
]

SYSTEM_PROMPT = (
    "You extract structured metadata from Indian Chartered Accountant (ICAI) AI Hackathon use cases. "
    "Return ONLY valid JSON with these exact keys:\n"
    "- project_name: short clean tool/project name (string)\n"
    "- core_problem: 1 clear sentence describing the exact manual CA bottleneck solved (string)\n"
    "- unique_idea: 1 clear sentence describing what is novel or distinct about the approach (string)\n"
    "- domain: pick ONE exact value from " + json.dumps(DOMAINS) + "\n"
    "- inputs: short comma-separated list of inputs, e.g. 'Tally XML, GSTR-2B JSON, PDF invoices' (string)\n"
    "- outputs: short comma-separated list of outputs, e.g. 'Form 3CD working papers, Word report' (string)\n"
    "- tech_stack: array of short tool/tech names mentioned (array of strings, max 6)\n"
    "- offline_ready: true if the tool explicitly emphasizes offline/local-first/on-premise/PII-masking privacy, else false (boolean)\n"
    "- target_user: short phrase like 'Statutory Auditors', 'GST Practitioners', 'SME CFOs', 'CA Firm Partners' (string)\n"
    "- novelty_score: integer 1 to 5 (1=generic prompt/clone, 3=solid workflow automation, 5=highly original/deep domain engine)\n"
    "Use simple, factual English. Never invent tech stack items not mentioned in the text."
)


def init_table(conn: sqlite3.Connection) -> None:
    conn.executescript(
        """
        CREATE TABLE IF NOT EXISTS extracted_usecases (
            usecase_id INTEGER PRIMARY KEY,
            project_name TEXT,
            core_problem TEXT,
            unique_idea TEXT,
            domain TEXT,
            inputs TEXT,
            outputs TEXT,
            tech_stack_json TEXT,
            offline_ready INTEGER,
            target_user TEXT,
            novelty_score INTEGER,
            model TEXT,
            prompt_tokens INTEGER,
            output_tokens INTEGER,
            total_tokens INTEGER,
            cost_usd REAL,
            raw_json TEXT,
            extracted_at TEXT
        );
        """
    )
    conn.commit()


def get_adc_token() -> str:
    return subprocess.check_output(
        ["gcloud", "auth", "application-default", "print-access-token"],
        text=True,
    ).strip()


def call_vertex_gemini(
    project_id: str,
    location: str,
    model: str,
    token: str,
    title: str,
    author: str,
    category: str,
    desc: str,
) -> tuple[dict, int, int, int]:
    if location == "global":
        host = "aiplatform.googleapis.com"
    else:
        host = f"{location}-aiplatform.googleapis.com"
    url = (
        f"https://{host}/v1beta1/projects/{project_id}/locations/{location}"
        f"/publishers/google/models/{model}:generateContent"
    )
    user_text = (
        f"Title: {title}\n"
        f"Author: {author}\n"
        f"Portal Category: {category}\n\n"
        f"Description:\n{(desc or '')[:4000]}"
    )
    payload = {
        "systemInstruction": {"parts": [{"text": SYSTEM_PROMPT}]},
        "contents": [{"role": "user", "parts": [{"text": user_text}]}],
        "generationConfig": {
            "temperature": 0.1,
            "maxOutputTokens": 512,
            "responseMimeType": "application/json",
            "thinkingConfig": {"thinkingBudget": 0},
        },
    }
    body = json.dumps(payload).encode("utf-8")
    headers = {
        "Authorization": f"Bearer {token}",
        "Content-Type": "application/json",
        "x-goog-user-project": project_id,
    }

    last_err = None
    for attempt in range(4):
        try:
            req = urllib.request.Request(url, data=body, headers=headers, method="POST")
            with urllib.request.urlopen(req, timeout=45) as resp:
                data = json.loads(resp.read().decode("utf-8"))
            cand = data["candidates"][0]
            text = cand["content"]["parts"][0]["text"].strip()
            # Strip markdown fences if ever present
            text = re.sub(r"^```(?:json)?\s*|\s*```$", "", text, flags=re.S).strip()
            parsed = json.loads(text)
            usage = data.get("usageMetadata", {})
            p_tok = int(usage.get("promptTokenCount", 0))
            c_tok = int(usage.get("candidatesTokenCount", 0)) + int(usage.get("thoughtsTokenCount", 0))
            t_tok = int(usage.get("totalTokenCount", p_tok + c_tok))
            return parsed, p_tok, c_tok, t_tok
        except urllib.error.HTTPError as e:
            err_body = e.read().decode("utf-8", errors="ignore")[:400]
            last_err = f"HTTP {e.code}: {err_body}"
            if e.code in (429, 500, 502, 503, 504):
                time.sleep(2.0 * (attempt + 1))
                continue
            raise RuntimeError(last_err)
        except Exception as e:
            last_err = str(e)
            time.sleep(1.5 * (attempt + 1))
    raise RuntimeError(f"Failed after retries: {last_err}")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--project", default="gen-lang-client-0131408296")
    ap.add_argument("--location", default="global")
    ap.add_argument("--model", default="gemini-3.8-flash")
    ap.add_argument("--limit", type=int, default=0, help="Max items to process (0 = all pending)")
    ap.add_argument("--workers", type=int, default=6)
    ap.add_argument("--max-usd", type=float, default=0.50)
    args = ap.parse_args()

    conn = sqlite3.connect(DB_PATH)
    init_table(conn)

    sql = """
        SELECT u.usecase_id, u.title, u.author, u.category, u.description_text
        FROM portal_usecases u
        LEFT JOIN extracted_usecases e ON u.usecase_id = e.usecase_id
        WHERE e.usecase_id IS NULL
        ORDER BY u.usecase_id DESC
    """
    if args.limit > 0:
        sql += f" LIMIT {args.limit}"
    todo = conn.execute(sql).fetchall()

    # Check cumulative spend so far
    spent_so_far = conn.execute("SELECT COALESCE(SUM(cost_usd), 0.0) FROM extracted_usecases").fetchone()[0]
    print(f"Pending: {len(todo)} | Already spent: ${spent_so_far:.5f} | Cap: ${args.max_usd:.2f}")
    if not todo:
        conn.close()
        return

    token = get_adc_token()
    lock = threading.Lock()
    stop_event = threading.Event()
    stats = {"ok": 0, "err": 0, "in_tok": 0, "out_tok": 0, "cost": 0.0, "total_cost": spent_so_far}
    t0 = time.time()

    def process_row(row: tuple) -> tuple:
        if stop_event.is_set():
            return (row[0], None, 0, 0, 0, "CAP_REACHED")
        uc_id, title, author, category, desc = row
        try:
            parsed, p_tok, c_tok, t_tok = call_vertex_gemini(
                args.project, args.location, args.model, token, title, author, category, desc
            )
            return (uc_id, parsed, p_tok, c_tok, t_tok, None)
        except Exception as e:
            return (uc_id, None, 0, 0, 0, str(e))

    with concurrent.futures.ThreadPoolExecutor(max_workers=max(1, min(args.workers, len(todo)))) as ex:
        futures = [ex.submit(process_row, r) for r in todo]
        for i, fut in enumerate(concurrent.futures.as_completed(futures), 1):
            uc_id, parsed, p_tok, c_tok, t_tok, err = fut.result()
            if err == "CAP_REACHED":
                continue
            if err is not None:
                stats["err"] += 1
                print(f"  [ERR] id={uc_id}: {err}", flush=True)
                continue

            cost = (p_tok / 1_000_000) * PRICE_IN_PER_1M + (c_tok / 1_000_000) * PRICE_OUT_PER_1M
            now = datetime.now(timezone.utc).isoformat()
            tech = parsed.get("tech_stack")
            if not isinstance(tech, list):
                tech = [str(tech)] if tech else []
            novelty = parsed.get("novelty_score")
            try:
                novelty = int(novelty)
            except Exception:
                novelty = 3

            with lock:
                conn.execute(
                    """
                    INSERT OR REPLACE INTO extracted_usecases (
                        usecase_id, project_name, core_problem, unique_idea, domain,
                        inputs, outputs, tech_stack_json, offline_ready, target_user,
                        novelty_score, model, prompt_tokens, output_tokens, total_tokens,
                        cost_usd, raw_json, extracted_at
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        uc_id,
                        str(parsed.get("project_name") or ""),
                        str(parsed.get("core_problem") or ""),
                        str(parsed.get("unique_idea") or ""),
                        str(parsed.get("domain") or ""),
                        str(parsed.get("inputs") or ""),
                        str(parsed.get("outputs") or ""),
                        json.dumps(tech, ensure_ascii=False),
                        1 if parsed.get("offline_ready") else 0,
                        str(parsed.get("target_user") or ""),
                        novelty,
                        args.model,
                        p_tok,
                        c_tok,
                        t_tok,
                        cost,
                        json.dumps(parsed, ensure_ascii=False),
                        now,
                    ),
                )
                conn.commit()
                stats["ok"] += 1
                stats["in_tok"] += p_tok
                stats["out_tok"] += c_tok
                stats["cost"] += cost
                stats["total_cost"] += cost

                if args.limit == 1:
                    print("\n--- 1-ITEM SAMPLE OUTPUT ---")
                    print(json.dumps(parsed, indent=2, ensure_ascii=False))
                if stats["total_cost"] >= args.max_usd:
                    print(f"  [CAP] Reached ${stats['total_cost']:.4f} >= ${args.max_usd:.2f}; stopping cleanly.", flush=True)
                    stop_event.set()
                if stats["ok"] % 25 == 0 or i == len(todo):
                    print(
                        f"  Progress: {stats['ok']}/{len(todo)} ok, {stats['err']} err | "
                        f"in={stats['in_tok']:,} out={stats['out_tok']:,} | "
                        f"run=${stats['cost']:.4f} total=${stats['total_cost']:.4f} | {time.time()-t0:.1f}s",
                        flush=True,
                    )

    print(
        f"\nFINISHED in {time.time()-t0:.1f}s | ok={stats['ok']} err={stats['err']} | "
        f"in={stats['in_tok']:,} tok | out={stats['out_tok']:,} tok | "
        f"run_cost=${stats['cost']:.5f} | cumulative_cost=${stats['total_cost']:.5f}"
    )
    conn.close()


if __name__ == "__main__":
    main()
