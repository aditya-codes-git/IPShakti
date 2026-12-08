# Stage 1 security and operations register

Draft risk register from source inspection, not a penetration-test report. Severity describes impact and priority; it does not prove exploitability.

| Priority | Threat or failure | Current boundary | Required evidence / next action |
|---|---|---|---|
| Critical | Staging writes to production data | Draft configuration guard checks project URL and database identity | Negative configuration tests; verify actual connection/project before migrations and ingestion. |
| Critical | Cross-account chat access | Existing auth and owner-scoped chat persistence | Two-user create/read/update/delete tests, forged ID tests and database policy review. |
| High | Leaked credentials | Ignored dotenv files; new trace helper excludes secret payloads | Scan tracked files/history safely, rotate previously shared keys through provider owners, record completion without values. No rotation performed here. |
| High | Prompt injection in questions, labels or documents | Structured generation and evidence checks | Adversarial candidate evaluation; verify documents cannot trigger tools or change instructions. |
| High | Incorrect legal conclusion or outdated law | Quotes, source locators, bounded corpus and abstention | Independent reviewer, amendment/version checks, conflicting-source and missing-exception cases. |
| High | Unbounded public provider use | Normal user auth; staging team gate is an extra boundary | Account/IP abuse controls, upload limits and provider budget alerts need separate review; no claim of complete protection. |
| High | Wrong embedding profile | Explicit model/revision/release validation | Check dimensions, finite vectors, stored profile and both retrieval branches against staging data. |
| Medium | Cloudflare outage or quota exhaustion | Existing lexical fallback | Inject timeout/429 and verify user-visible retrieval mode; no silent hybrid claim. |
| Medium | Answer provider outage | Existing bounded provider routing/fallback | Inject supported failures and verify no retry storm or unsupported answer. |
| Medium | Upload and speech abuse | Existing media endpoints plus new backend switches | MIME/signature/size tests, extraction failure tests and TTS content-only checks. |
| Medium | Private data in logs or exports | New allowlisted measurement events | Review existing logs, HTTP access logs, saved chats, export retention and deletion policy. |
| Medium | Staging exposed or indexed | Draft team gate, noindex and no-store | Verify every HTTP surface; robots/noindex are not access controls. Team password needs high entropy. |
| Medium | Deployment regression | Isolated preview planned | Tests, pinned release, known-good deploy record and rollback rehearsal. |

## Data flow and trust boundaries

User browser authenticates with Supabase Auth. Backend validates the user before protected chat/media/history operations. Questions may be normalized by a provider, embedded by Cloudflare and searched against the selected Supabase corpus. Retrieved passages are untrusted input to generation. Generated claims pass citation/quote and support checks before display; checks do not guarantee legal truth. Saved conversations persist under the authenticated account. Images and audio reach the configured media provider when the user invokes those features. English speech text reaches Groq Orpheus.

Staging adds a separate team gate before these flows. It must use a different Supabase database/Auth project and intended staging credentials. Never copy production user chats into staging as evaluation fixtures.

## Credential inventory (names only)

| Variable | Purpose | Owner / handling |
|---|---|---|
| `DATABASE_URL` | Privileged backend PostgreSQL connection | Database owner; staging URI must identify staging project. Never send to frontend. |
| `SUPABASE_URL`, `SUPABASE_PUBLISHABLE_KEY` | Public auth configuration | Project owner; public key is not a database password or admin credential. |
| `STAGING_ACCESS_TOKEN` | Independent team gate and cookie signing | Team lead; random 32+ characters, password manager, rotate to revoke cookies. |
| `GROQ_API_KEY` | Generation and optional speech/vision helpers | Provider owner; separate staging key where possible. |
| `NVIDIA_API_KEY` | Nemotron generation | Provider owner; separate staging key where possible. |
| `CLOUDFLARE_ACCOUNT_ID`, `CLOUDFLARE_API_TOKEN` | Hosted BGE-M3 embeddings | Cloudflare owner; least required permissions. Account ID is not a secret token. |
| `GEMINI_API_KEY` | Historical compatibility configuration | Not required for intended Cloudflare/Groq/NVIDIA profile; review and revoke unused credentials separately. |

No secret values belong in this register, reports, git commits or chat. Rotation is pending owner action; this document does not certify rotation or least privilege.

Run `python scripts/stage1_secret_audit.py` to scan tracked/unignored files and git history for known private values and selected key patterns. It emits paths/categories only, never matching values. A clean result cannot revoke credentials previously disclosed in chat.

## Trust diagram

```mermaid
flowchart LR
  Browser[User browser] --> Gate[Staging team gate]
  Gate --> API[FastAPI: bearer validation]
  Browser --> Auth[Separate staging Supabase Auth]
  API --> Auth
  API --> CF[Cloudflare BGE-M3]
  API --> DB[Separate staging PostgreSQL: corpus and account-owned chats]
  DB --> Evidence[Retrieved evidence: untrusted content]
  Evidence --> LLM[Nemotron or GPT-OSS]
  LLM --> Checks[Citation and support checks]
  Checks --> Browser
  API --> Media[Optional Groq media APIs]
```

The staging database/auth boundary is separate. Provider credentials and quotas are shared with production by explicit user authorization; staging provider usage is therefore not quota-isolated.

## Incident handling

Stop the affected optional integration with its backend feature flag when applicable. Preserve non-sensitive request IDs, error types, release IDs and timestamps. Revert application/configuration changes when regression is release-related. Rotate exposed credentials through the owning provider. Verify recovery on staging before production. Avoid collecting confidential formulas or complete provider bodies as incident evidence.

Assign named incident, database, provider and legal-review owners before wider release. Retention periods, deletion obligations, backup recovery targets and cost-alert thresholds remain open decisions.
