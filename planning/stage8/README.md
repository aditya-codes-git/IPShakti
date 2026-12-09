# Stage 8 — production release

## Scope

Promote the tested Stage 7B application to the existing free Render production
service. No new hosting resources, legal approvals or bulk-source activation.

## Preparation completed

- Production previous commit: `d82c63215980e909ee2a366a085d8ab92cbfcfd5`.
- Staging application tested: `c338a05955036041555f83c45fdb1d919a1302a1`.
- Rehearsed migrations in a rolled-back production transaction, then applied.
- Preserved all 393 stored passages and their vectors, six conversations and six
  turns at migration time. The selected release has 342 eligible passages;
  older stored releases remain available for rollback.
- Imported immutable public-source registry metadata from the frozen manifest.
  This is technical screening, not independent legal approval.
- Configured Cloudflare BGE-M3 explicitly, issue-based retrieval and the dedicated
  Groq 20B language credential. Production retains its own Supabase database/Auth.
- Private previous environment snapshot: ignored
  `tmp/production-release-rollback.json`. It contains secrets: never commit/share.

## Reproduce schema preparation

Run `python scripts/prepare_production_release.py` for a rollback-only rehearsal.
Add `--apply` only for an explicitly authorized production release. It validates
the production project, matching frozen corpus, storage margin, original chat
content, vectors, eligible count and private registry permissions before commit.
It never copies staging users or chats and never marks evidence legally approved.

## Rollback

Restore the previous Render environment from the private snapshot, then deploy
the previous commit above. Retain the expanded schema, public-source registry and
all user data. Do not drop new columns/tables or reset Git history. Reverting the
application does not undo newly created user content or external API consumption.

## Acceptance boundaries

Local provider checks and earlier staging checks are recorded under `stage7`.
Public HTTP checks cannot prove signed-in generation, Google OAuth, native-language
quality, legal accuracy or concurrent-user capacity. Those checks must be reported
separately; a successful deployment alone is not market-readiness certification.

Migration receipts: `production-rehearsal.json`, `production-migration.json`.
Deployment verification is recorded separately after Render reports live.

## Release result

- Production commit `80f070a0d0dd5ec5af2221f82fe285125b89b800` is live.
- Render deploy: `dep-dccpi3l9el5s73cm909g`.
- Full backend suite: **419 passed, 29 skipped**. Frontend build passed.
  Skips are opt-in database tests; production migration preservation was checked
  separately against the actual database.
- Public health, source manifest, frontend assets and anonymous API restrictions
  passed. Startup logs confirm Cloudflare BGE-M3 is configured.
- A local probe using actual production Render environment values called
  Cloudflare successfully (normalized 1,024 dimensions) and exercised both
  PostgreSQL hybrid and keyword retrieval, with 342 eligible passages.
- Render did not queue the pushed commit automatically during observation, so
  one explicit commit-pinned deployment was triggered through its API.

### Remaining live acceptance

Sign in at https://ipshakti.onrender.com/ and test an English question, then a
Hinglish follow-up, saved-chat reopening and voice input. Google login and
signed-in inference were not exercised by the agent. Readiness currently reports
342 indexed passages but `generation_live_tested=false`: a newly started process
cannot report end-to-end readiness until an actual successful answer runs.
This is recorded as an outstanding check, not hidden as a passing inference test.

Receipts: `production-deployment.json`, `production-http.json`,
`production-retrieval-check.json`. Earlier staging failures remain in `stage7`.
