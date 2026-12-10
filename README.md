# IPShakti

Ayurveda IP and regulatory guidance assistant developed for the **Srujana AI competition**.

**[Open live demo](https://ipshakti.onrender.com)** · [Setup guide](docs/setup.md) · [Deployment](deployment/README.md) · [Demo questions](planning/poc-demo-questions.md)

**Production-readiness Stage 1:** [protected staging preview](https://ipshakti-staging.onrender.com/) · [setup, verification and remaining gates](planning/stage1/README.md). Staging uses a separate Supabase database; production remains on `main`. For local staging, run `.\scripts\run_staging.ps1 -Build` after filling `.env.staging`.

**Stage 2 knowledge system:** [source review, legal-date gates and publication](docs/knowledge-system.md) · [technical evidence](planning/stage2/README.md). New documents and table extractions remain candidates until separately reviewed and explicitly published. Existing technical screening is not legal approval.

**Stage 3A/4A on staging:** [issue-based retrieval and answer coverage](docs/issue-retrieval.md) · [checks and remaining work](planning/stage3/README.md). Compound questions get separate source searches, visible unresolved checks and targeted clarification. This does not complete the full Stage 3/4 roadmap.

**Stage 4 context on staging:** [implementation and verification](planning/stage4/README.md). Bounded follow-ups, fact corrections/provenance, separate product contexts, saved-answer versioning and stale-answer warnings. Independent legal/native-language review and held-out quality gates remain pending.

**Conversational routing on staging:** [how it works](docs/conversation-routing.md). Semantic intent/reference resolution handles unfamiliar follow-ups, verification requests and ordinary conversation. Legal explanations still retrieve and verify official evidence.

**Combined reliability + Phase 5:** [features, evidence and migration](planning/stage5/README.md) · [device/reviewer acceptance matrix](planning/stage5/acceptance-matrix.md). Adds chat search/rename/pin, actual processing stages, safer recording, owned-answer speech sessions and photo-linked label observations. Physical-device and independent review gates are not marked complete.

**Stage 7 hardening:** [operator status, security evidence and quality gates](planning/stage7/README.md). Adds private operational summaries, eligibility-aware source readiness and reproducible synthetic acceptance cases. Known quality failures remain explicit; this is not production-release approval.

> **Release scope: 5 authorities · 13 distinct source documents · 436 eligible passages (342 base + 94 recipe/order passages).**
> Answers explain selected official excerpts. Full documents are linked, but not fully indexed.

**Phase 1 data expansion:** [collection inventory](planning/phase1-summary.md) · [collection commands and release gates](docs/phase1-data.md). The bulk collection contains 6,453 candidate passages. The screened 342-passage base is retained; the separately reviewed July 2025 recipe supplement adds 94 passages.

**Phase 1 release:** [setup, checks and rollback](docs/phase1-release.md). Selected locally and as the Docker deployment default. It covers 12 distinct source URLs in 13 scoped records. Restart an already-running local backend to load the new settings.

**Ayurveda Aahara recipes:** [integration, review scope and rollback](docs/aahara-recipes.md). The official 172-page list adds 91 recipes and three order passages, with PDF-page citations. Hybrid retrieval and keyword fallback are checked separately. The owner confirmed review; independent professional qualification was not verified.

## What works

**Adaptive questions:** [flow, safeguards and verification](planning/stage8/adaptive-questions.md).
Missing product facts trigger 1–4 tailored questions above the composer, with choices, typed answers and Back/Next.
General definitions skip the questionnaire. Replies are saved as product details rather than repeating the original prompt.

| Feature | What you can do |
|---|---|
| Accounts | Google sign-in, email signup/login, email confirmation, password reset and sign-out. |
| Account settings | Edit profile/email/password, save preferences, manage sessions, export chats and clear history. |
| Saved chats | Account-owned conversations, immediate sidebar entries, Nemotron titles, restore and delete. |
| Source-backed answers | Read explanations with checked citations and exact source quotes. |
| Hybrid retrieval | Search by meaning with BGE-M3 and by keywords with PostgreSQL. |
| Model routing | Nemotron for normal questions; GPT-OSS-120B for complex questions, with checked escalation and capacity fallback. |
| Voice | Record English/Hindi/Marathi, edit the transcript, then send; read English replies through Orpheus or enable automatic English playback. Hindi/Marathi TTS is disabled. |
| Packaging review | Extract text from up to two label photos, confirm details, and inspect selected source-backed findings. |
| Fact suggestions | GPT-OSS-20B suggests explicitly stated product facts for your confirmation. |
| Languages | English, Hindi and Marathi; native/mixed input, answer-language selection and original source quotes. |
| Automatic fallbacks | Text search if Cloudflare fails; checked model recovery for capacity, transport and invalid-output failures. |
| Source inspection | Open supporting passages, source details, and complete PDFs or original pages. |
| Scoped guidance | Choose India/International; provide product facts when clarification is needed. |
| Chat interface | Use light/dark themes, animated sidebar, compact composer, copy, retry, and new conversation. |
| Gradual display | Read verified answers revealed word by word with following scroll. |
| Retrieval logs | Check the actual retrieval path in browser Console and Render logs. |

**[Voice and packaging guide](docs/voice-packaging.md):** models, limits, privacy, setup and test evidence.

## How it works

```mermaid
flowchart TD
    A[Question + jurisdiction + product facts] --> B[Scope checks]
    B --> C[Cloudflare BGE-M3 embedding]
    C -->|Success| D[Supabase vector + keyword search]
    C -->|Unavailable or quota exhausted| E[Supabase keyword search]
    D --> F[Up to 6 source passages]
    E --> F
    F --> R[Difficulty rules]
    R -->|Normal| N[Nemotron]
    R -->|Complex| O[GPT-OSS-120B]
    N --> G[Citation and source-support checks]
    O --> G
    G -->|Provider failure or invalid answer| H[Bounded correction / other provider + same checks]
    G -->|Supported| I[Answer with sources]
    H -->|Supported| I
    G -->|Unsupported| J[Withhold explanation]
    H -->|Unsupported| J
```

- **Normal questions:** NVIDIA `nvidia/nemotron-3.5-lightning-30b-a3b`.
- **Complex questions:** Groq `openai/gpt-oss-120b`.
- Complexity includes comparisons, multiple topics/provisions, conditional and product-specific reasoning. The router uses auditable rules, not another inference call.
- Both providers recover from capacity, timeout/network, upstream HTTP and invalid-output failures, including during support checks.
- Groq stays the complex-answer writer; NVIDIA normally audits its source-backed claims to spread quota use. An unavailable audit can switch providers without generating another draft.
- Each provider gets at most one format/citation correction. The final provider can narrowly correct rejected claims once; a verified subset is rechecked and clearly labelled as a partial answer when necessary.
- Rate limits, provider outages, verification failures and timeouts produce distinct messages. Short retries respect provider timing; if both verifiers remain unavailable, no extra draft is generated.
- Outbound provider credential/configuration failures can use the alternate provider. User sign-in and source permissions remain enforced. Explicit safety refusals stop recovery.
- No shared app RPM/token cap. Each answer has a request-local ceiling of 12 inference calls and a 90-second deadline for admitting further inference, with individual HTTP timeouts. Provider quotas still apply.

**[Generation recovery](docs/generation-recovery.md):** strict output, server-derived citations, exact-provision retrieval, failure matrix and verification evidence. These changes are on the staging branch; production `main` is unchanged.

**[Model routing and languages](docs/routing-languages.md):** native questions use BGE-M3 semantic search plus an English keyword query. GPT-OSS handles language normalization and translation; explanations and original quotes are checked before display. Hindi/Marathi add bounded language calls and therefore consume additional provider quota.

## Deployed vs local

| | Deployed on free Render | Original local profile |
|---|---|---|
| Embeddings | Cloudflare Workers AI `@cf/baai/bge-m3` | BGE-M3 on CPU |
| Retrieval | Vector + PostgreSQL text search | Vector + PostgreSQL text search |
| Embedding failure | PostgreSQL text search | Reports failure |
| Model weights | Hosted by Cloudflare | About 2.1 GiB downloaded locally |
| Hosting memory | Free Render 512 MB instance | Needs RAM for Python and model; peak not measured |

**Each embedding profile has its own index. Never mix Cloudflare, local BGE, or historical Gemini vectors.**

## Original POC sources and coverage

| Authority | Indexed content | Passages |
|---|---|---:|
| IP India | Patents Act Section 3(a), (d), (e), (i), (j), (p) | 6 |
| WIPO | PCT Articles 1, 3, 4, 11, 27, 33 + FAQ 1; two documents | 7 |
| Ministry of Ayush | Drug definitions: Section 3(a), 3(h)(i); compilation through December 2016 | 2 |
| FSSAI | Ayurveda Aahara definition/exclusions; September 2025 order | 1 |
| National Biodiversity Authority | FAQ 2: Biological Diversity Act objectives | 1 |
| **Total** | **6 documents, selected excerpts** | **17** |

Snapshot prepared **3 December 2026**. Extraction/provenance checks are not independent legal review or complete amendment coverage.

The **7 December Phase 1 release** retains these passages and expands to 207 patent, 75 PCT, 2 AYUSH, 15 FSSAI and 43 biodiversity passages. See [the release guide](docs/phase1-release.md) for the added documents, historical cutoffs and exclusions.

## Run locally with Cloudflare

For teammates using the **existing prepared team database**. Requires Python 3.12, Node/npm, and private credentials.

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r deployment/requirements.txt
npm ci --prefix frontend
npm run build --prefix frontend
New-Item -ItemType Directory -Path data/processed -Force
Copy-Item deployment/corpus.json data/processed/corpus.json
```

Create `.env` from `.env.example` **only if `.env` does not already exist**. Set:

```dotenv
DATABASE_URL=your_team_database_connection
SUPABASE_URL=https://your-project.supabase.co
SUPABASE_PUBLISHABLE_KEY=your_supabase_publishable_key
GROQ_API_KEY=your_groq_key
NVIDIA_API_KEY=your_nvidia_key
CLOUDFLARE_ACCOUNT_ID=your_account_id
CLOUDFLARE_API_TOKEN=your_workers_ai_token
EMBEDDING_BACKEND=cloudflare
EMBEDDING_MODEL=@cf/baai/bge-m3
EMBEDDING_REVISION=cloudflare-bge-m3-normalized-1024-v1
CORPUS_RELEASE=ipshakti-phase1-2026-12-07-cloudflare-v1
```

```powershell
.\.venv\Scripts\python.exe -m uvicorn backend.main:app --host 127.0.0.1 --port 8000
```

Open **[localhost:8000](http://127.0.0.1:8000)**.

- Obtain credentials privately; keep `.env` out of Git.
- A fresh clone does **not** include a database, local model weights, or generated local corpus files.
- **New database or full local BGE-M3 setup:** follow [the setup guide](docs/setup.md).
- **Rebuild the Cloudflare index:** follow [deployment instructions](deployment/README.md); coordinate shared database changes.

## Verify retrieval yourself

Open **Developer Tools → Console** after sending a question:

```text
[IPShakti retrieval]
mode: cloudflare_hybrid
embedding_model: @cf/baai/bge-m3
dimensions: 1024
```

| Log | Meaning |
|---|---|
| `cloudflare_hybrid` | Cloudflare returned a valid vector; hybrid retrieval completed. |
| `text_only` | PostgreSQL keyword retrieval ran. Check `fallback_reason`. |
| `retrieval_fallback` in Render | Embedding request failed; text retrieval was selected. |

Logs include request ID, passage count and latency. **No prompts, API keys or vectors are logged.**

## Current limits

- **Small corpus:** 17 passages; FSSAI and NBA each have only one passage.
- **Limited guidance:** no licensing/ABS decisions, fees, deadlines, export approvals or medical advice.
- **No live research:** no web search, registry/TKDL search, reranker or automatic legal updates.
- **Saved chat history:** prompts, product facts and verified responses persist privately in Supabase. See [chat storage](docs/chat-history.md).
- **No conversation memory:** backend receives the current question and product facts only.
- **Display animation, not token streaming:** the browser reveals an already generated, verified response.
- **External processing:** questions/evidence go to model providers; Cloudflare receives text for embeddings.
- **Free hosting constraints:** Render can sleep; Cloudflare, Groq and NVIDIA quotas still apply.
- **No app rate cap or queue:** provider limits control capacity; model support checks remain fallible.

## Stack and repository

**React + TypeScript + Vite · Tailwind · shadcn/ui · Framer Motion · FastAPI · Supabase PostgreSQL/pgvector**

| Path | Purpose |
|---|---|
| `backend/` | Routing, embeddings, retrieval, providers, verification |
| `frontend/src/` | Chat interface and animations |
| `scripts/` | Corpus preparation, ingestion and diagnostics |
| `database/schema.sql` | Private source/chunk tables and indexes |
| `deployment/` | Free Render profile, requirements and source manifest |
| `tests/` | Backend and provider regression checks |
| `data/` | Source acquisition; generated models/vectors are ignored |
| `planning/` | Demo prompts, coverage backlog and verification reports |

## Checks and API

```powershell
.\.venv\Scripts\python.exe -m pytest -q
npm run build --prefix frontend
```

| Endpoint | Purpose |
|---|---|
| `POST /api/chat` | Ask a scoped question; requires a Supabase bearer session |
| `GET /api/auth/config` | Public project URL and publishable key only |
| `GET /api/auth/me` | Verify the current session server-side |
| `GET/POST /api/conversations` | List or create the signed-in user's chats |
| `DELETE /api/conversations` | Clear owned chats with explicit typed confirmation |
| `GET /api/conversations/export` | Stream the signed-in user's chat export as JSON |
| `GET/DELETE /api/conversations/{id}` | Restore or delete an owned chat |
| `POST /api/conversations/{id}/turns` | Save a prompt, generate and save the verified response |
| `GET /api/sources` | Read source metadata |
| `GET /api/health` | Check configuration; not proof of live inference |
| `GET /api/readiness` | Inspect indexed count and this process's successful-answer state |

**Recorded checks:** 70 focused tests passed; frontend built; 11/11 Cloudflare retrieval cases passed. Live hybrid retrieval and an injected-quota text fallback both returned cited answers. These are development snapshots, not legal accuracy or uptime guarantees.

**Authentication:** [setup and verification](docs/auth.md). The auth change passed all **146 backend tests** and the frontend production build. Real Google login and confirmation/reset email delivery require user verification; they are not covered by these tests.

**Chat history:** **154 tests passed**, including rollback-only Supabase persistence/ownership/RLS checks. A real NVIDIA title-generation request passed. No personal account browser session was used for these checks.

**Account controls:** [features and verification](docs/account-settings.md). No additional provider credentials or database schema changes are required.

[Cloudflare retrieval report](planning/cloudflare-retrieval-live.json) · [Live deployment check](planning/cloudflare-deployment-live.json) · [Fallback check](planning/cloudflare-fallback-live.json) · [Data documentation](data/README.md)
