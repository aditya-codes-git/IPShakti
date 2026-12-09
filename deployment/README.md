# Free Render deployment

The Docker image builds React and FastAPI without local model weights. Render calls Cloudflare Workers AI `@cf/baai/bge-m3` and combines normalized 1,024-dimensional vectors with PostgreSQL full-text search. Difficulty rules choose NVIDIA Nemotron for normal questions and Groq GPT-OSS for complex ones, with capacity fallback and bounded quality escalation. See [routing and languages](../docs/routing-languages.md).

## Separate index and rollback

Cloudflare release: `ipshakti-poc-2026-12-03-cloudflare-v1`. Profile: `cloudflare-bge-m3-normalized-1024-v1`. All 17 passages were embedded through Cloudflare; all 11 development hybrid-retrieval cases passed. Existing BGE and Gemini releases are preserved and never mixed with Cloudflare query vectors. The hosted model revision is provider-managed.

Cloudflare timeout, quota, authentication and malformed-response failures use text ranking over this same release. Database failures remain errors. Roll back to text-only by setting `EMBEDDING_BACKEND=lexical` while keeping this release and revision. Local BGE requires its original matching profile and sufficient RAM.

Render logs show `retrieval_complete ... mode=cloudflare_hybrid ... dimensions=1024` or `retrieval_fallback` followed by `mode=text_only`. Browser Console logs `[IPShakti retrieval]` include request ID, mode, model, dimensions, passage count, latency and fallback reason. No prompts, credentials or vectors are logged.

## Runtime

Login also requires `SUPABASE_URL` and `SUPABASE_PUBLISHABLE_KEY` in the service environment. These are runtime public client configuration; Google credentials stay in Supabase. `/api/chat` requires a valid signed-in bearer session. See [auth setup and checks](../docs/auth.md).

Saved chats use the private Supabase tables in `database/chat_history.sql`, applied explicitly before deploying this feature. NVIDIA also generates short chat titles in the background. No additional environment variables are needed; see [chat history](../docs/chat-history.md).

The language release adds a backward-compatible `language` field to saved turns through the same SQL. Apply that additive update explicitly before deployment. It preserves existing chat rows and does not re-embed the corpus. Supported answer languages: English, Hindi and Marathi.

Render environment variables contain the required DATABASE_URL, GROQ_API_KEY, NVIDIA_API_KEY, CLOUDFLARE_ACCOUNT_ID and CLOUDFLARE_API_TOKEN secrets. Non-secret hosted-profile settings are in Dockerfile. The .dockerignore excludes local .env files, models and generated artifacts. No ingestion or schema changes run during build/startup.

The app binds 0.0.0.0:$PORT with one worker. /api/health checks process/configuration; a successful chat and /api/readiness are needed to verify the full deployed path. The local deployment image should be checked with a 512 MB memory limit.

## Free-tier constraints

Free Render compute can sleep after 15 idle minutes and shares monthly free instance hours/build/bandwidth quotas with other services. Cloudflare daily inference quotas and Groq answer-provider limits still apply; NVIDIA provider quotas also apply. Free-tier pricing availability does not prove the account has unlimited free usage. No paid service, disk or new database is required for this profile.

## Voice and packaging release

Reapply the additive `database/chat_history.sql` update before deploying: it adds `input_type` and `input_context` to saved turns. The team database has received this update. Existing chats and ownership policies are preserved.

Media uses the existing private `GROQ_API_KEY`; optional model overrides are listed in `.env.example`. Pillow is included for image validation and metadata removal. No local audio, vision or embedding model weights are added. Read [feature limits and checks](../docs/voice-packaging.md).

## Phase 5 staging release

Apply `database/chat_tools.sql` before this backend. It preserves chats, adds pin metadata and aligns short-question validation. See [migration, configuration, evidence and rollback](../planning/stage5/README.md). Speech/audio remains transient; no persistent disk or local GPU model is introduced.
