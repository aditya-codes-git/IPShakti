# Stage 4: context and answer dependability

Status: engineering implementation; independent legal and native-language release gates remain open.

## What changed

| Area | Behaviour |
| --- | --- |
| Follow-ups | Resolve short references such as “so now”, “why?” and Hindi/Marathi equivalents from owned earlier user turns. |
| Bounds | Inspect at most 16 preceding turns; retain the root question and at most three recent user follow-ups; reject overlong context with a targeted question. |
| Boundaries | Never borrow context across accounts, conversations, jurisdiction/date changes or label-review turns. |
| No reference | Ask which product/legal question to continue; never classify a bare “so now” as outside legal coverage. |
| Facts | Record user/form provenance, interpreted uncertainty, explicit corrections and a product identity. New independent questions reset unchanged old form values. |
| History | Save facts, source release, evidence versions/pinpoints, context version, answer version and hashes in the existing server-written answer JSON. No schema migration. |
| Corrections | Reuse current facts in subsequent follow-ups. Show a warning on earlier answers affected by later fact changes; preserve original answer text. |
| Intent | Separate general legal explanations from explicit classification requests. A patent-rule explanation does not require an irrelevant marketed-product category. |
| Verification | Keep exact quotes and pinpoints, eligibility/quarantine checks, conditions and exceptions. Do not demand irrelevant cross-links for a narrow supported claim. |
| Failures | Provider failures are distinct from source gaps and rejected explanations. Per-issue service failures are labelled accordingly. |
| Language | Add terminology aids and matched English/Hindi/Marathi evaluation seeds; preserve original quotes and formal references. |

No extra inference call is used for context resolution. Explicit English correction patterns are deliberately narrow; arbitrary paraphrases and native-language corrections are not certified. When context cannot be resolved, the user must restate it. Follow-up retries retrieve again rather than reusing old refused answers. Older answer-cache entries without the current context/answer version are invalidated in the real repository.

## Failure investigated

The user's staging database contained “so now” immediately after the herbal-tea question, but the saved refusal lacked the preceding implementation's follow-up marker. Render reported the expected commit as live. That proves the refusal had no recorded context resolution; it does **not** prove why that runtime path missed the earlier resolver. The updated implementation protects both saved-chat and standalone endpoints, rejects old caches and publishes `context_policy=conversation_v2` in `/api/health` for direct runtime verification. A cache-cleared staging deployment is used to avoid relying on a commit label alone.

## Evidence

- `tests/test_conversation_context.py`: references, bounds, corrections, provenance, product/date/jurisdiction boundaries and immutable history warnings.
- `tests/test_conversations.py`: actual staging PostgreSQL persistence, account isolation and saved-chat HTTP routing; synthetic users/chats are rolled back.
- `tests/test_issue_planning.py`: unresolved standalone references do not call models; general patent orientation does not trigger an irrelevant form.
- `live-context-answer.json`: local saved-chat HTTP route with test-auth override, **real** staging Supabase, Cloudflare BGE-M3, Groq generation and NVIDIA verification. All six checks passed. This is not an authenticated deployed-browser test.
- `deployment-check.json`: final Render revision is live; deployed context/answer policies and actual UI feature markers passed HTTP checks. The asset filename differs from the local build, so verification inspected its contents rather than assuming identical build hashes.
- Existing routing, recovery, strict schema, citations, language and source-control regression suites remain applicable.
- `matched-language-cases.json`: unreviewed seeds, not qualified reviewer approval.

The provider trace in the live check accepted the first Groq draft and first NVIDIA verification. This single case is insufficient for routing-quality comparisons or removal of independent verification. No verifier call was removed based on this sample.

## Test results

- Full backend regression run: **368 passed**, including opt-in rollback-only staging database checks.
- Final context/issue-focused checks: **40 passed**. Frontend production build passed. The full suite ran before the final small reference-wording/localization edits; affected focused tests were rerun afterwards.
- Final additional checks: **18 database conversation tests** and **21 context tests** passed, including old-cache invalidation and preservation of interpreted fact provenance. These overlap earlier counts and are not added to the full-suite count.
- One real-provider saved-chat follow-up: all six checks passed.

## Remaining release gates

1. Independent legal labels for false refusals, applicability, omissions and genuinely conflicting authorities. `conflicting_authority` is reserved in the contract; the application does not claim automatic conflict resolution.
2. Native legal review of English/Hindi/Marathi negations, conditions, exceptions and uncertainty. Glossary seeds are not that review.
3. A representative held-out routing/verification comparison, including reviewer-labelled false rejections. One successful provider trace is not a benchmark.
4. Authenticated deployed saved-chat inference using a real signed-in session. Deployment health/configuration checks alone do not prove this.

Production is not promoted by this stage. Use the separate staging URL for acceptance testing.

## Follow-up regression: authenticity

The reported phrase “how does that tell the authenticity?” did not match the earlier reference grammar. Auxiliary-before-reference questions now resolve against the bounded owned context. Standalone questions that introduce their own subject are not captured merely because they contain a later pronoun. For an ambiguous authenticity question, the app explains both source traceability and the limits of product authentication. Citations are not represented as certification or a guarantee of current law. This explanation uses no model call; it makes no new substantive legal claim. The exact wording is covered through the saved-chat HTTP route with rollback-only staging data.
