# IPShakti — competition POC

IPShakti is an Ayurveda intellectual-property and regulatory information assistant built for the **Srujana AI competition**. The local POC includes a React chat interface, FastAPI backend, real hybrid retrieval from Supabase, and source-grounded model answers.

**Current coverage: five official authorities, six documents, and 17 indexed passages.** Complete source PDFs are available through links, but their full contents are **not** indexed. This demonstrates the evidence-to-answer pipeline; it is not a complete legal or regulatory service.

## Deployment profiles

Public POC: [ipshakti.onrender.com](https://ipshakti.onrender.com) (free Render service).

The local profile uses CPU BGE-M3 and hybrid keyword/vector retrieval. The free Render deployment now calls Cloudflare Workers AI BGE-M3 for normalized query vectors and combines pgvector similarity with PostgreSQL full-text ranking in Supabase. All 17 passages were regenerated through Cloudflare in a separate release. Cloudflare failures fall back to text ranking over that same release. Groq remains primary; NVIDIA handles answer-provider capacity fallback. See [deployment details](deployment/README.md). CPU/model-size measurements below describe the original local profile.

## Cloudflare BGE-M3 integration

An optional `cloudflare` embedding profile calls Cloudflare Workers AI directly from FastAPI using `@cf/baai/bge-m3`. The token stays on the backend; no extra Worker is needed. The deployment uses the verified Cloudflare profile. All 11 development retrieval cases passed; this is not a held-out legal benchmark.

Setup:

1. Save `CLOUDFLARE_ACCOUNT_ID` and `CLOUDFLARE_API_TOKEN` in local `.env` (Workers AI inference permissions).
2. Run `python scripts/prepare_cloudflare_index.py`. This embeds the 17 public passages, checks source hashes, creates separate `-cloudflare-v1` rows, preserves existing releases, and runs the 11 development retrieval cases. It updates the deployment manifest only if all cases pass.
3. Configure the deployment profile with `EMBEDDING_BACKEND=cloudflare`, `EMBEDDING_MODEL=@cf/baai/bge-m3`, `EMBEDDING_REVISION=cloudflare-bge-m3-normalized-1024-v1`, and `CORPUS_RELEASE=ipshakti-poc-2026-12-03-cloudflare-v1`. Transfer the account ID and API token to private Render environment variables.

The adapter validates 1,024 finite nonzero values and normalizes the vectors. Query and passage vectors must use the same Cloudflare profile; existing local BGE and Gemini vectors are never mixed with it. Cloudflare's hosted model revision is provider-managed, not a pinned local Hugging Face commit.

If embedding fails (quota, HTTP error, timeout, missing configuration, or malformed vector), the request uses PostgreSQL text ranking over that same prepared release. A database failure is not hidden as an embedding failure. Groq generation, NVIDIA capacity fallback, and quote/support checks continue after retrieval. This path does not let the model invent evidence or browse the web.

Verification:

- Render logs: `retrieval_configuration`, `retrieval_complete ... mode=cloudflare_hybrid ... dimensions=1024`, or `retrieval_fallback ... reason=rate_limit_or_quota` followed by `mode=text_only`.
- Browser Developer Tools > Console: `[IPShakti retrieval]` includes request ID, mode, model, dimensions, passage count, latency and fallback reason. This metadata comes from the backend; it contains no prompts, credentials, or vectors.
- `/api/health` reports the configured embedding backend/model and whether Cloudflare credentials are present. It is a configuration check, not proof of successful inference. A request with `cloudflare_hybrid` proves that inference returned a validated vector and hybrid database retrieval completed.

## Implemented features

### Provider capacity handling

The runtime has no app-level request/token rate cap, queue, answer reservation, or usage-ledger dependency. Groq is primary. On provider HTTP 429, 503 or 529, NVIDIA Nemotron 3.5 Lightning regenerates the full answer using the same retrieved evidence and performs its own support check. This also applies if Groq generation succeeds but its support call hits capacity. There is one attempt per provider, with no retry loop. Invalid citations, unsupported claims, authentication errors and bad requests do not trigger NVIDIA fallback. If the final provider reports capacity, the UI says **Model at capacity. Try again later.** Provider quotas and normal response-length/time limits still apply.

All retrieved passages (up to six) remain eligible; app-budget passage trimming is removed. Gemini is not an answer fallback. Set `NVIDIA_API_KEY` server-side; `NVIDIA_MODEL` defaults to `nvidia/nemotron-3.5-lightning-30b-a3b`. NVIDIA requests use its documented direct-answer mode and schema instructions; the same Pydantic, exact-quote, citation and separate support validation apply. The private historical usage table is retained but is no longer queried by the runtime.

| Feature | Implementation |
|---|---|
| Real RAG | The local profile combines BGE-M3 pgvector search with PostgreSQL full-text search through reciprocal rank fusion. Render uses Cloudflare BGE-M3 vectors plus PostgreSQL full-text search, with text-only fallback. |
| Scoped questions | Rule-based routing selects India/International and a supported topic before retrieval. Unsupported questions are withheld. |
| Product clarification | Intended use, formulation basis and therapeutic claims support provisional product navigation. This does not establish regulatory eligibility or patentability. |
| Groq answers and validation | Groq GPT-OSS 120B generates and separately checks an answer. NVIDIA Nemotron is the capacity fallback. Gemini answer fallback is disabled. |
| Citation safeguards | Claims require retrieved evidence IDs and exact supporting quotes. Invalid quotes, citations and legal pinpoints are rejected. A separate model call checks support. |
| Inspectable sources | Citation chips open passages, source versions, dates, original URLs and answer notes. Complete PDF/original-page links appear beneath responses. |
| Source catalog | Sources & coverage groups the active documents by authority and includes demonstration questions. |
| Gradual responses | The browser reveals the verified answer word by word, then animates citations, source cards, document links and next steps in sequence. This is **not live model-token streaming**. |
| Reading behavior | Chat-only scrolling; following pauses when the reader scrolls up. Latest message resumes it. Header and composer become compact after the first prompt. Multiline input expands. |
| Interface | Inter font, monochrome light/dark themes, persisted preference, circular theme reveal where supported, animated sidebar, mobile navigation, shadcn/ui and Framer Motion. Reduced-motion preferences are respected. |
| Chat controls | New conversation, answer copying, retry for unavailable responses, Enter to submit, Shift+Enter for a new line, and jurisdiction selection in the top header. |

Conversation turns stay in browser memory and disappear on reload. The backend receives the **current question and product facts**, not the full conversation history. This is not conversational-memory RAG.

## How an answer is produced

~~~mermaid
flowchart TD
    A[Question + jurisdiction + product facts] --> B[Scope and clarification checks]
    B --> C[Profile-specific retrieval]
    C --> D[Supabase full-text search; local profile also uses BGE vectors]
    D --> E[Up to six source passages]
    E --> F[Groq generation]
    F --> G[Quote/citation validation + separate Groq support check]
    G -->|Accepted| J[Verified JSON response]
    F -->|Provider capacity| H[NVIDIA regeneration using the same evidence]
    G -->|Rejected or abstained| K
    H --> I[Same validation + separate NVIDIA support check]
    I -->|Accepted| J
    I -->|Rejected/unavailable| K[Withhold explanation; retain available evidence]
    J --> L[Word-by-word display and smooth follow scrolling]
~~~

Retrieval filters active, technically checked sources by **topic, jurisdiction, corpus release and embedding revision before ranking**. The local hybrid profile applies a 0.35 cosine-similarity threshold to semantic candidates and fuses them with keyword matches. Render uses the same hybrid ranking with Cloudflare vectors; embedding failures use keyword ranking only. Ranking is not a legal confidence score.

There is no cross-encoder reranker, live website search, automatic legal-source refresh or cross-jurisdiction fallback. Opening a full PDF does not add its contents to the index.

## Exact source coverage

The source snapshot was prepared on **3 December 2026**. “Technically checked” means provenance/extraction checks, not independent legal review or complete amendment coverage.

| Authority | Indexed material | Passages | Limit |
|---|---|---:|---|
| IP India | Patents Act Section 3(a), (d), (e), (i), (j), (p) | 6 | Selected patent exclusions only; no prior-art or patentability search. |
| WIPO | PCT Articles 1, 3, 4, 11, 27, 33 and PCT FAQ 1 | 7 | Two documents; framework explanations, not country-specific filing advice. |
| Ministry of Ayush | Drugs and Cosmetics Act Section 3(a), 3(h)(i) | 2 | Compilation through **December 2016**; definitions only, not current licensing guidance. |
| FSSAI | Ayurveda Aahara definition/exclusions, paragraph (b), order dated 1 September 2025 | 1 | Visually checked transcription of a scanned page; not full food regulations or product eligibility. |
| National Biodiversity Authority | FAQ 2: objectives of the Biological Diversity Act | 1 | Objectives only; no ABS approval, exemption, rate or obligation decisions. |
| **Total** | **Six documents from five authorities** | **17** | **Selected excerpts, not complete documents.** |

FSSAI and NBA each have one indexed passage. Those demonstrations establish the retrieval/citation connection, not difficult selection across a large corpus. Other downloaded PDFs are acquisition material and are not automatically active answer sources. Restricted TKDL records are unavailable.

The catalog reads the local generated corpus manifest; chat evidence comes from Supabase. Updating the manifest alone does not update the database.

## Resources and current limits

| Resource | Current arrangement |
|---|---|
| Embedding model | BAAI/bge-m3, revision 5617a9f61b028005a4858fdac845db406aefb181; normalized 1,024-dimensional vectors. |
| Compute | Local **CPU** embeddings, loaded lazily on first use. Embedding calls are serialized by a lock within each process. No GPU or dedicated inference service. |
| Model storage | About **2.1 GiB** for the usable local snapshot; weights alone are approximately 2,166 MiB. |
| RAM | An earlier local backend snapshot was approximately 1.75 GiB. This is not a peak measurement or verified hosting minimum; allow headroom and measure the target host. |
| Database | Supabase PostgreSQL, private ipshakti schema; exact vector search plus full-text search. Maximum three pooled connections per backend process. |
| Answer providers | Hosted Groq openai/gpt-oss-120b primary; hosted Gemini gemini-3.1-flash-lite fallback. These models are not hosted locally. |
| API usage | Normally two model calls per accepted answer: generation and support checking. Fallback adds calls. Exact account quotas, plan limits and costs have not been audited. |
| Timeouts | Provider calls use a 25-second timeout and 10-second connect timeout. Gemini retries transient 502/503/504 once. Browser request timeout: 120 seconds. Multiple failures can exhaust it. |
| Input | Questions are 5–3,000 characters; generation instructions are English-only. |
| State/privacy | This app does not persist questions/formulas. Questions and retrieved evidence are sent to the external answer provider; browser-memory storage does not mean offline/private inference. |
| Hosting | One local FastAPI process serves API and built frontend at http://127.0.0.1:8000. Deployment is in progress; see deployment/README.md for the free profile. |

**Not implemented:** user authentication/JWT, rate limiting, saved conversations, Bhashini translation, voice/native mobile apps, expert messaging, registry/TKDL searches, application filing, fees/deadlines, medical advice, full licensing/ABS guidance, export-country modules, comprehensive legal updates or production monitoring.

The approved architecture is broader than this POC. Planned modules must not be presented as implemented. Model support checking is fallible and does not replace expert review.

Known UI limitation: all abstained responses currently receive an “Outside current coverage” badge, including answer-verification failures. Read the response message and available source-drawer notes to distinguish these cases.

## Repository map

~~~text
backend/                 API, routing, embeddings, retrieval, providers, verification
frontend/src/            Chat UI, components, reveal and scrolling behavior
frontend/public/         Static favicon
frontend/dist/           Generated local app; ignored
scripts/                 Preparation, model download, ingestion and diagnostics
database/schema.sql      Private source/chunk tables, indexes and access restrictions
tests/                   Backend/source-integrity/provider regression tests
data/bootstrap/          Official PDFs and acquisition manifest
data/raw/                Downloaded source pages
data/processed/          Generated corpus and vectors; ignored
data/models/             Large pinned model snapshot; ignored
planning/                Coverage backlog, demo prompts and saved verification records
planning/archive/        Superseded reports and machine-specific UI regression draft
.env.example             Configuration names; real credentials belong only in .env
~~~

See [data documentation](data/README.md), [planning/report status](planning/README.md), and [demo questions](planning/poc-demo-questions.md).

## Run an already prepared workspace

Use **Python 3.12** and Node/npm. Run from the repository root. Preserve the existing .env and prepared model/data; ingestion is not needed just to start the app.

~~~powershell
npm ci --prefix frontend
npm run build --prefix frontend
.\.venv\Scripts\python.exe -m uvicorn backend.main:app --host 127.0.0.1 --port 8000
~~~

Open [the local app](http://127.0.0.1:8000). For frontend development, use:

~~~powershell
npm run dev --prefix frontend
~~~

Vite proxies /api to port 8000. Restart FastAPI after backend/environment changes; refresh the page after a frontend rebuild. The PORT environment setting does not override an explicit Uvicorn --port argument.

## Fresh teammate setup

~~~powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install torch==2.6.0+cpu --index-url https://download.pytorch.org/whl/cpu
.\.venv\Scripts\python.exe -m pip install -r requirements.lock.txt
npm ci --prefix frontend
~~~

Copy .env.example to .env **only when .env does not already exist**. Obtain credentials privately. Never commit keys, passwords or connection strings.

| Variable | Purpose |
|---|---|
| DATABASE_URL | Selected Supabase project's Session pooler URI; URL-encode password characters. Connections use SSL. |
| GROQ_API_KEY / GROQ_MODEL | Primary provider; default model openai/gpt-oss-120b. |
| GEMINI_API_KEY / GEMINI_MODEL | Fallback provider; default model gemini-3.1-flash-lite. |
| EMBEDDING_MODEL / EMBEDDING_REVISION | BGE-M3 and its pinned revision, written by preparation. |
| MODEL_CACHE_DIR | Local model directory; run from the root when using the relative example value. |
| CORPUS_RELEASE | Must match prepared/indexed data; currently ipshakti-poc-2026-12-03. |

Generated data and model weights are ignored and will not arrive in a normal checkout. Even with access to the populated Supabase project, a teammate needs the local model and corpus manifest. Runtime embedding loads use local files only.

### Prepare the corpus and model

Acquire the checked PDFs, or download these originals under the required filenames:

~~~powershell
New-Item -ItemType Directory -Path data/bootstrap -Force
Invoke-WebRequest 'https://www.wipo.int/documents/d/pct-system/docs-en-texts-pct.pdf' -OutFile data/bootstrap/pct-treaty.pdf
Invoke-WebRequest 'https://ayush.gov.in/assets/pdf/quality_standards/Drugs-and-Cosmetics-Act-Rules.pdf' -OutFile data/bootstrap/ayush-drugs-rules.pdf
Invoke-WebRequest 'https://www.fssai.gov.in/upload/advisories/2025/09/68b67efa6f47520250902103601289.pdf' -OutFile data/bootstrap/fssai-ayurveda-licensing-2025.pdf

.\.venv\Scripts\python.exe scripts/fetch_corpus.py
.\.venv\Scripts\python.exe scripts/expand_corpus.py
.\.venv\Scripts\python.exe scripts/download_model.py
.\.venv\Scripts\python.exe scripts/prepare_corpus.py
~~~

The base fetch rebuilds patent/PCT data. **Always run expand_corpus.py afterward** to add AYUSH/FSSAI/NBA. Manually transcribed PDF excerpts have pinned checksums. Changed files or page structures require inspection; do not bypass errors merely to complete ingestion.

For a **new, team-approved database**:

~~~powershell
.\.venv\Scripts\python.exe scripts/init_database.py --project-ref YOUR_PROJECT_REFERENCE
.\.venv\Scripts\python.exe scripts/ingest.py
~~~

Initialization checks the supplied project reference against the connection URI. The private schema enables RLS and revokes browser/public-role access. Credentials remain server-side.

Ingestion transactionally replaces chunks for the configured release. **Coordinate before changing a shared database.** Source changes require preparation and re-ingestion, not just catalog edits.

## API and maintenance

| Endpoint | Purpose |
|---|---|
| POST /api/chat | Current question, jurisdiction and facts → answered, clarification, abstained or unavailable. |
| GET /api/sources | Public local source metadata; no keys or vectors. |
| GET /api/health | Configuration/process flags, not proof of live readiness. |
| GET /api/readiness | Indexed count and this process's loaded-model/successful-answer state; resets on restart. |

| Command | Meaning |
|---|---|
| python -m pytest -q | Backend/source-integrity tests; mocked providers do not prove live model accuracy. |
| python scripts/evaluate_retrieval.py | Real Supabase/BGE-M3 retrieval on 11 development questions. |
| python scripts/evaluate_retrieval.py --offline | Diagnostic dense retrieval from local vectors; not a runtime fallback. |
| python scripts/check_end_to_end.py | Live database/embedding/provider path; costs API calls. Use --case to select cases. |
| python scripts/check_fallback.py | Real Groq generation/support on public excerpts; retrieval is mocked. |
| python scripts/check_fallback.py --case fssai-aahara-b --force-groq-failure | Injected Groq timeout with real Gemini fallback. |
| python scripts/check_generation.py | Direct Gemini-only diagnostic, not runtime provider priority. |
| python scripts/check_connections.py | Read-only database/Gemini metadata diagnostics; does not test Groq. |

Use .\.venv\Scripts\python.exe when the environment is not activated. Live diagnostics use public synthetic questions; do not add confidential formulations.

Recorded development evidence includes **61 passing backend tests**, **11/11 retrieval checks**, **3/3 Groq-primary public-excerpt cases**, and a successful forced Gemini fallback after a timeout retry. These are saved development snapshots, not held-out legal benchmarks or a current uptime guarantee. Older failed attempts are preserved in the archive.

Recent word-reveal/stagger and header-placement changes were compiled and handed over for manual behavior testing. Cleanup did not run new behavioral tests or paid-provider checks.

## Before deployment

Resolve the authentication/rate-limit approach, measure model RAM/CPU/cold-start behavior on the selected host, provision local model/data artifacts, and verify provider quotas and source scope. The [original implementation plan](planning/implementation-plan.txt) is a historical proposal; this README describes the implemented local POC.
