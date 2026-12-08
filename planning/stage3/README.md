# Stage 3A retrieval and Stage 4A answer coverage

This is a bounded first slice of the [saved implementation plan](../IPShakti-Staged-Implementation-Plan.md), not completion of all Stage 3 or Stage 4 work.

## Acceptance

- The herbal-tea question receives supported general rules without repeating already stated food/claim details.
- Category requirements, claim restrictions and pre-printing label checks are separate retrieval/answer issues.
- Retrieved sources do not imply recipe eligibility, exact claim approval or completed packaging compliance.
- Missing issue explanations, missing source anchors, context limits and selected omitted label topics are visible.
- Exact citations, source quotes, review/date/jurisdiction gates, model support checks and provider recovery remain enforced.
- Baseline rollback requires a policy change and redeploy, without data changes.

## Verification evidence

| Check | Result |
|---|---|
| [Retrieval comparison](retrieval-report.json) | **12/12** source-anchor checks: six engineering questions, each through hybrid and lexical-only retrieval. |
| Tea question | Required provisions selected improved from **4/6 to 6/6** in both retrieval modes. |
| Food definition/category question | Required provisions selected improved from **1/2 to 2/2** in both modes. |
| Other four retrieval questions | Required source-anchor recall did not regress on these fixtures. |
| [Live tea answer](live-answer.json) | Actual staging Supabase, Cloudflare and answer providers; no repeated clarification form; verified claims mapped to all three issues; unresolved eligibility/claim/pack checks visible. |
| Final full backend gate | **343 passed**, no skips, including rollback-only staging database tests, native coverage translation, omission notices and saved-turn policy invalidation. |
| Frontend | TypeScript/Vite build passed; existing voice suite **5/5 passed**. |
| Deployed staging HTTP | **12/12 passed**: active policy, served UI bundle, health/readiness and authentication boundaries. |

These are small engineering regression fixtures, not a legally reviewed or held-out quality benchmark. The live checks run local updated code against actual staging dependencies; they do not prove signed-in browser behaviour on the deployed website. No user chats were created by the probes. Later rollout evidence is recorded separately.

## Staging rollout

- Runtime commit: `b644ced5b378ec22d59dca49be008cfcf8969212`.
- Render deploy: `dep-dcc16et9fdbs73d7ldl0`, live on 8 December 2026 at 19:55 IST.
- Staging policy: `RETRIEVAL_POLICY=issues_v1`; other service variables were preserved.
- [Deployed HTTP evidence](staging-http.json) checks the active policy, served coverage UI asset, separate database/auth project and authentication boundaries. It does not sign in a user or run chat inference through HTTP.
- Production `main` remains at `d82c63215980e909ee2a366a085d8ab92cbfcfd5`; no production deploy or data change was performed.

## Resource bounds

| Resource | Bound |
|---|---|
| Planned issues | Five; further issues reported as a gap |
| Cloudflare query embedding | One batch, at most five issue queries |
| Source selection | Eight whole passages; 18,000 source-text characters |
| Answer claims | Eight narrow claims, with constrained issue and quote IDs |
| Answer providers | Existing Groq/NVIDIA routing and independent verification |
| Data | Existing 342-passage profile; no re-ingestion, migrations or review-state changes |

## Still pending from the broader plan

- A larger independently reviewed, held-out retrieval and answer evaluation set with agreed release targets.
- Parent-provision/exception dependency expansion and broader reviewed botanical/transliteration aliases.
- Similarity calibration, reranker comparisons and narrowly scoped retrieval-cache invalidation.
- SQL profiling and measured justification before any ANN change.
- Full conversational product-fact history, conflict/correction handling and broader decisive-question logic.
- Exhaustive per-issue applicability/completeness review and independently reviewed native-language cases.

## Repeat checks

```powershell
.\.venv\Scripts\python.exe scripts/check_issue_retrieval.py
.\.venv\Scripts\python.exe scripts/check_issue_answer.py
```

Both require isolated `.env.staging`. The first consumes Cloudflare embeddings and database reads, with no answer-model calls. The second consumes live inference. Neither writes saved conversations.
