# Stage 1: baseline and safe releases

**Status: implemented; automated checks and the protected staging preview are verified.** See `completion.json` for evidence and remaining human gates. Production is not the target of this stage.

Preview: https://ipshakti-staging.onrender.com/ . Enter `STAGING_ACCESS_TOKEN` from your private dotenv file, then use a separate staging account. Google sign-in needs the staging provider configuration; do not expect production's Google setup to carry over.

## Prepared

| Area | Files | What is prepared |
|---|---|---|
| Capabilities | `capabilities.json` | Versioned source inventory, feature boundaries and exclusions. |
| Evaluation | `../../evaluation/stage1-candidates.json` | 70 synthetic candidate scenarios: 60 development, 10 holdout. Every case is unreviewed. |
| Runner | `../../scripts/stage1_baseline.py` | Offline inventory by default; explicit opt-in for staging provider/database diagnostics. |
| Staging | `../../backend/staging.py`, `../../backend/config.py` | Separate project identity guard, team gate and private/noindex responses. |
| Measurements | `../../backend/telemetry.py` | Request IDs, stage durations/outcomes and allowlisted numeric usage. |
| Regression checks | `../../tests/test_stage1_controls.py`, `../../tests/test_evaluation_dataset.py` | Isolation, trace privacy, review provenance and dataset checks; final results in `completion.json`. |

Paths in the table are relative to this directory. Existing earlier `planning/*live*.json` files are historical evidence, not validation of these changes.

## Finish staging setup

1. Open the ignored `.env.staging` in the repository root. The staging Supabase URL and publishable key are already supplied.
2. Copy the **staging project's** database connection URI from Supabase Connect into `DATABASE_URL`. Use its database password, URL-encoding special characters. Never reuse the production URI.
3. Generate a random password of at least 32 characters in a password manager. Save it as `STAGING_ACCESS_TOKEN`. This is our team gate password, not a Supabase API token. Keep it separate from the database password.
4. Separate provider credentials are preferred. The user explicitly authorized sharing the existing Groq, NVIDIA and Cloudflare credentials and quotas for this stage. The four optional media flags start disabled.
5. Set `IPShakti_ENV_FILE` to `.env.staging` **before** importing or starting Python. Restart after configuration changes. Process environment variables override dotenv values; remove inherited production overrides first.

Local startup uses the built frontend and backend on one loopback origin:

```powershell
.\scripts\run_staging.ps1 -Build
```

Open `http://127.0.0.1:8000`, enter the team access token, then sign in. This launcher explicitly permits HTTP cookies only for a loopback URL and loopback peer, and binds to loopback. Remote staging still uses Secure cookies. Team access opens the surface; normal Supabase sign-in is still required. Configure OAuth redirects for the separate staging domain/project before testing sign-in. Never set `STAGING_LOCAL_HTTP=true` in Render.

The confirmed staging project has received `database/schema.sql`, `database/chat_history.sql` and the existing 342-passage release with normalized 1024-dimensional Cloudflare vectors. No production user data was copied. The versioned SQL files and SHA-256 fingerprints in the baseline inventory form this stage's migration inventory; Stage 1 adds no application tables of its own. Reapply only reviewed, compatible SQL to an explicitly selected project.

## Repeat the checks

Earlier execution was deferred after approval review was unavailable. The user's later request to complete Stage 1 resumed execution. Reports distinguish automated checks from human acceptance and legal review.

For another candidate release:

1. Run the new focused tests and applicable existing backend, authentication, conversation, media and retrieval regression suites.
2. Run `python scripts/stage1_baseline.py` for offline inventory. This creates a report; no provider or database calls occur by default.
3. Review the report, code diff and staging identity. Run a small development diagnostic only after credentials, schema and corpus are ready:

```powershell
python scripts/stage1_baseline.py --live --allow-unreviewed --max-cases 5 --env-file .env.staging
```

The live runner requires staging configuration. It calls the backend service directly: it does **not** test HTTP authentication, browser behaviour or production. It uses provider quota. Locator presence and dispositions are diagnostics, not legal correctness scores. Cases marked manual need separate browser/API/security checks. Leave the holdout unused while tuning.

4. Arrange a qualified independent reviewer. Check decisive facts, authoritative sources, amendment dates, expected disposition and unacceptable conclusions. Record reviewer/date only after actual approval. Never mark an AI-generated expectation as independently reviewed.
5. Create an isolated Render preview only after checks pass. Use separate secrets and the staging project; inspect effective configuration without printing values. No paid plan is authorized.
6. Verify real query embeddings, matching vector profile, hybrid retrieval, failure fallback, authentication and account isolation on that preview. Check sign-in, history, uploads and speech manually.

`python scripts/check_staging_http.py` verifies the protected preview without signing in or invoking models. Add `--local` for a temporary built-app loopback check that stops its server automatically. These checks intentionally do not claim real user OAuth or inference through an authenticated preview session.

The gate covers `/api/health` too. Staging's unauthenticated `/healthz` returns only `ok`, with no database, provider or configuration details; use it for an infrastructure process probe. It does not prove inference readiness.

## Measurements and privacy

The new `request_metrics` events contain request ID, route template, environment, HTTP status, elapsed time, nested stage timing/outcome and allowlisted numeric usage. Chat traces also include application disposition, corpus/embedding profile and provider routing. Provider attempts include model, prompt-template SHA-256 and safe failure type/status, so bounded retries and escalation can be inspected. Unknown token counts remain `null`. Stage times overlap; do not add them as independent wall-clock totals. A 200 response may still contain an abstention or service-unavailable application result.

Prompts, answers, formula details, bearer tokens, user IDs and provider bodies are not captured by this new trace helper. This is not a claim that all existing application/dependency/access logs have passed a privacy audit. Review saved-chat data and log retention separately. Provider-reported usage is incomplete across call paths; no money cost or complete account-wide quota figure is claimed.

## Release and rollback

- Keep a known-good commit and effective non-secret configuration manifest before any release. Record the eventual deploy ID and corpus release.
- Stage 1 introduces no new SQL migration. Do not modify or delete existing production tables, chats, vectors or indexes to test staging.
- Deploy backend changes only after regression and staging checks pass. Backend media flags can disable optional endpoints; they do not yet hide every frontend control.
- On regression, restore the previous application commit and configuration. Do not roll back database data by deleting user records. Staging resources can remain isolated while investigating.
- Changing the team token invalidates existing staging gate cookies. Rotate it separately from Supabase and provider credentials.
- Before production promotion, establish database backup/restore evidence and a compatible migration plan for any later schema changes.

## Remaining exit gates

- [x] Tests executed: 243 backend/database checks, 5 voice checks and frontend production build passed.
- [x] Separate staging database/schema/index identity verified; four private tables have RLS enabled and no direct client SELECT grants.
- [x] HTTPS staging preview deployed; team gate and missing-bearer rejection verified. Actual Google/user browser sign-in is still a manual acceptance gate.
- [x] Baseline measured against pinned source hashes, corpus and model profile; five development cases used Cloudflare hybrid retrieval.
- [ ] Independent legal review arranged and candidate expectations approved.
- [x] Initial threat model, failure owners, release checklist and source rollback rehearsal prepared/recorded.
- [ ] Previously disclosed private provider credentials rotated by account owners.

The engineering implementation is verified. Full Stage 1 sign-off remains open until the human gates above are met; this is not production/legal qualification.

Engineering completion and independent legal approval are separate. The user deferred the reviewer; all 70 candidate cases stay unreviewed even when technical checks pass.
