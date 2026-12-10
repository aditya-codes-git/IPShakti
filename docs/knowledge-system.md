# Stage 2: maintained legal knowledge

## What is implemented

| Capability | Behaviour |
|---|---|
| Immutable originals | Cached official bytes and SHA-256 hashes are archived privately. The live URL is labelled separately because it can change. |
| Provision identity | Documents, snapshots, provision identities and exact-text versions are separate records. |
| Replacement URLs | Register a new snapshot URL against an existing instrument with matching authority/jurisdiction; its provision identities can remain stable. Existing legacy IDs are not silently merged. |
| Review workflow | Discovery, extraction, technical checks, independent legal approval, activation, supersession and quarantine are distinct actions. |
| Legal dates | Explicit `legal_as_of` requests require verified effective intervals. The upper boundary is exclusive. |
| Source manager | Authorized accounts get **Source review** in the sidebar: original preview/download, extracted passages, tables, decisions and audit history. |
| Table preservation | Local extraction retains cells, row/column spans, bounding boxes, candidate headers, unit labels and page-tail/footnote text. |
| Change discovery | Manual UI checks, a bounded CLI job and a manually dispatched GitHub workflow detect byte changes without publishing them. |
| Publication | A separate reviewer-authorized CLI indexes only eligible approved versions into an immutable supplementary release. |
| Rollback | Clear `KNOWLEDGE_EXTRA_RELEASE` to exclude that supplementary index. Disable `KNOWLEDGE_ENABLED` and deploy the earlier app to restore the baseline path. |

## Current data: read this first

- The existing **342 passages** remain intact, with **13 scoped snapshots** across **12 document identities**.
- **12 snapshot records** have archived, hash-checked original bytes. The legacy IP India Section 3 HTML record lacks an archived original; its live URL is not archival proof.
- All 342 provisions inherit the earlier **technical** screening. **None has independent legal approval or verified effective dates.**
- Three selected FSSAI pages produced three table candidates. They remain unreviewed and outside the answer index.
- The full metadata/dependency audit flagged **165 passages** for dependency review. This is a triage count, not an error or accuracy rate.
- Default questions still use the bounded dated-snapshot corpus. Selecting a legal date may correctly return no reviewed evidence. Missing evidence does not establish that no legal rule exists.

## July 2025 recipe supplement

[Recipe integration](aahara-recipes.md) adds 91 recipe entries and three order passages. The owner explicitly attested review and authorized publication. That attestation is recorded without claiming verified independent professional qualification. The original 342 technically screened passages remain unchanged. Supplement selection is explicit and reversible.

## Roles

`KNOWLEDGE_ADMIN_USER_IDS` grants source management. `KNOWLEDGE_LEGAL_REVIEWER_USER_IDS` is a separate server-side UUID allowlist; it starts empty. Browser-editable user metadata never grants either role.

Source managers can register official URLs, compare extractions and quarantine content. They cannot legally approve, activate or supersede provisions. A qualified independent reviewer must be arranged by the team before that second role is configured. An allowlist is an authorization control, not proof of professional qualification.

Quarantine excludes the affected evidence. Content edits require a new immutable snapshot/version/artifact. Reviews use revision checks, and audit events are append-only. Re-running imports never restores a quarantined record automatically.

## Review and publication flow

```mermaid
flowchart LR
  URL[Allowlisted official URL] --> Bytes[Archived immutable bytes]
  Bytes --> Extract[Unreviewed extraction candidates]
  Extract --> Technical[Technical checks]
  Technical --> Legal[Independent legal review and dates]
  Legal --> Active[Activate reviewed provision]
  Active --> Publish[Explicit BGE-M3 publication]
  Publish --> Select[Select supplementary release on staging]
  Extract --> Quarantine[Quarantine uncertain content]
  Technical --> Quarantine
  Legal --> Quarantine
```

Publication requires exact source text, a technically checked original, reviewed dates, reviewed table dependencies, the pinned normalized 1024-dimensional Cloudflare profile and a bounded tokenizer input. Oversized provisions are rejected; they are not truncated. A published release is sealed in the audit ledger. Adding content requires a new release ID.

Both RRF branches use the same source/date/table gate. Archived and current intervals are tested with synthetic versions. For ordinary snapshot mode, only the frozen legacy technical snapshot or currently applicable active versions are eligible. Drafts, quarantined sources and unreviewed table dependencies fail closed. Oversized structured-table context is excluded pending a smaller, independently reviewed extraction unit.

Date selection is explicit through **Sources & coverage** or the `legal_as_of` API field; natural-language date interpretation is not introduced in this stage. The backend rechecks evidence eligibility after generation, so a concurrent quarantine cannot leave a newly generated answer supported by revoked evidence.

Proposed parent, proviso, explanation and cross-reference links do **not** establish legal applicability. Supersession needs a reviewed successor and a matching effective boundary. A future version cannot silently replace a historical interval.

## Commands for the team

All database-writing commands below explicitly target `.env.staging`. They do not run during application startup or Docker build.

```powershell
# Apply the two CLI-created, hash-recorded forward migrations.
.\.venv\Scripts\python.exe scripts/apply_knowledge_migration.py

# Idempotent baseline import; preserves source text, vectors and chats.
.\.venv\Scripts\python.exe scripts/seed_knowledge.py --apply

# Review register, dependency audit and candidate manifest.
.\.venv\Scripts\python.exe scripts/audit_knowledge_coverage.py
.\.venv\Scripts\python.exe scripts/export_knowledge_register.py

# Report only; --store records unreviewed changes in staging, never activates.
.\.venv\Scripts\python.exe scripts/watch_knowledge.py --limit 3
```

Install `requirements-ingestion.txt` locally for PDF layout work. Render does not install these parser dependencies or local embedding weights.

Publication also needs the pinned BGE-M3 `tokenizer.json` at `data/models/bge-m3/5617a9f61b028005a4858fdac845db406aefb181/tokenizer.json`. Existing local data preparation already provides it. On a fresh clone, obtain [that single pinned tokenizer file](https://huggingface.co/BAAI/bge-m3/resolve/5617a9f61b028005a4858fdac845db406aefb181/tokenizer.json) and create the matching directory; model weights are not needed for Cloudflare publication. A missing tokenizer fails closed rather than estimating the input budget.

Use `scripts/extract_knowledge_tables.py --snapshot <id> --pages 18,20,21 --store` for a bounded table candidate run. The archived file determines valid page numbers. The page-tail candidate may contain ordinary text rather than footnotes; headers on continuation pages may be incomplete. Check the full original and adjacent pages before approval.

Use `scripts/create_provision_candidate.py --snapshot <id> --locator <actual-pinpoint> --pages <contiguous-pages> --start <exact-source-marker> --end <next-source-marker>` to prepare exact, unreviewed provision text. Attach required table artifacts with repeated `--table-id` arguments. It does not approve the extraction or create answer vectors.

The GitHub workflow definition is prepared on the draft integration branch. Normal manual dispatch needs the workflow to be available on the default branch; no automatic schedule was enabled. UI and CLI checks can be used independently now.

Only after authenticated reviewer approval and activation:

```powershell
.\.venv\Scripts\python.exe scripts/publish_knowledge_release.py --release knowledge-<unique-reviewed-release> --version <approved-version-id> --reviewer-id <authorized-reviewer-uuid>
```

This privileged operational command requires the configured reviewer authorization and existing recorded legal approvals. It does not authenticate a browser session or independently verify the operator's professional identity. Coordinate publication with the reviewer; never impersonate another reviewer. It consumes Cloudflare embedding quota. Only then set `KNOWLEDGE_EXTRA_RELEASE` to the sealed ID on staging. Keep the original corpus release/model/revision unchanged. A blank extra-release setting rolls back the added index without deleting data.

## Migration and rollback limits

The registry migration expands the private `ipshakti` schema, adds nullable `legal_as_of` to saved turns and leaves old records intact. The publication migration allows only one-time, content-matching index/table attachments. Original bytes, provision wording and extracted table payloads remain immutable. New tables have RLS enabled and direct public/client grants revoked.

Old application versions ignore the added schema. Reload browsers after an application rollback: old backends do not understand new legal-date request fields. Source/date review records and saved dates remain stored for a later compatible deployment. No destructive schema down-migration or production database change was performed.

## Evidence and remaining gates

See [Stage 2 reports](../planning/stage2/README.md). Automated tests cover authorization, immutable content, audited transitions, interval boundaries, identical lexical/vector filtering, publication sealing and saved-chat compatibility. Synthetic legal approvals are rolled back; they are not real legal review.

The source-manager UI is compiled and its API is checked locally using simulated identities with real staging reads. Real browser interaction, PDF embedding behaviour, user OAuth and human legal interpretation need team acceptance. No OCR-accuracy, table-accuracy or legal-accuracy percentage is claimed. The sampled layout benchmark has no independently reviewed ground truth.

Implementation references: [Supabase RLS](https://supabase.com/docs/guides/database/postgres/row-level-security), [pdfplumber table geometry](https://github.com/jsvine/pdfplumber). These describe tools, not the legal validity of the indexed material.
