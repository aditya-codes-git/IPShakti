# Phase 1: official knowledge expansion

Phase 1 collects broad official material, prepares page-linked passages, checks extraction, and builds a separately testable index. Collection and production activation are distinct states.

A [342-passage screened subset](phase1-release.md) has now been embedded, indexed and selected locally. The bulk collection remains a review backlog; its passage count is not the live coverage count.

## Run collection

```powershell
.venv\Scripts\python.exe scripts/collect_phase1.py
```

The collector uses existing checksum-verified bootstrap PDFs and official IP India, WIPO, NBA and FSSAI pages. It follows directly linked official PDFs from those pages, with a default acquisition boundary of 60 new PDFs. Use `--max-pdfs` to change that boundary. It does not crawl arbitrary sites or restricted TKDL records.

```powershell
.venv\Scripts\python.exe scripts/collect_phase1.py --offline
```

Offline mode reuses cached downloads. Re-running preserves source snapshots and validates cached hashes. Cached downloads are dated snapshots; remove a specific cached URL's `.bin` and `.json` files when deliberately acquiring a newer snapshot. This is not an automatic current-law refresh.

To append selected topics without re-extracting the bootstrap collection:

```powershell
.venv\Scripts\python.exe scripts/collect_phase1.py --extend-topics food biodiversity trademark design gi --max-pdfs 35
.venv\Scripts\python.exe scripts/report_phase1.py
```

The reporting command validates hashes, official hosts, chunk sizes and inactive review states, then writes `planning/phase1-summary.md`. It also resolves human-readable PDF titles from the cached official linking pages. These checks establish provenance and internal consistency; they do not establish legal completeness or extraction accuracy.

## Outputs

| Output | Purpose |
| --- | --- |
| `planning/phase1-collection-report.json` | Document inventory, topic counts, failures, pages requiring attention, hashes and storage estimate |
| `data/processed/phase1/corpus.json` | Candidate passages with source IDs and page locators |
| `data/processed/phase1/pages-*.json` | Extracted page text and per-page extraction status |
| `data/phase1/raw/` | Cached official downloads and acquisition metadata |

Generated corpus and raw downloads are excluded from Git. The report and collector are shared with teammates. A teammate must run collection to recreate local data; the report alone does not contain the passages.

## Release gates

1. Check that each download is the intended instrument, rather than a directory, draft, duplicated translation or superseded instrument.
2. Review extraction against rendered pages. Short, scanned or malformed pages require OCR and visual comparison. Tables, schedules, footnotes and cross-page provisions need particular attention.
3. Record amendment relationships, effective dates and historical cutoffs. The AYUSH compilation through 2016 and CDSCO consolidation through 2022 are historical sources.
4. Split provisions with their governing heading and exceptions. The collection windows preserve page provenance but may split provisions; they are not automatically suitable for answer generation.
5. Enforce the embedding tokenizer limit including title and locator. Embed accepted passages through the same Cloudflare BGE-M3 profile as queries, using 1,024 normalized dimensions. Cache successful embeddings and resume on quota failures.
6. Load a separate Supabase release. Preserve existing sources and production rows. Validate hybrid ranking, fallback behaviour and held-out answer questions before selecting the release in the app.
7. Expand router, database topic constraints, source display and answer coverage together. Existing runtime supports only patent, PCT, AYUSH, food and biodiversity; collecting trademark/design/GI data does not enable those routes.

## What collection does not imply

All newly collected sources are `pending`, `active=false`, and legally unreviewed. The collector does not spend embedding quota, change Supabase, update `.env`, or deploy anything. Its raw-vector estimate excludes text, PostgreSQL indexes and overhead. Downloaded PDFs remain local; they do not consume Supabase Storage.

Production remains on the reviewed POC release until the new index passes the gates above. The current 17-passage limit must not be replaced with a larger number merely because files were downloaded.
