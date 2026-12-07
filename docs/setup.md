# Development setup

## Existing local BGE-M3 workspace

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

## Fresh local BGE-M3 setup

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
| SUPABASE_URL / SUPABASE_PUBLISHABLE_KEY | Required for sign-in; public project URL and publishable key, not a service-role secret. See [auth setup](auth.md). |
| GROQ_API_KEY / GROQ_MODEL | Complex-question provider and language work; default openai/gpt-oss-120b. |
| NVIDIA_API_KEY / NVIDIA_MODEL | Normal-question provider and chat titles; default nvidia/nemotron-3.5-lightning-30b-a3b. |
| CLOUDFLARE_ACCOUNT_ID / CLOUDFLARE_API_TOKEN | Required only for the hosted Cloudflare embedding profile. |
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


For the deployed Cloudflare profile, see [deployment setup](../deployment/README.md) and the [root quick start](../README.md#run-locally-with-cloudflare).
