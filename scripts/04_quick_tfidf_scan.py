#!/usr/bin/env python3
"""Free local analysis of the 376 written use cases in icai_ai.db using pure-Python TF-IDF."""

from __future__ import annotations

import math
import re
import sqlite3
from collections import Counter, defaultdict
from pathlib import Path

DB_PATH = Path("/Users/souravkhandelwal/Documents/icai-ai-catalog/icai_ai.db")
REPORT_PATH = Path("/Users/souravkhandelwal/Downloads/ICAI_AI_UseCases_376_Quick_Scan.md")

STOPWORDS = {
    "the", "and", "for", "with", "that", "this", "from", "are", "was", "were", "will",
    "can", "have", "has", "had", "not", "but", "all", "any", "into", "using", "used",
    "use", "case", "cases", "based", "data", "tool", "system", "process", "solution",
    "also", "such", "their", "they", "them", "these", "those", "which", "who", "what",
    "when", "where", "how", "more", "most", "each", "other", "than", "then", "into",
    "over", "under", "through", "between", "within", "across", "about", "after", "before",
    "being", "been", "both", "could", "should", "would", "make", "makes", "made", "well",
    "like", "only", "very", "just", "even", "much", "many", "some", "your", "our", "its",
    "per", "via", "etc", "may", "must", "need", "needs", "help", "helps", "time", "work",
    "manual", "automated", "automation", "ai", "icai", "ca", "chartered", "accountant",
    "accountants", "firm", "firms", "client", "clients", "report", "reports", "reporting",
    "analysis", "review", "compliance", "key", "summary", "problem", "statement",
    "executive", "semifinal", "final", "season", "round", "hackathon", "features",
    "capabilities", "workflow", "platform", "application", "users", "user", "file", "files",
}

DOMAIN_RULES = [
    ("GST & Indirect Tax (GSTR-2B / ITC / Notices)", r"\bgst\b|gstr[- ]?[1239]|itc\b|e-?way\s*bill|hsn\b|sac\b|indirect\s+tax"),
    ("Statutory Audit & Financial Statements (Ind AS / Sch III / CARO)", r"statutory\s+audit|schedule\s*iii|ind\s*as|caro\b|trial\s+balance|financial\s+statement|balance\s+sheet|audit\s+working\s+paper"),
    ("Income Tax & Tax Audit (Form 3CD / ITR / Notices / TDS)", r"income\s*tax|form\s*3cd|tax\s+audit|\bitr\b|\btds\b|\btcs\b|26as\b|\bais\b|148a|143\(1\)|section\s+43b|litigation|appeal|cit\(a\)|itat"),
    ("Internal Audit & Risk / Fraud Detection", r"internal\s+audit|fraud|risk\s+matrix|control\s+testing|ifc\b|icfr\b|sox\b|sampling|benford|forensic"),
    ("Bank Statement / Invoice / Document OCR", r"bank\s+statement|invoice\s+extract|ocr\b|pdf\s+to\s+excel|voucher\s+entry|receipt|bill\s+processing|document\s+extraction"),
    ("Tally / ERP Integration & Bookkeeping", r"\btally\b|zoho\s+books|busy\b|sap\b|netsuite|quickbooks|bookkeeping|ledger\s+mapping|accounting\s+entry"),
    ("Practice Management & CA Office Ops", r"practice\s+management|timesheet|billing|client\s+onboarding|due\s+date|task\s+tracker|whatsapp|email\s+triage|crm\b|compuoffice|keka"),
    ("MCA / Corporate Law / FEMA / Insolvency (IBC)", r"\bmca\b|\broc\b|companies\s+act|\bfema\b|\bibc\b|insolvency|nclt|sebi\b|secretarial|board\s+resolution|rera\b"),
    ("FP&A / Valuation / CFO Advisory / Wealth", r"valuation|\bcfo\b|fp&a|cash\s*flow\s+forecast|budgeting|dcf\b|wealth|portfolio|stock\s+market|credit\s+rating|due\s+diligence|pitch\s+deck"),
    ("Data Privacy / Masking / Offline AI Security", r"masking|anonymiz|pii\b|confidential|offline-first|local\s+llm|privacy|redaction"),
    ("Learning / CA Exam / Research & Knowledge Bot", r"rag\b|knowledge\s+base|student|exam|mcq|study|research\s+assistant|legal\s+research|case\s+law"),
]

TECH_RULES = [
    ("Python", r"\bpython\b"),
    ("Excel / VBA", r"\bexcel\b|\bvba\b|power\s+query|openpyxl"),
    ("Tally (XML/ODBC/TDL)", r"\btally\b"),
    ("OpenAI / ChatGPT / GPT", r"openai|chatgpt|\bgpt[- ]?[345o]"),
    ("Claude / Anthropic", r"\bclaude\b|anthropic"),
    ("Gemini / Vertex AI", r"\bgemini\b|vertex\s*ai"),
    ("OCR (Tesseract/Paddle/Docling)", r"\bocr\b|tesseract|paddleocr|docling|pymupdf|pdfplumber"),
    ("Streamlit / Gradio", r"streamlit|gradio"),
    ("React / Next.js / Web App", r"\breact\b|next\.?js|fastapi|flask|django|node\.?js"),
    ("Power BI / Looker", r"power\s*bi|looker|tableau"),
    ("Local / Offline LLM (Ollama/etc.)", r"ollama|local\s+llm|offline-first|on-premise|llama\.cpp|mistral|qwen"),
    ("n8n / Zapier / Make / WhatsApp", r"\bn8n\b|zapier|make\.com|whatsapp\s+api|telegram"),
    ("RAG / Vector DB", r"\brag\b|vector\s+db|chromadb|faiss|pinecone|embedding"),
    ("Microsoft Copilot", r"copilot"),
]


def tokenize(text: str) -> list[str]:
    words = re.findall(r"[a-z][a-z0-9_-]{2,}", text.lower())
    return [w for w in words if w not in STOPWORDS and not w.isdigit()]


def first_problem_sentence(text: str) -> str:
    # Try to grab a concise 1-sentence summary from the text
    lines = [l.strip() for l in text.splitlines() if len(l.strip()) > 35]
    for ln in lines[:12]:
        low = ln.lower()
        if any(k in low for k in ["problem", "challenge", "manual", "solves", "automates", "designed to", "enables", "built to", "replaces"]):
            if not low.endswith(":") and len(ln) > 45:
                return ln[:220] + ("..." if len(ln) > 220 else "")
    for ln in lines[:5]:
        if not ln.endswith(":"):
            return ln[:220] + ("..." if len(ln) > 220 else "")
    return ""


def main() -> None:
    conn = sqlite3.connect(DB_PATH)
    rows = conn.execute(
        """
        SELECT usecase_id, title, category, author, published_date, youtube_url, detail_url, description_text
        FROM portal_usecases
        ORDER BY usecase_id DESC
        """
    ).fetchall()
    conn.close()

    n = len(rows)
    # 1. Domain and Tech counts
    domain_counts: Counter[str] = Counter()
    domain_items: dict[str, list[tuple]] = defaultdict(list)
    tech_counts: Counter[str] = Counter()
    unmatched_domain = []

    docs_tokens = []
    for r in rows:
        uc_id, title, cat, author, pub_date, yt_url, detail_url, desc = r
        full = f"{title}\n{desc or ''}"
        docs_tokens.append(tokenize(f"{title} {title} {(desc or '')[:2500]}"))

        matched_any = False
        for dname, pat in DOMAIN_RULES:
            if re.search(pat, full, re.I):
                domain_counts[dname] += 1
                domain_items[dname].append(r)
                matched_any = True
        if not matched_any:
            unmatched_domain.append(r)

        for tname, pat in TECH_RULES:
            if re.search(pat, full, re.I):
                tech_counts[tname] += 1

    # 2. Pure-Python TF-IDF + Cosine Similarity for clustering & novelty
    df: Counter[str] = Counter()
    for toks in docs_tokens:
        for w in set(toks):
            df[w] += 1

    vecs: list[dict[str, float]] = []
    norms: list[float] = []
    for toks in docs_tokens:
        tf = Counter(toks)
        v: dict[str, float] = {}
        sq = 0.0
        for w, c in tf.items():
            if df[w] < 2 or df[w] > n * 0.6:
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

    # Compute neighbor counts (near-duplicates >= 0.35) and max similarity per doc
    max_sim = [0.0] * n
    best_match = [-1] * n
    near_dups = [0] * n
    adj: dict[int, list[int]] = defaultdict(list)

    for i in range(n):
        for j in range(i + 1, n):
            s = cosine(i, j)
            if s > max_sim[i]:
                max_sim[i] = s
                best_match[i] = j
            if s > max_sim[j]:
                max_sim[j] = s
                best_match[j] = i
            if s >= 0.32:
                near_dups[i] += 1
                near_dups[j] += 1
                adj[i].append(j)
                adj[j].append(i)

    # Connected components for duplicate/clone clusters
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
    clusters.sort(key=len, reverse=True)

    # Identify top unique outliers (lowest max_sim, with substantial text > 500 chars)
    unique_ranked = [
        (max_sim[i], i)
        for i in range(n)
        if len(rows[i][7] or "") > 500
    ]
    unique_ranked.sort(key=lambda x: x[0])

    # Print console summary
    print(f"Analyzed {n} written use cases.")
    print(f"Clusters at cosine>=0.32: {len(clusters)} (largest cluster sizes: {[len(c) for c in clusters[:10]]})")
    print(f"Singleton (stand-alone) ideas: {sum(1 for c in clusters if len(c) == 1)}")
    print("\n--- Domain Breakdown (multi-label) ---")
    for d, cnt in domain_counts.most_common():
        print(f"  {cnt:3d}  {d}")
    print(f"  {len(unmatched_domain):3d}  Other / Niche (no standard CA keyword)")

    print("\n--- Tech Stack Mentions ---")
    for t, cnt in tech_counts.most_common():
        print(f"  {cnt:3d}  {t}")

    print("\n--- Top 15 Most Unique / Distinct Use Cases (lowest overlap with others) ---")
    for sim, idx in unique_ranked[:15]:
        r = rows[idx]
        print(f"  [sim={sim:.2f}] #{r[0]} {r[1][:70]} ({r[3]})")

    # Write clean Markdown report to Downloads
    md = []
    md.append("# ICAI AI Use Cases (376 Written Entries) — Quick Market & Uniqueness Scan\n")
    md.append(f"- **Source:** `https://ai.icai.org/usecases.php` (scraped 21 Dec 2026, $0 cost)")
    md.append(f"- **Total written use cases:** {n}")
    md.append(f"- **Distinct clusters (TF-IDF cosine >= 0.32):** {len(clusters)} ({sum(1 for c in clusters if len(c) == 1)} stand-alone unique ideas)\n")

    md.append("## 1. Where CAs Are Building (Crowded vs Underserved Domains)\n")
    md.append("| Domain | Count (of 376) | Share |")
    md.append("|---|---:|---:|")
    for d, cnt in domain_counts.most_common():
        md.append(f"| {d} | {cnt} | {cnt/n*100:.1f}% |")
    md.append(f"| Other / Niche (outside standard tags) | {len(unmatched_domain)} | {len(unmatched_domain)/n*100:.1f}% |\n")

    md.append("## 2. Tech Stack Actually Used by CA Builders\n")
    md.append("| Tool / Stack | Mentions | Share |")
    md.append("|---|---:|---:|")
    for t, cnt in tech_counts.most_common():
        md.append(f"| {t} | {cnt} | {cnt/n*100:.1f}% |")
    md.append("")

    md.append("## 3. Biggest Clone Clusters (Most Repeated Ideas)\n")
    for ci, comp in enumerate([c for c in clusters if len(c) >= 3][:10], 1):
        md.append(f"### Cluster {ci} ({len(comp)} similar entries)")
        for idx in comp[:6]:
            r = rows[idx]
            link = r[5] or r[6]
            md.append(f"- **[{r[1]}]({link})** — {r[3]} ({r[4]})")
        if len(comp) > 6:
            md.append(f"- *...and {len(comp) - 6} more similar entries*")
        md.append("")

    md.append("## 4. Top 25 Most Unique / Stand-Out Ideas (Lowest Overlap With Rest)\n")
    md.append("| # | Use Case | Author | Category | Link | Problem / What It Does |")
    md.append("|---:|---|---|---|---|---|")
    for rank, (sim, idx) in enumerate(unique_ranked[:25], 1):
        r = rows[idx]
        link = f"[YouTube]({r[5]})" if r[5] else f"[Portal]({r[6]})"
        snippet = first_problem_sentence(r[7] or "").replace("|", "-")
        title_clean = r[1].replace("|", "-")
        md.append(f"| {rank} | {title_clean} | {r[3]} | {r[2]} | {link} | {snippet} |")

    md.append("\n## 5. Underserved Niche: Offline / Data Privacy / Masking Tools\n")
    for r in domain_items["Data Privacy / Masking / Offline AI Security"][:15]:
        link = r[5] or r[6]
        md.append(f"- **[{r[1]}]({link})** — {r[3]}: {first_problem_sentence(r[7] or '')}")

    REPORT_PATH.write_text("\n".join(md), encoding="utf-8")
    print(f"\nReport written to: {REPORT_PATH}")


if __name__ == "__main__":
    main()
