# SIH 26045 staging baseline after technical review

13 December 2026 · application commit 05f0818 · **Hold release**

The owner clarified that no manual approvals had been recorded. Staging initially had 25 extracted originals and 1,193 extracted versions with no decisions. The default database had only the earlier 342 technically checked and 94 active versions. No production changes. The environment tested was the staging ChatService with real database and providers, without HTTP, browser, auth, streaming or persistence. Hosted deployment parity remains unverified.

## Decisions and access

Replayed scripts.prepare_intake.prepare without rewriting the frozen register. The full manifest matched. Within one isolated staging transaction I checked database bytes against local pinned SHA-256, URL, document identity, all version IDs, text, hashes, pages, locators, state, revision and table flags. I used KnowledgeStore decisions under the configured single staging source manager with explicit automated audit notes. All 25 snapshot technical approvals concern archive integrity only.

64 short PDF passages matched independent PDFium extraction after whitespace normalization on a single page. They had a unique match, consecutive numeric headings on the page, terminal period, at most 800 characters and no detected tables or proposed links. That test alone admitted misleading footnotes as Copyright sections 3–6 and marginal headings in Designs. I limited technical decisions to 25 matching passages in seven editions (marks, GI Act, plant varieties, biodiversity, cosmetics, new drugs and patent amendments), excluding bracketed material, suspicious spacing and explicit numbered section/rule/article references. The [decision IDs and inventory](verification.json) show 25 snapshot and 25 version events. All 25 versions remained accessible through KnowledgeStore.detail. Private extraction search excludes them once technically checked. It still returned pending hits in 23/23 domains.

**1,168 versions remain extracted. All 1,193 need independent legal review.** No dates verified, chunks assigned, legal decisions, attestations or activation for this intake. The first intake audit script asserts a pristine queue and now intentionally fails that precondition. Preserve its earlier results. The [original intake notes](../sih26045-intake/README.md) identify further defects including merged Copyright section 13. Human reviewers must compare originals, hierarchy, amendments, authority, rights, translations, applicable dates, exceptions and jurisdiction. Resolve 1,909 unreviewed proposed references across 728 versions. 368 match the start of the passage, suggesting heading matches that require inspection. Eleven table flags have zero artifacts. Re-extract defective passages before approval.

## Index and release diagnosis

436 eligible passages across 14 sources in 5/23 domains, unchanged. 342 rely on legacy technical eligibility and 94 have active, date-verified registry state. No independent certification inferred. Both configured releases are indexed. Every serving chunk matched its registry text and hash, with nonempty full-text terms and 1,024-dimensional vectors. The content and embedding fingerprint remained 8e1076cf7f9cfe0c0be9d2bac77a7b6c. Thirteen serving originals matched archived hashes. Six legacy patent excerpts from one source (section 3 a/d/e/i/j/p) lack archived bytes. Reconcile this source before relying on provenance.

Fresh processes and direct eligibility queries agree. No evidence of a stale backend answer cache. The release gate explains exclusion before ranking. Zero reviewed manifests, observations or channels, no configured staging legal reviewer IDs or selected reviewed channel. Technical approval alone creates no vector or public chunk. After independent legal approval, activation and dependency review, use the [reviewed release procedure](../sih26045-m2/operations.md) with separate authorized identities. The publisher accepts up to 150 versions per package. One selected package cannot expose the full intake. Verify retained coverage before switching channels. No package or configuration changed.

One fresh domain-scoped query per row. Counts are returned candidates, not relevance grades. Private results are capped at ten. Public searches used the repository lexical path and hybrid path with real Cloudflare embeddings.

| Domain | Eligible | Intake | Technical in intake | Lexical / hybrid | Private hits |
|---|---:|---:|---:|---:|---:|
| ayush | 2 | 142 | 5 | 2 / 2 | 10 |
| biodiversity | 43 | 58 | 2 | 6 / 6 | 10 |
| cosmetics | 0 | 71 | 4 | 0 / 0 | 10 |
| copyright | 0 | 74 | 0 | 0 / 0 | 10 |
| design | 0 | 46 | 0 | 0 / 0 | 10 |
| drug_advertising | 0 | 14 | 0 | 0 / 0 | 2 |
| food | 109 | 11 | 0 | 6 / 6 | 8 |
| gi | 0 | 186 | 4 | 0 / 0 | 10 |
| nutraceutical | 0 | 12 | 0 | 0 / 0 | 8 |
| patent | 207 | 14 | 1 | 6 / 6 | 7 |
| plant_variety | 0 | 92 | 7 | 0 / 0 | 10 |
| trade_secret | 0 | 7 | 0 | 0 / 0 | 7 |
| trademark | 0 | 82 | 2 | 0 / 0 | 10 |
| budapest | 0 | 19 | 0 | 0 / 0 | 10 |
| cbd | 0 | 34 | 0 | 0 / 0 | 10 |
| eu_herbal | 0 | 8 | 0 | 0 / 0 | 8 |
| gratk | 0 | 21 | 0 | 0 / 0 | 10 |
| hague | 0 | 33 | 0 | 0 / 0 | 10 |
| madrid | 0 | 25 | 0 | 0 / 0 | 10 |
| nagoya | 0 | 35 | 0 | 0 / 0 | 10 |
| pct | 75 | 113 | 0 | 6 / 6 | 10 |
| trips | 0 | 72 | 0 | 0 / 0 | 10 |
| us_botanical | 0 | 24 | 0 | 0 / 0 | 10 |

## Independent question set and paired repeat

[28 conversations](cases.json), 30 turns including two follow-ups, one opening per domain, three parallel language variants, a dual-domain case and an out-of-scope control. No exact question overlap with the prior intake JSON set. Same prompts, staging settings and two workers in both runs. [First pass](live.jsonl) preceded technical decisions. [Repeat](post.jsonl) followed them. This measures variability on the same serving corpus. No expanded-corpus effectiveness comparison is possible yet.

| Metric | First | Repeat |
|---|---:|---:|
| Answered | 7/30 | 6/30 |
| Abstained | 18/30 (60%) | 17/30 (56.7%) |
| Unavailable | 4/30 | 6/30 |
| Clarification | 1/30 | 1/30 |
| Correct and complete substance among answers | 2/7 | 2/6 |
| Complete including requested language | 1/30 | 1/30 |
| Verifiable contiguous quotes and locators | 16/16 | 15/15 |
| Claims supported by quoted rule in isolation | 15/16 | 15/15 |
| All turns p50 / nearest-rank p95 seconds | 2.37 / 15.79 | 2.82 / 29.00 |
| Answered p50 / p95 seconds | 8.15 / 15.79 | 12.17 / 34.30 |

Timing measures service calls including retries. Two turns changed status. The English cultivation answer and biodiversity abstention became unavailable. Provider capacity errors and rejected generations occurred. The lower abstention rate gives no evidence of improvement. All six non-English or mixed attempts failed to deliver substantive guidance in the user's language. Hindi returned English twice after translation failure (HTTP 429, then claim-integrity rejection). Marathi and Hinglish were unavailable both times. No translation-quality inference beyond these attempts.

### Manual grading of all substantive responses

I counted a complete response only if it resolved the requested issue, used the applicable regime and avoided material unsupported inferences. Citation support checks the rule stated against the quotation separately from applicability. These are engineering judgments with official source spot checks. No independent lawyer graded the runs.

- PCT publication and early request, both complete. Both points match [WIPO Article 21](https://www.wipo.int/en/web/pct-system/texts/articles/a21).
- Hindi cultivation, both substantively complete in English. The scope of [section 3(h)](https://www.ipindia.gov.in/acts/patent-act-1970/section-3) supports the exclusion. The assistant cited an examination guideline excerpt.
- English cultivation, first answer materially wrong. [Section 48](https://www.ipindia.gov.in/acts/patent-act-1970/section-48) concerns rights after grant. It does not establish applicant eligibility or overcome section 3(h). One of two claims failed support. The trace selected patent_rights and six irrelevant candidate IDs. Direct hybrid retrieval ranked the relevant guideline 2.1 excerpt first. The Hindi trace selected patent_eligibility and included it. The first generation failed scope checks but another draft passed validation with the unsupported conclusion. Investigate issue selection and support checking before attributing this to missing documents.
- Harvesting machine follow-up, both partial. Criteria and search practice were supported. Neither explained how evaluating equipment differs from evaluating cultivation.
- Nut cereal, both partial. General warnings matched [FSSAI regulation 13](https://www.fssai.gov.in/upload/notifications/2022/05/62789a20b54bdGazette_Notification_Ayurveda_Aahara_09_05_2022.pdf#page=17). Neither addressed nut disclosure. Both follow-ups repeated nearby requirements without resolving the specific wording question.
- Supplement claim, both off target. Both cited Ayurveda Aahara rules without establishing that category applies. The statements have textual support but cannot resolve the requested supplement claim. Nutraceutical eligibility is zero.

The remaining cases include appropriate restraint on toddler dosing but an unhelpful request to narrow the question. The initial domestic biodiversity query was diverted by the foreign counterparty. Direct scoped search returned six candidates, with the Act in private review. CBD initially went to Nagoya. Plant variety and the combined press/design scenario returned unavailable with patent-only topics. The AYUSH clarification asked purpose without explaining why. Missing coverage justifies caution but does not establish correct routing or useful abstention.

### Reproduction

Run from repository root with the configured staging environment. Use fresh output paths to preserve both JSONL traces. The verification script creates verification.json exclusively, so use a copy of the audit folder without that output to resample. The score script checks both saved traces against current eligible evidence. Manual semantic grades must be reassessed on new responses.

```
.venv/Scripts/python.exe -B -m scripts.evaluate_conversations fresh.jsonl --validation planning/sih26045-approval-audit/cases.json --workers 2
.venv/Scripts/python.exe -B -m planning.sih26045-approval-audit.score
.venv/Scripts/python.exe -B -m planning.sih26045-approval-audit.verify
```
