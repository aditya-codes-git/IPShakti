# IPShakti security and workflow review — 10 December 2026

## Verdict

**Confirmed weaknesses mitigated locally; release and full production verification remain pending.** This is a source review and offline regression run, not a penetration-test certificate or a claim that the whole product is vulnerability-free.

Base checkout: `424ece5`. The user's sidebar changes were preserved. No database changes, credential changes, paid resources, Git commits or deployments were performed during this review.

## Fixes prepared

| Finding | Exposure | Change | Evidence |
| --- | --- | --- | --- |
| JSON body allocation was not bounded before FastAPI parsing | Large requests could allocate memory before authentication and field-length validation | `backend/request_safety.py`, `RequestSafetyMiddleware`: 512 KiB general limit, declared and streamed-size checks, duplicate/framing checks; rejects before parsing. Existing voice 5 MiB, image 6 MiB and staging password 2 KiB contracts retained | Oversized, chunked, framing and normal Unicode replay tests |
| Vulnerable Starlette static-file range processing | Installed/pinned Starlette 0.46.2 falls in GHSA-7f5h-v6xp-fcq8's affected range | Strict, short single-range syntax; rejects multi-range, duplicate Range and malformed numeric forms before StaticFiles | Malicious range rejection and normal single-range tests |
| Host URL reconstruction and Windows UNC paths | Malformed Host can disagree with raw routing paths; local Windows StaticFiles can interpret network paths | Validate Host syntax; reject backslashes, leading double slash and control characters; use raw ASGI path for cache/gate decisions in `backend/main.py` and `backend/staging.py` | Host, IPv6, UNC/control-path tests; outermost middleware registration test |
| Detached answer workers could accumulate after streaming clients disconnected | Disconnecting does not cancel the worker, because it must finish saving the answer | `backend/conversations.py`, `conversation_router.send`: reject new streaming work when eight tracked answer tasks remain. Ownership is checked first | Direct endpoint test confirms 503 after ownership and before generation |
| Concurrent request bodies were not bounded globally | Multiple uploads/JSON bodies could multiply memory demand | Eight active body-bearing requests per process; release on completion. Busy requests receive 503 and Retry-After | Admission/release test proves capacity returns immediately |

These are concurrency and payload protections, not requests-per-minute or token quotas. The answer-task cap also counts disconnected readers. Limits are process-local, not a distributed admission system. Reverse-proxy timeouts and multi-instance abuse controls were not verified.

## Existing controls reviewed in source

- `backend/auth.py`, `require_user`: validates the token against Supabase's user endpoint; authenticated, non-anonymous users only. Public auth configuration exposes publishable credentials rather than service credentials.
- `backend/conversations.py`, `ChatStore.assert_owned` and chat read/write/delete/export paths: account ownership is checked; SQL values are parameterized. Conversation and attempt identifiers are validated.
- `backend/knowledge.py`, source-management authorization: administrator and reviewer access comes from configured identifiers, not editable profile metadata. Source management and legal approval remain separate permissions.
- `backend/media.py`, `clean_image` and media routes: bounded uploads, image verification, pixel limits, format checks, metadata stripping/re-encoding and bounded media work.
- `backend/speech_jobs.py`: owned stored answers create short-lived speech jobs. Segment access uses a high-entropy capability whose hash is stored. Capability-based segment access is intentional.
- Official-source fetch validation restricts HTTPS hosts and validates redirects. No arbitrary model-selected URL was added.
- Frontend rendering uses React escaping. Source/portal links and verified answer content remain separate; no raw HTML injection sink was found in the reviewed rendering path.
- Staging gate uses a signed, expiring HttpOnly cookie. Its password body was already bounded before this audit; the new guard adds an earlier outer boundary.

These are source findings. Current production database grants/RLS and real signed-in cross-account behavior were not independently exercised during this run.

## Tests run locally

| Check | Result |
| --- | --- |
| Offline backend subset: 19 files without TestClient/event-loop entry points | 299 passed, including the first 29 request-safety cases |
| Final focused request-safety suite after two integration/admission cases were added | 31 passed; 301 distinct backend cases passed across both runs |
| Frontend voice/stream/speech checks | 16 passed |
| Frontend adaptive-question checks | 7 passed |
| Frontend sidebar checks | 4 passed |
| TypeScript and Vite production build | Passed |
| `pip check` | No broken requirements found; this checks compatibility, not CVEs |
| Known-value/pattern secret scan of current files and all local Git history | 369 files scanned; no matching files or history categories. Receipt: `secret-audit-2026-12-10.json` |

The first event-loop-backed security test run stalled under this sandbox. It was stopped. Pure-ASGI coroutine tests now prove the boundary without starting a socket-backed event loop. Tests that depend on TestClient, real databases or live providers were not claimed as passed. Browser, microphone and actual audio playback tests were not run.

## Dependency and release work still required

1. Upgrade FastAPI and Starlette together to a compatible patched pair, regenerate both local/deployment dependency pins and rerun the full HTTP suite. Starlette 0.46.2 is still installed/pinned. Middleware mitigations do not make that dependency patched. Do not install Starlette 1.x alone under FastAPI 0.115.12.
2. Run authenticated dependency auditing. `npm audit` failed because this sandbox could not resolve `registry.npmjs.org`; `pip-audit` was unavailable. No zero-vulnerability dependency verdict is asserted.
3. Run the complete HTTP/auth/database suite, then staging checks for login, cross-account chat denial, save/delete/export, streaming disconnect/retry, adaptive questions, multilingual replies, voice input, label extraction and English playback.
4. Verify the deployed commit, then promote and smoke-test production. Public health requests through the available web tool were inaccessible, so no live outage or success is inferred from that result.
5. Rotate any provider secrets previously disclosed in chat. Repository scanning cannot establish that those disclosures are safe or that old keys were revoked. No secret values appear in this report and no rotation was performed.

Automatic approval review rejected the preceding Git/deploy action because the usage limit was reached. This review did not retry that escalation or use another execution surface to deploy. Default-sandbox network resolution also prevented package auditing/installation. Local changes remain reviewable and uncommitted.

## Upstream evidence

- [Starlette Range CPU-exhaustion advisory](https://github.com/Kludex/starlette/security/advisories/GHSA-7f5h-v6xp-fcq8): affected 0.39.0–0.49.0; patched 0.49.1. The application also needs fixes for newer advisories below, so this minimum alone is insufficient.
- [Starlette malformed Host advisory](https://github.com/Kludex/starlette/security/advisories/GHSA-86qp-5c8j-p5mr): URL reconstruction can differ from the raw routing path.
- [Starlette Windows StaticFiles UNC advisory](https://github.com/Kludex/starlette/security/advisories/GHSA-wqp7-x3pw-xc5r): relevant to local Windows deployment; the same Windows NTLM impact is not asserted for Render Linux.

## Rollback

The patch is limited to `backend/request_safety.py`, middleware registration/raw-path handling in `backend/main.py` and `backend/staging.py`, the streaming task admission check in `backend/conversations.py`, and focused regression tests. No schema migration or data conversion is involved. Removing those changes restores the former behavior and its identified exposure; prefer fixing regressions while retaining the protections.
