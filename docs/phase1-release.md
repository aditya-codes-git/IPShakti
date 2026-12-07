# Phase 1 screened retrieval release

Release: `ipshakti-phase1-2026-12-07-cloudflare-v1`.

The collection contains 6,453 candidate passages. The first screened release contains **342 passages in 13 scoped source records**, representing **12 distinct source URLs**. It uses the same Cloudflare BGE-M3 embedding profile as the deployed POC. Its activation is separate from collection and ingestion.

**Verified production status, 7 December 2026:** deployed at [ipshakti.onrender.com](https://ipshakti.onrender.com). Render deploy `dep-dcb4svnlk1mc73cbf2s0` runs application commit `a928f46c14717441cdeb3bcd2d6ddb543b3f92ea`. Live health/source endpoints identify this release, readiness confirms 342 passages, and three live chat requests answered using Cloudflare hybrid retrieval with 1,024-dimensional embeddings. Matching Render runtime logs confirm the actual retrieval path. See [the production report](../planning/phase1-production-report.json).

| Check | Result |
| --- | --- |
| Unit and regression suite | 104 passed, including the previously stalled HTTP test with local networking enabled |
| Development retrieval cases | 25/25 top-three checks passed |
| Independent RRF recomputation | Matched SQL output |
| Fresh versus stored document vectors | Three cosine similarities above 0.99999 |
| Cloudflare quota fallback | Injected 429 used real PostgreSQL text search; answer provider mocked for this failure test |
| Real answer examples | FSSAI, PCT and amended NBA Rule 19 answered with citation/support checks; final run used Groq and NVIDIA |
| Fresh HTTP backend | Correct release, 342 passages, source inventory, hybrid answer and readiness passed |
| Live Render HTTP checks | FSSAI dietary labelling, PCT Article 9 and cultivated medicinal plant certificates all answered using Cloudflare hybrid retrieval; readiness passed |
| Supabase database size | About 15.2 MB after indexing, using `pg_database_size`; dashboard quota accounting can differ |

Earlier checks caught and corrected keyword-ranking regressions and a straight/curly quote mismatch. One earlier provider schema failure withheld an answer; a subsequent direct check and final examples passed. These samples do not establish a production reliability rate.

## Included

| Topic | New material |
| --- | --- |
| Indian patents | Selected provisions from the official consolidation through 1 August 2024; final 2025 AYUSH invention examination guidelines |
| PCT | Remaining treaty articles, alongside the existing checked excerpts and FAQ introduction |
| FSSAI | Ayurveda Aahara Regulations 1–14 from the 5 May 2022 notification, with cross-page conditions and labelling requirements preserved |
| Biodiversity | 2024 Rules excluding superseded Rule 19; its substituted 2025 text; selected non-tabular ABS regulation text |
| AYUSH drug definitions | Existing checked historical definitions retained; stale licensing rules are not enabled |

The same treaty PDF appears in two scoped source records because the original checked excerpts and additional articles retain separate provenance. This is not two independent authorities or two distinct treaty documents.

## Still excluded

- Draft guidelines, older alternative consolidations and acquisition directory pages.
- OCR failures and garbled text. The 740 flagged collection pages remain in the review backlog.
- Schedule tables and fees requiring structured extraction and visual review.
- A complete, independently reviewed amendment chain or current-law determination.
- Individual patentability, product eligibility, exemption or approval decisions.
- Trademark, GI, design, privacy and CDSCO expansion, despite their presence in the collection.

## Preparation and checks

Run from the repository root with the existing development environment and pinned local BGE tokenizer files. Building uses the tokenizer JSON only, not model weights or Torch.

```powershell
.venv\Scripts\python.exe scripts/build_phase1_corpus.py
.venv\Scripts\python.exe scripts/index_phase1.py --embed
.venv\Scripts\python.exe scripts/index_phase1.py --load
.venv\Scripts\python.exe scripts/evaluate_phase1.py --answers
```

- Embedding inputs include title, locator and body. Token counts include that context and must stay below 1,024 tokens.
- Successful Cloudflare embeddings are cached by model/profile/input hash. A quota or provider failure stops ingestion preparation without losing completed work.
- Loading inserts a separate release. Existing rows and source metadata are not overwritten. Conflicting rows fail the transaction.
- The loader compares fingerprints of all existing non-candidate passages before and after loading.
- Both hybrid and text-only retrieval use the same jurisdiction, topic, release and source-review boundaries.
- Expanded retrieval suppresses query lexemes present in more than 40% of eligible passages when more informative terms remain. This prevents common words such as “patent” dominating keyword rank. RRF still combines the two candidate rankings with `1/(60+rank)` per branch.
- Mixed questions retrieve each enabled topic separately, then interleave up to six passages. PCT questions can retrieve treaty material when the UI jurisdiction is India; unrelated Indian-law queries remain unsupported in International mode.
- Citation validation supports regulations, decimal guideline numbers and amended section suffixes. Typography-equivalent quotations resolve to an exact contiguous original source span; changed words or numbers still fail. A separate support check still follows.

## Select locally

Only after all retrieval gates and three live answer examples pass:

```powershell
.venv\Scripts\python.exe scripts/activate_phase1.py --local
```

This backs up `.env` to ignored `.env.before-phase1`, changes only the four embedding/release settings, and leaves API keys untouched. Restart the local backend. `/api/sources` then reports the selected release and its coverage. Source coverage text follows the manifest rather than hardcoded POC descriptions.

To roll back, restore `.env.before-phase1` to `.env` and restart. Both database releases remain available; no deletion is needed.

## Production status

The data-preparation scripts do not change Render or push Git commits. Docker includes both manifests and selects the Phase 1 release by default. Deploy the updated Git commit, then verify actual Render chat logs and `/api/sources`. Existing Render environment-variable overrides take precedence over Docker defaults.

For this rollout, Render's `CORPUS_RELEASE` was explicitly set to the Phase 1 release with a merge operation. Existing API keys and database credentials were preserved. Compute remains on the free plan.

For a production data rollback on the new code, set `CORPUS_RELEASE=ipshakti-poc-2026-12-03-cloudflare-v1` and redeploy, keeping the existing Cloudflare model and revision. This restores the original routing and retrieval profile without deleting either index.

## Evidence

| Report | Meaning |
| --- | --- |
| `planning/phase1-screening-report.json` | Source hashes, selected page ranges, accepted/omitted provisions and dated scope |
| `planning/phase1-index-report.json` | Supabase row count, dimensions and preservation of existing rows |
| `planning/phase1-evaluation-report.json` | Live local-to-cloud retrieval, independent RRF recomputation, injected quota fallback, vector norms and live answer examples |
| `planning/phase1-activation-report.json` | Whether the local environment was selected; restart and rollback information |
| `planning/phase1-production-report.json` | Actual Render release, source counts, three live chat request IDs, hybrid modes and readiness |

These are development checks, not an independent legal accuracy benchmark. Free-provider capacity, malformed model output and support-check failures can still withhold an answer. The reports distinguish real provider calls from injected failures and mocked generation.
