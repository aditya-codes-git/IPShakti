# Verification recovery follow-up — 8 December 2026

## Confirmed incident

Request `25dabf78-7289-455c-ae7b-347c74f1d409` was routed as complex:

1. Groq draft failed citation verification.
2. Groq correction returned HTTP 429.
3. NVIDIA generated a draft, but its support-check request returned HTTP 503.

Cloudflare hybrid retrieval succeeded: six passages, 1,024 dimensions, 774 ms. The old generic capacity message hid the separate rate-limit and verification-outage causes.

## Changes

- Prefer NVIDIA verification for Groq drafts, avoiding a second large Groq request against the same token quota.
- Switch an unavailable verifier while preserving the draft and all citation checks. A valid semantic rejection is never overridden by asking another verifier for a different verdict.
- Respect provider Retry-After, allow a bounded short transient retry and skip known provider cooldowns within the current request.
- Stop after exhausted verification recovery; do not spend more tokens regenerating a draft while both verifiers are unavailable.
- Remove operational prompt metadata, use compact IDs, and require an empty model limitations field. Keep complete source text, dates and reviewed table context.
- Keep explicit supporting quotes in audit packets. An exploratory attempt to remove them produced live false rejections and was reversed before deployment.
- Explicitly number claims and constrain audit indices. Invalid or overlapping partitions still fail closed.
- Distinguish rate limits, provider outages, timeouts and invalid output in responses and safe diagnostics; record numeric quota headers.

## Evidence

| Check | Result and scope |
|---|---|
| Exact incident replay | Passed using real HTTP adapters with deterministic failure injection: Groq invalid span, Groq 429, NVIDIA draft, NVIDIA audit 503, one delayed audit retry. No second NVIDIA generation. |
| Dual verifier outage | Regression proves no regeneration occurs after both verifiers fail; no unchecked draft is returned. |
| Reported biodiversity question | Local updated backend with actual staging Supabase, Cloudflare, Groq and NVIDIA returned five verified claims in **6.66 seconds**: one Groq draft and one NVIDIA audit. |
| Alternate verifier on the same public draft | [Live audit report](verification-audit-live.json): injected NVIDIA audit outage, actual Groq support check succeeded, no generation request. |
| Exploratory and quota-pressure probes | [Development probes](verification-exploratory.json), [mixed live report](verification-live.json). The second mixed-report case deliberately disabled NVIDIA audits while Groq was rate limited; it could not return an answer. This is retained as an availability limit, not presented as a success. |

The first mixed-report case establishes a passing live dependency check for the reported question. The report's second failure also demonstrates why free-provider quotas cannot guarantee an answer on every request. Updated deterministic tests verify graceful failure and no redundant regeneration in that condition.

Final full backend gate: **326 passed**, no skips, with isolated staging database opt-in. One existing Starlette deprecation warning remains.

Deployed to [staging](https://ipshakti-staging.onrender.com/): Render deploy `dep-dcc063mk1f9s73f45rr0`, runtime commit `834b3ebbac58cc623815157b04ecc5363a9a7ae2`, live on 8 December 2026 at 18:46 IST. [Deployed HTTP evidence](verification-preview-http.json) covers health, isolated database readiness and authentication gates.

Production `main` remains unchanged. These local probes and deployed health checks do not establish authenticated inference through the deployed HTTP service or independently reviewed legal correctness.
