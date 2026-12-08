# Issue-based answers — first Stage 3/4 slice

Enabled with `RETRIEVAL_POLICY=issues_v1`. `baseline` preserves the earlier retrieval and clarification path. Production `main` is unchanged.

## User-visible changes

| Before | Now |
|---|---|
| One compound question could retrieve mainly labelling rules. | Bounded issues reserve space for category, claims and label provisions separately. |
| The tea question opened the same three-field form. | Explicit food-marketing intent and quoted disease-related wording fill only unknown facts for this request. General food rules can be explained without deciding recipe eligibility. |
| Source-backed paragraphs could appear complete despite unanswered parts. | Issue headings, linked verified paragraphs, remaining checks and source gaps are shown separately. |
| A retrieved clause could be mistaken for completed compliance work. | Recipe eligibility, exact claim clearance and whole-pack compliance are explicitly not established. |
| Known label topics could disappear from the explanation. | Selected source cues absent from the paragraphs are named as remaining checks. This is a limited cue check, not exhaustive omission detection. |
| Switching retrieval policy could reuse an old saved-turn result. | Saved-turn reuse requires the same retrieval policy. Old conversations remain readable; they are not silently rewritten. |

## Retrieval contract

1. Run the existing medical/scope, jurisdiction and legal-date guards.
2. Build at most five deterministic issues without an extra LLM routing call. The first vocabulary covers food category/claims/labels, biodiversity access/cultivation/research/IP, named statutory provisions and basic patent concepts. Other covered topics retain a generic scoped issue.
3. Submit issue queries in one embedding batch. Native questions retain their original-language semantic input alongside the English issue focus; PostgreSQL uses the normalized English query.
4. Run existing vector/keyword RRF search per issue. All queries keep the same corpus, embedding profile, topic, jurisdiction, source eligibility and requested legal date.
5. Reserve explicit source anchors, then select whole passages in round-robin order. Context is capped at **eight passages and 18,000 source-text characters**. Never truncate a passage to fit. Missing anchors and bounded-out issues are reported.
6. Generate at most eight narrow claims with server-constrained issue/span IDs. The server supplies the exact quote and owning source ID.
7. Keep deterministic citation/pinpoint checks, model-assisted support audits, bounded provider recovery and the final source-eligibility recheck.
8. Count a claim toward an issue only when it passed verification, names an allowed issue and cites a relevant selected issue source. Unsupported or unrelated claims do not make a source gap disappear.

The character budget controls source context, not exact model tokens. Existing provider quotas and the request-local inference budget still apply. No global app RPM/token limiter, model service, ANN index or database migration was added.

## Coverage states

| State | Meaning |
|---|---|
| `supported_points` | Verified points address the issue; completeness and individual applicability remain uncertified. |
| `partial` | Some source provisions, explanatory topics or required checks remain unresolved. |
| `needs_information` | General rules are available, but product-specific evidence/assessment is missing. |
| `coverage_gap` | The issue could not obtain suitable selected evidence within source/context bounds. |
| `not_answered` | Evidence was retrieved, but no mapped explanation passed verification. |

No state certifies full legal compliance. Source-anchor recall is not answer correctness. Model issue assignments can be wrong; source membership checks constrain them but do not replace independent interpretation or a comprehensive completeness audit.

The chat presents unresolved items as a plain **Still to check** list. Numbered inline citations open the existing source drawer; the compact **Sources** control expands passages and official links. Full-document links remain visible without expansion. Per-answer branding, success badges, jurisdiction/timing/model metadata and the repeated source-snapshot label are omitted from the conversation; diagnostics remain available in the response data and logs.

## Facts and clarification

- Only unknown fields are filled from explicit wording in the current normalized question.
- Intended marketing as Ayurveda Aahara is an intent hint, not proof of eligibility.
- Quoted disease-management wording is a proposed-claim hint, not a legal classification or approval.
- Ingredients alone never establish an authoritative formulation, recipe eligibility or approval.
- Existing confirmed fields are preserved. Full cross-turn product corrections/conflict resolution remain Stage 4 work.
- Short follow-ups such as “so now?” resolve against at most four preceding user questions in the owned saved conversation, within the same jurisdiction and legal date. Assistant answers are never used as legal authority. The expanded question retrieves fresh sources; the visible/saved user message stays unchanged. Missing, oversized or label-only references prompt a targeted topic question. No additional resolver-model call is used.
- For food questions, provide bounded general rules with unresolved eligibility notes instead of blocking on the old form. Other product-route requests retain existing clarification safeguards.
- The clarification UI displays requested missing fields and pre-fills server-used details. Coverage titles/notes and fact notes join the existing checked Hindi/Marathi translation flow; evidence and quotes remain unchanged.

## Operations and rollback

Set `RETRIEVAL_POLICY=issues_v1` only on the staging service and redeploy. Read `/api/health` to verify the active policy. To roll back, set `RETRIEVAL_POLICY=baseline` and redeploy; no data deletion or re-embedding is needed. Policy changes invalidate saved-turn result reuse.

The serving corpus is still **342 technically screened passages**. No legal review status, schedule table, authority, effective date or production data was changed for this slice.

See [implementation evidence](../planning/stage3/README.md) for engineering fixtures, live probes and remaining Stage 3 work.
