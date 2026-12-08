# Generation recovery verification — 8 December 2026

## Findings

- Saved staging diagnostics confirmed the successful retry used Groq. The earlier abstention used NVIDIA after a capacity fallback and returned no explanatory claims.
- Live reproduction also exposed missing explicitly requested Section 10 evidence, source-span/citation ownership mismatches, and legal assertions being placed in unaudited model-written limitations.
- Strict JSON alone did not solve support failures. Do not interpret a successful provider HTTP response as a successful legal answer.

## Implemented

- Symmetric recovery across the two active providers for upstream failures and invalid answers.
- Strict answer validation, source-span selection and server-derived citations from the first attempt.
- Explicit-locator priority inside the existing eligibility boundary; RRF still ranks ordinary keyword/vector matches.
- Bounded corrections with rejection feedback, and a clearly labelled partial answer only after a fresh support audit of the retained subset.
- Fixed scope notices replace unchecked model limitations. Explicit safety refusals remain terminal.
- Request-local inference bounds and safe stage/outcome diagnostics; no shared RPM/token limiter.

## Evidence

| Check | Result |
|---|---|
| Full backend suite with staging database opt-in | **314 passed**, no skips; one existing Starlette deprecation warning. |
| Forced Groq capacity → live NVIDIA | **Answered with an explicitly partial, rechecked subset** in the final run; 4 claims, 15.89 seconds. |
| Forced NVIDIA capacity → live Groq | **Answered**, 2 claims, 3.55 seconds. |
| Retrieval in both live checks | Cloudflare BGE-M3 hybrid, 1,024 dimensions, real staging Supabase. |
| Explicit provision / review / date / quarantine tests | Actual SQL on rollback-only staging fixtures passed. |
| Deployed staging HTTP checks | **10/10 passed**; health, isolated Auth project, source readiness, team access gate and user bearer enforcement. |

The [live report](live-staging-dependencies.json) records final local dependency checks. Earlier exploratory runs failed and informed the fixes; they must not be represented as a flawless baseline. The hard comparison can still produce a partial answer because the support checker rejects some interpretations. The system now identifies that outcome explicitly rather than presenting it as complete.

## Deployment and limits

Deployed to [IPShakti staging](https://ipshakti-staging.onrender.com/), branch `codex/stage1-foundation`:

- Runtime commit: `cbe2f9aaa9d102625a1dcc47b751fec680bbea9a`.
- Render deploy: `dep-dcbvlje8bjmc73agg8b0`, **live**, 8 December 2026 at 18:11 IST.
- [Deployed HTTP evidence](preview-http.json): 10/10 checks passed. No authenticated inference or browser interaction was tested remotely.
- Production `main` was not modified or deployed by this change.

These checks do not independently certify legal correctness, exhaustive coverage, or guaranteed provider availability. Live dependency probes run local code against actual staging services; they do not authenticate a user through deployed HTTP or verify browser behaviour. No user conversation was created by the live probes.
