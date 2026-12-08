# Answer generation and recovery

Implemented on `codex/stage1-foundation` for staging. Production `main` is unchanged.

## Request flow

1. Normalize language, enforce scope and retrieve eligible evidence once.
2. Preserve vector/keyword RRF ranking; explicitly named statutory locators are selected ahead of ordinary matches within the same permission, release and legal-date boundary. The evidence packet remains capped at six passages.
3. Route normal questions to NVIDIA Nemotron, complex questions to Groq GPT-OSS-120B.
4. Require structured JSON from both providers. The model selects a source-span ID; the server supplies that span's exact quote and owning citation.
5. Check citation IDs, exact quotation and statutory pinpoints, then run a separate model-assisted support audit.
6. Correct invalid structure/citations once, or try the alternate provider. Both directions use the same evidence and validation.
7. If the final provider's audit rejects particular claims, allow one bounded correction with explicit rejection feedback. If a validated subset remains, re-audit that subset and label it **Partial answer**. Otherwise withhold the explanation.

No unsupported claim is silently dropped into a supposedly complete answer. A passing support audit does not independently certify legal accuracy or completeness.

## Failure handling

| Failure | Behaviour |
|---|---|
| HTTP 429/503/529 | Try the alternate provider; final capacity failure shows “Model at capacity. Try again later.” |
| Timeout, connection failure, other upstream HTTP errors | Try the alternate provider; safe unavailable response if recovery fails. |
| Outbound API credential/configuration failure | Record status and use the alternate provider. Does not change user authentication. |
| Blank response, `{}`, missing fields, duplicate keys, wrong types, truncated response, malformed envelope | Reject; at most one correction per provider, then alternate. |
| Invented quote/span/citation or incorrect legal pinpoint | Reject; bounded correction, then alternate. |
| Support rejection | Alternate provider when available; final bounded correction, then independently rechecked partial response or abstention. |
| Invalid support-audit JSON or timeout | Do not treat it as a successful check; use alternate or report unavailable. |
| Invalid/overlapping audit index partition | No partial response can be selected from that verdict. |
| Explicit provider safety refusal | Stop; never evade it through another model. |
| Model-written limitations | Not displayed. Fixed source-scope notices replace them, preventing unchecked legal assertions from bypassing claim verification. |
| Source quarantined while generation runs | Existing final source-eligibility check still withholds the explanation. |
| Cloudflare failure/quota | Existing PostgreSQL text-search fallback remains active. |

## Bounds and diagnostics

- No shared application requests-per-minute or tokens-per-minute limit was added.
- A request-local budget admits at most 12 Groq/NVIDIA inference calls, including normalization and translation, and admits no further calls after 90 seconds. Each HTTP call has a capped timeout. This is cooperative recovery bounding, not a hard wall-clock guarantee for the entire database/network operation.
- At most two generation drafts per provider. No retry sleeps or unbounded loops.
- Context variables isolate budgets across concurrent requests; sequential questions get fresh budgets.
- `routing.attempts` records provider, stage, attempt, outcome and safe HTTP status. `answer_recovery_complete` logs the same metadata. Prompt text, provider bodies and credentials are excluded.
- `routing.answer_completeness=partial_verified` explicitly identifies a reduced answer. Other accepted answers use `not_independently_assessed`.
- Historical Gemini adapters are retained for compatibility; active chat routing uses Groq/NVIDIA. This request budget is implemented for those two active transports.

## Verification

- [Live dependencies report](../planning/generation-recovery/live-staging-dependencies.json): local updated backend, real staging Supabase/Cloudflare and real alternate-provider inference, with an injected primary 429 in each direction. No saved user conversations were created.
- `tests/test_generation_recovery.py` exercises real HTTP adapters with deterministic failure injection, including both directions, support-check failures, safety refusals, malformed output, explicit partial answers and request-local budgets.
- `tests/test_knowledge.py` runs actual PostgreSQL hybrid/text queries against rollback-only fixtures and verifies review, date, quarantine and exact-locator boundaries.
- [Release evidence and remaining limits](../planning/generation-recovery/README.md).

To repeat the two live dependency checks (consumes provider quota):

```powershell
.\.venv\Scripts\python.exe scripts/check_generation_recovery.py
```

The script requires isolated `.env.staging`. It does not disable a deployed provider, change keys, or bypass sign-in. Local dependency checks are not proof of authenticated inference through the deployed HTTP service.
