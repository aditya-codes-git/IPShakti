# Manual failures and generalization audit · 13 December 2026

**Release recommendation — hold.** The service can retrieve a relevant passage and still answer the wrong question, transfer a condition across branches, omit an exception, or give a narrow example general force. The reports below are engineering observations, not legal certification. See the [instrument-level audit](corpus-audit.md).

## Experimental control

The user supplied descriptions rather than complete transcripts. [Development baseline](manual-before.jsonl) reconstructs five examples plus four exploratory conversations (11 turns). The baseline ran on 0259e11. The original suites were unchanged. All previous probes, including ones previously called unseen, are development data. [Protocol](transfer-protocol.md) and the 10-turn transfer file were fixed at 1c68a07. Results were withheld until the first runtime checkpoint 1709aa7. [Baseline](transfer-before.jsonl) and [first transfer run](transfer-after.jsonl) are paired by conversation and turn, not file order. Each published set is retired. Follow-on changes use new [seven-turn](validation.json) and [six-turn](final-check.json) scenarios. These small samples were authored by the implementer, not independently blinded field data.

The evaluator calls ChatService.respond against read-only staging, real providers and local conversation history. It records issue IDs, selected locators, coverage, returned quotes, links and check outcomes. It does not run authentication, browser rendering or storage on every message. Retrieved evidence on successful packets is filtered to used sources. Failure logs do not contain every rejected draft, so a failed check cannot by itself prove false rejection. No provider output was treated as gold. Rate limits and live provider changes confound timing. Runs used two workers and no external retries. Some execution windows overlapped other checks.

## Earlier implementation risks

[Static audit](fixture-overlap.json) found no full normalized question of five or more tokens in backend source among 52 distinct development and 10 transfer questions, and no exact overlap between those splits. The AST count of 222 direct regular-expression sites includes statutory parsing and safety checks. It is not a score for overfitting. The scan does not detect synonyms, templates, shorter questions, or learned memorization. It predates the final quote segmentation change.

* The general definition shortcut could skip the semantic planner on multi-domain comparisons. The old planner also truncated all but one domain unless the model called them separate questions. A comparative question can be a single request. The new scope represents comparison, options, multiple subjects and single-topic research. Only a narrow named definition can bypass planning. Explicit locators, scope and exclusions remain controls.
* Domain selection is still fallible. The first experiment [manual-dev](manual-dev.jsonl) retained every proposed domain and answered a launch question with unrelated patents. Rejected. A stricter single-domain experiment [manual-after](manual-after.jsonl) lost a comparison and a database follow-up. The combined version [manual-final](manual-final.jsonl) at 1709aa7 routed both, but answered some questions partially. These intermediate filenames do not denote the current build.
* Earlier plain-language prompts supplied preferred food and medicine vocabulary irrespective of subject. Removed that suggestion. Older deterministic product navigation, English category patterns, concept gates and phrase-specific food prompts remain. They can preserve frozen behaviors while narrowing recall on unfamiliar input. Do not infer benchmark cheating. No training history or evidence of intent was available.
* The resource lookup derives unambiguous acronym expansions from the bundled public release. It never authorizes a claim. Few expansions qualify, so this is not a complete entity index. Three patent research objectives have curated locator hints. They must not become mandatory destinations for every question about that objective.
* The service now marks unavailable sides before drafting, rechecks citation-valid independent claim groups with the support verifier and keeps eligibility checks. A rejected single-issue citation still fails. The coverage panel and visible official links identify gaps. English preparation prompts are nonlegal topic-level checklists, not statutory advice. Translation of those prompts remains incomplete. The Docker image now includes the directory file. Image build and production deployment were not performed.

## Reconstructed cases at 84cef9e

[Final replay](manual-84cef9e.jsonl) versus baseline on the same 11 development turns returned 7 versus 5 answered, 3 versus 4 abstentions, 0 versus 1 clarification and 1 unavailable in each. Median latency increased from 6.87 to 10.11 seconds, maximum from 12.31 to 18.86 seconds. Both produced 11 structurally valid packets. These are not correctness counts.

| Case | Failure source and latest outcome |
|---|---|
| Patent versus GI | Baseline sent the comparison only to patents, retrieved six poor matches and rejected drafts. No eligible GI text. Now routes both, cites Section 48 and shows a GI gap. Still lacks a full comparison. |
| Formulation | Baseline reproduction unnecessarily asked for intended use. Now explains examination criteria. Still omits a direct discussion of traditional knowledge exclusions. |
| TKDL | The exact acronym already worked twice in baseline. The expanded name instead produced a biodiversity answer. The new resource constraint finds the examination text for both and the follow-up. Examiner use does not answer whether an individual has access. |
| Cream business | Correct topic, zero serving criteria. Now gives preparation steps and a regulator link. No licence or launch determination. |
| Inherited formulation | Baseline reconstruction took only the patent route, unlike the reported trade-secret-only result. Both indicate unstable scope. Latest turn selected both, failed support and hit capacity. This regressed from a baseline answer. The branding follow-up still lacks eligible marks evidence. |
| Transfer-like development probes | Regional comparison recognized two regimes but discussed the formulation instead of the drying method. Workshop secrecy stayed unverified. Food labels and claims received separate points with incomplete statutory dependencies. The expanded database name stayed on patent examination. |

Final engineering checks passed 869 offline tests with 36 skipped, 92 targeted database-enabled tests, the frontend build and seven question UI tests. The targeted set overlaps offline tests. The existing tests were unchanged. Local staging access returned 303 and the proxied health and root endpoints returned 200. No production publication or legal signoff occurred.

## What actually transferred

| Run | Answered | Abstained | Unavailable | Median seconds | Slowest seconds |
|---|---:|---:|---:|---:|---:|
| Transfer before | 4 | 5 | 1 | 10.60 | 24.83 |
| Transfer at 1709aa7 | 5 | 3 | 2 | 8.79 | 39.21 |

Both had 10/10 structurally valid packets. Two turns before and four after encountered a generation or verification capacity signal. None of these numbers measure legal accuracy.

* Reproduction rights and commissioned artwork missed copyright on both turns. The revised model added design, still the wrong substitute. Safely withheld law.
* Invention versus logo improved from a patent-only answer including a distracting penalty to patent rights plus a visible missing marks topic. The full comparison remains impossible. Selected spans did not always support all branches.
* Examiner search recovered from unavailable. The follow-up repeated examiner use instead of identifying the unsupported personal-access question. This is a relevance failure even with a real quote.
* The joint question switched from biodiversity only to patent only. Neither answered the relationship. The baseline also paired numerical claims with quotes that did not establish all figures.
* Hindi recognized both relevant rights and an extra topic, but translation verification failed and English was shown. Marathi language selection improved from Hindi to Marathi, while the food request still went to drug law and returned unavailable.
* International filing previously made a statement about marks unsupported by the quoted PCT articles. The revised run incorrectly added Hague and hit capacity after rejection. The unrelated parking question safely abstained in both runs.

**Seven-turn check at bf9f2a5.** [Results](validation-results.jsonl) contain three answered, three abstentions and one unavailable. Grouping compact enumerated clauses preserved the parent and both alternatives in the process-rights citation. The answer included unnecessary product detail. The import follow-up wrongly returned prior art. A Hindi food-claim question received drug definitions. The cosmetics, appearance/name and cultivar/name prompts reached the relevant gaps and offered preparation steps. The international question retrieved no directly responsive rule in its six shown passages, failed verification and encountered capacity. No full multilingual or follow-up pass.

**Six fresh turns at 84cef9e.** A predicted objective now ranks a candidate instead of excluding all other passages. Normalization asks for formal names to survive translation. Relevance checks use the conversation, excluding standalone search expansions. [Results](final-check-results.jsonl) contain three answered, two abstentions and one unavailable. The patent duration question found Section 53. Its follow-up failed verification and hit capacity. PCT priority found Article 8 but omitted the qualification in its second quoted clause. The laboratory question overgeneralized from a narrow example. The shop question omitted copyright. Marathi went to drug law and returned a Hindi abstention. Only the first duration answer was clearly responsive without a major issue in this engineering review. No claim of broad generalization is justified.

## Remaining work in dependency order

1. Block release until subject and qualification errors are resolved. Capture redacted proposed domains, normalized questions, retrieved ranks, discarded passages and coded rejection reasons on synthetic evaluation traffic. Keep user content out of telemetry. Separate actor, requested action, object, modifiers and alternatives from search hints. Judge each requested issue against the actual user turn, including changed actors.
2. Build the reviewed instrument and dependency sets in the [coverage register](corpus-audit.md). Preserve old snapshots and require independently signed effective intervals. Test temporal conflicts, rejected and revoked versions, cross-regime confusion and missing schedules before activation.
3. Validate a multilingual entity catalog and bilingual review set independently. Evaluate original-language and translated queries separately. Measure domain recall, missed issues, exact evidence recall, support, exception retention, refusal appropriateness, follow-up correctness and latency by language. Require separate reviewers for law and fluency. Establish a new sealed holdout before further model changes.
4. Resolve capacity limits before interpreting abstention rates. Retain refusals, deadlines and fail-closed translation. Avoid automatic retries that silently change the evaluated population. Record verifier disagreement and false rejection against reviewed reference claims.

## Reproduction

Use the project interpreter from repository root with the staging configuration. Run `python -m scripts.evaluate_conversations NEW.jsonl --manual --workers 2`, or substitute `--transfer` or `--validation planning/sih26045-m3/final-check.json` for the dataset flag. Files are exclusive-create. Run `python -m scripts.audit_fixture_overlap` for literal screening. Future evaluation must use new questions. Do not count reruns of these files as independent evidence.
