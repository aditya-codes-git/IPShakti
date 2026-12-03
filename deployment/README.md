# Free Render deployment

The Docker image builds the same React UI and FastAPI API but omits PyTorch and local BGE-M3 weights to fit a free 512 MB web service. The Render instance uses PostgreSQL full-text ranking over the 17 reviewed passages because the hosted Gemini embedding API returns a location restriction from Render. This is still retrieval-augmented generation, but the public deployment does not use vector similarity at query time. Local development retains hybrid keyword and BGE-M3 vector retrieval. Groq remains the primary answer model; Gemini remains the answer fallback where available.

## Separate index and rollback

The Render text search uses the separately prepared release ipshakti-poc-2026-12-03-gemini-v1 and revision gemini-embedding-001-1024-retrieval-v1. Its stored vectors are not queried by this deployment. They are never compared with BGE-M3 vectors. scripts/prepare_hosted_index.py embedded the same 17 public passages with RETRIEVAL_DOCUMENT, created separate chunk IDs, checked the existing source hashes, preserved the original BGE release and ran the 11 development hybrid retrieval cases. Free-host text retrieval finds the expected passage within the six returned results for all 11 development questions; 10 appear in the first three. This small development set is not a legal quality benchmark.

Local .env and the default local embedding profile remain unchanged. The deployment corpus snapshot has the hosted release. Reverting to BGE requires selecting the original profile and a host with enough RAM; do not merely change the model name against the hosted index.

## Runtime

Render environment variables contain only the required DATABASE_URL, GROQ_API_KEY and GEMINI_API_KEY secrets. Non-secret hosted-profile settings are in Dockerfile. The .dockerignore excludes local .env files, models and generated artifacts. No ingestion or schema changes run during build/startup.

The app binds 0.0.0.0:$PORT with one worker. /api/health checks process/configuration; a successful chat and /api/readiness are needed to verify the full deployed path. The local deployment image should be checked with a 512 MB memory limit.

## Free-tier constraints

Free Render compute can sleep after 15 idle minutes and shares monthly free instance hours/build/bandwidth quotas with other services. Groq answer-provider limits still apply; the Gemini answer fallback may face the same location restriction. Free-tier pricing availability does not prove the account has unlimited free usage. No paid service, disk or new database is required for this profile.
