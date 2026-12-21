# ICAI AI Use Cases Catalog

A searchable, deduplicated catalog of AI use cases showcased by the **ICAI AI Committee** (`ai.icai.org` and `@theicai` YouTube, Hackathon Seasons 1–6).

## Why this exists
Hundreds of Chartered Accountants have built practical AI workflows across audit, GST, income tax, Ind AS, MCA, valuation, and practice management — scattered across hundreds of portal cards and YouTube demos.

This project indexes and deduplicates them so CA students and practitioners can filter by:
- **Exact manual problem solved**
- **What makes the approach unique** (cutting out repetitive clones)
- **Domain** (Statutory Audit, Tax Audit, GST, Internal Audit, Ind AS, MCA, Advisory, Practice Mgmt)
- **Tech stack & offline/privacy readiness**
- **Direct link** to the official ICAI portal page or YouTube demo

## Privacy & Attribution
- All credit belongs to the **ICAI AI Committee** and the original CA presenters.
- Raw scraped pages and transcripts are kept private (`.gitignore`) and are **not** redistributed here.
- Every catalog entry links directly back to the official `ai.icai.org` page or `@theicai` YouTube video.

## Repo Structure
- `scripts/` — Reproducible scraping, extraction, deduplication, and site-build scripts
- `docs/` — Static searchable catalog served via GitHub Pages (`index.html` + `data.json`)
