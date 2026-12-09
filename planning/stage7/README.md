# Stage 7: production hardening

First engineering batch is live on [staging](https://ipshakti-staging.onrender.com/), app commit `856860a08baf4675f6008f7c056a770f6a8306e0`. [Deployed checks](deployment-check.json) passed for health markers, eligible inventory, headers and unauthorized operator access. Readiness was correctly false immediately after restart: no checked answer had run in the new process. Signed-in operator access remains unverified in deployed HTTP. Production promotion is not authorized by this evidence.

## Implemented in this release

| Area | Behavior |
| --- | --- |
| Source readiness | Counts only passages eligible for retrieval, applying source active/review, release/revision and knowledge lifecycle gates. Previously a raw indexed-row count could remain positive after source withdrawal. |
| Source inventory | The operator response lists selected source records, versions, checked dates and eligible/indexed counts. A checked date is not proof of current legal validity. |
| Operator access | `GET /api/operations/status` requires a verified Supabase session and membership in server-configured `KNOWLEDGE_ADMIN_USER_IDS`. Client profile metadata cannot grant access. |
| Runtime measurements | Current-process, last 300 chat HTTP completions: application/HTTP status counts, retrieval mode, translation status, reported tokens, provider error attempts and p50/p95 server answer latency. No prompts, user IDs or speech capabilities are retained by this collector. |
| Stream accounting | Verified response streams record their completion through the same request trace sink; opening an HTTP 200 stream is not treated as an already successful answer. |
| Failure behavior | Inventory queries are serialized and cached for 30 seconds, including failures; stale cached success is replaced after a failed refresh. Inventory locking does not block metrics collection. A metrics collector failure cannot fail a user's answer. |
| Browser/API boundaries | API responses default to private/no-store while preserving existing no-store directives. Adds nosniff, deny-framing and origin-based cross-site referrer headers. |
| Secret scanning | Existing scanner now includes private Render API keys and `.env.render`. Values never appear in the report. |
| Quality evaluation | Twelve synthetic development scenarios, explicit case selection and no implicit provider spending. Checks dispositions, languages, quotations, citations, context and visible issue coverage. All expectations remain unreviewed. |

The collector is bounded memory, not a persistent monitoring system, billing ledger, concurrency load test, acoustic speech measurement or legal-quality score. Restarts clear metrics. Missing provider token fields cannot be reconstructed. Already deployed signed-in answers are not copied into evaluation fixtures.

## Operator API

Use the signed-in source-management administrator account with a normal bearer session to call `/api/operations/status`. It returns private aggregate telemetry and source inventory. Do not paste bearer sessions into chat or commit them. No extra admin access has been granted.

The existing public `/api/readiness` response uses the same cached eligible inventory total but does not expose the private operator report. A previous successful answer only proves that this process answered at least once; it does not guarantee that the next provider request will succeed.

No new external service, paid resource, model or database migration is required. Roll back the application commit to remove these additions; no saved chat/source data is dropped.

## Reproduce engineering checks

List cases without making provider calls:

```powershell
.\.venv\Scripts\python.exe scripts/evaluate_stage7.py
```

Run explicitly selected synthetic cases through local updated code with isolated staging sources/providers:

```powershell
.\.venv\Scripts\python.exe scripts/evaluate_stage7.py --run --case followup-chain --case hinglish --case compound --case injection
.\.venv\Scripts\python.exe scripts/check_stage7_database.py
```

Runs write separate JSON reports under `runs/`; a failed engineering gate exits nonzero. The DB checker only uses `.env.staging`; its source deactivation probe and every write roll back. It checks schema/table privileges, RLS enablement and readiness exclusion. This does not replace application two-account tests or a penetration test.

The original Stage 1 holdout remains separate and was not used in these new development runs. Passing these mechanical checks does not establish legal correctness or native-language quality.

## Evidence and open gates

- Backend integration suite with DB opt-in off: **402 passed, 29 skipped**. Database checks were separately exercised in the focused run below; the skip count is not a pass count.
- Focused operations/auth/ownership/source/speech/dataset checks: **78 passed**, including rollback-only isolated staging DB tests.
- Additional quality-gate/operations tests: **9 passed** (operations checks overlap the focused run).
- Staging inventory: **342 eligible/indexed passages, 13 scoped source records**. This is not 13 distinct legal instruments.
- `database-check.json`: all four checks passed. Private tables had RLS enabled, browser roles had no schema/table access, and source withdrawal reduced the eligible count inside the rollback transaction.
- `../stage1/secret-audit.json`: zero current-file matches and zero history categories. Previously disclosed keys still require owner rotation; a clean scan does not revoke them.
- Live-provider development evaluation: **3 of 4 scenarios passed**. Follow-up chain, compound question and source-injection scenario passed their engineering gates. Hinglish failed after Groq returned **HTTP 429** and NVIDIA fallback failed translation integrity checks; checked English was retained. See the recorded run rather than treating this as a passed release gate.

The first run's saved synthetic responses were subsequently rechecked for exact quote occurrence and two-issue compound coverage, without additional inference. The initial run predates the runner's new source-fingerprint field; later runs record a code fingerprint as well as Git commit and corpus profile.

## Remaining Stage 7 work

1. Resolve and measure translation behavior under actual provider quota/outage conditions. Keep failed runs; do not weaken meaning/reference checks to force green results.
2. Complete the remaining development cases, then separately schedule the untouched holdout and independent review.
3. Validate signed-in operator access and user flows against the deployed staging release. Automated local auth overrides do not prove deployed OAuth.
4. Perform broader access/retention/deletion and injection review; independent legal and Hindi/Marathi native review remain external gates.
5. Measure concurrent traffic, first-audible and complete speech latency on devices. No capacity or speed guarantee is established here.
6. Add durable alerting, named incident owners, backup retention and a restore rehearsal before production promotion. Backups/restores have not been configured or certified in this release.
7. Promote only an explicitly accepted release. Production has not been changed by this stage.
