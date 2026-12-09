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
