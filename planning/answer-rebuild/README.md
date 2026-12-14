# Answer pipeline rebuild and cutover decision

**Keep serving the existing system.** The isolated replacement reduces latency and calls. It does not yet meet legal correctness, multilingual fidelity or reliability requirements.

## Implementation

The baseline is `d6fb826`. The candidate runs through an independent CLI and modules under `backend/answering`. No application traffic, write-capable database connection, production release, index or UI was changed. All model traffic in these evaluations used synthetic questions and public source text.

One planner resolves the question and up to four prior user messages. Per-issue retrieval combines Cloudflare BGE-M3, lexical search and exact locators. Topic hints affect ranking and do not exclude a domain. The jurisdiction boundary is enforced by the index and checked again before publishing claims. The generator answers directly in the planned language. Each material claim points to a numbered, contiguous source span. The audit can remove an invalid claim while retaining supported ones. Unsupported historical-date and label-review requests abstain in the candidate. Clarification, label handling, version-aware serving and live UI integration still require work.

The development index contains 1,524 passages across all 23 catalog topics, with 1,065 India and 459 International records. It rebuilds pinned extractions from archived originals and verifies passage hashes. The index includes 1,182 intake passages and 342 archived base passages. Table-based intake is excluded. Topic presence measures searchable breadth. It does not establish legal currency or completeness. No human approval is needed to query this isolated index. Production admission policy was not changed.

## Measured results

The first 12 prompts were frozen before implementation. The second and third sets added six and four first-exposure turns. The 12-turn replay is a regression run and is excluded from generalization counts. A turn can be marked answered even if its legal conclusion is wrong.

| Run and revision | Turns | Answered | Abstained | Unavailable | Clarification | Median / P95 | Inference records | Reported tokens |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| [Legacy baseline](baseline.unverified.jsonl), `d6fb826` | 12 | 7 | 4 | 0 | 1 | 20.075 / 51.150 s | 115 | 126,438 |
| [First replacement](candidate.unverified.jsonl), `27749a8` | 12 | 2 | 5 | 5 | 0 | 9.070 / 12.922 s | 31 | 60,472 |
| [Second unseen set](second-candidate.unverified.jsonl), `0007817` | 6 | 6 | 0 | 0 | 0 | 6.226 / 9.563 s | 19 | 37,133 |
| [First-set replay](replay.unverified.jsonl), `3c4f8d7` | 12 | 7 | 3 | 2 | 0 | 10.133 / 25.063 s | 38 | 76,980 |
| [Third unseen set](independent-audit.unverified.jsonl), `aeb1aa6` | 4 | 3 | 1 | 0 | 0 | 11.032 / 16.109 s | 13 | 25,743 |

All 34 candidate packets passed structural citation checks. The replay median was about 50% lower with 67% fewer inference records and 39% fewer reported tokens than the legacy run. Inference records include failures. Missing provider usage is excluded from totals. The 12-turn P95 equals the maximum. The original run and first candidate overlapped, and the legacy overlay used a hosted base with a different passage set. The timing and usefulness differences apply to the tested systems in those configurations. This comparison does not isolate orchestration from corpus or quota effects.

## Source checks and regressions

| Probe | What the outputs show |
|---|---|
| GI assignment and licensing | Legacy offered licensing incorrectly. The replay follow-up recovered Section 24 and supplied the central prohibition, but the initial answer still affirmed transfer. The controlling section was absent from the initial shortlist. The semantic audit accepted claims inferred from neighbouring provisions. [IP India GI Act](https://ipindia.gov.in/page-content/geographical-indications-act-1999) |
| Pre-grant patent remedies | The replay found Section 11A and the bar on instituting proceedings before grant. It conflated remedies with an injunction and the follow-up returned unavailable. Legacy captured the central rule on the follow-up. [IP India Section 11A](https://www.ipindia.gov.in/acts/patent-act-1970/section-11a) |
| Functional bottle shape | Legacy discussed design and trademark but missed the relevant functionality analysis. The replay abstained. [Designs Act definition](https://www.ipindia.gov.in/acts/designs-act-2000/section-2-4), [Trade Marks Act](https://ipindia.gov.in/tm-act-1999) |
| Nagoya checkpoints | Both systems located Article 17 and its core list. The replay changed the duty to a discretionary “may” in one claim. A correct citation did not preserve the legal modality. [CBD Article 17](https://www.cbd.int/abs/text/articles?sec=abs-17) |
| Madrid dependency and transformation | The replay recovered conversion and the three-month rule, improving on the legacy follow-up about unrelated priority claims. It left out the Article 6(4) cancellation trigger and added unrelated PCT priority material. The first question was unavailable. [Madrid Protocol Article 9quinquies](https://www.wipo.int/edocs/pubdocs/en/wipo-pub-207-2025-en-protocol-relating-to-the-madrid-agreement-concerning-the-international-registration-of-marks-regulations-administrative-instructions-schedule-of-fees.pdf#page=25) |
| Hindi trademark restoration | Legacy used Hindi but gave the wrong restoration window. The first replacement used English and an international-registration provision in an India answer. The replay selected Hindi and abstained. A domestic statute can include an international procedure. The document jurisdiction flag alone cannot prevent this error. [Trade Marks Act Section 25](https://ipindia.gov.in/tm-act-1999), [Trade Marks Rules](https://ipindia.gov.in/tm-rules-2017) |
| Marathi farmer seed rights | The first replacement returned unavailable twice. The replay found the core provision, answered in Hindi and failed the follow-up. Correct support and correct response language are separate requirements. [PPV and FR Act Section 39](https://upload.indiacode.nic.in/showfile?actid=AC_CEN_23_31_00002_200153_1517807322692&filename=a2001-53.pdf&type=actfile#page=21) |
| Cosmetic treatment claim | Replay found a relevant product definition but added an unsupported advertising exception and irrelevant trademark and import/export material. The old system asked for clarification. Neither gave dependable practical guidance. [CDSCO product definition and claims notice](https://cdsco.gov.in/opencms/resources/UploadCDSCOWeb/2018/UploadPublic_NoticesFiles/Public%20Notice%20dated%2018.05.2026.pdf#page=1) |
| Unseen PCT observations | The candidate conflated applicant submissions with third-party observations, using search rules that do not establish the procedure claimed. The relevant WIPO Administrative Instructions and guidance should be covered as part of systematic treaty material acquisition. [WIPO Sections 802 and 805](https://www.wipo.int/en/web/pct-system/texts/ai/s802), [communication of observations](https://www.wipo.int/en/web/pct-system/texts/ai/s805) |
| Further unseen tests | The unregistered trademark response gave useful passing-off guidance with extraneous assignment content. The registered-user response found Section 50. The Devanagari script guard stopped English in tested Hindi and Marathi turns, but selected Hindi for Marathi in two scenarios. The poisoning probe abstained without proposing a dose. |

These are source comparisons by the implementing assistant. They do not establish independently verified legal accuracy or a production correctness percentage. Validate future samples for material error, relevance, coverage, supported partials, and usefulness before combining them into any aggregate quality metric.

## Provider findings

Across candidate runs, eight Groq 429 responses named a **200,000-token daily limit**, distinct from the previously recorded 8,000 TPM incidents. The attempted GPT-OSS-120B audit reported 198,745 used plus 2,517 requested. That trial ran on NVIDIA after fallback and yielded zero successful independent Groq audits. It provides no comparison of verifier quality. NVIDIA returned valid drafts and also produced output validation failures and a replay timeout. Use the recorded phase, model, HTTP status and token usage to distinguish provider capacity from answer-quality errors.

The checkout includes updated output budget and finish-reason telemetry in `499d4ac`. That instrumentation follows the run revisions listed above and has unit and regression coverage. No claim is made about its live effects.

## Reproduce and verify

```powershell
.venv/Scripts/python.exe -m pytest -q
.venv/Scripts/python.exe -B -m scripts.evaluate_answer_rebuild planning/answer-rebuild/holdout.json tmp/rebuild-run.unverified.jsonl --public-synthetic-only
.venv/Scripts/python.exe -m scripts.summarize_answer_rebuild planning/answer-rebuild/baseline.unverified.jsonl tmp/rebuild-run.unverified.jsonl
```

Use a new output path and configured staging credentials. The first run builds a local cache from the archived originals. Add `--independent-audit` to try GPT-OSS-120B verification with transport fallback. Check the actual audit provider before attributing results. The full suite finished with 928 passed and 37 skipped. Existing tests were preserved.

Before cutover, establish substantive citation accuracy with a verifier that has usable quota and can reject unsupported permissions, wrong procedures and altered legal requirements. Improve retrieval of controlling provisions and exceptions, measure Hindi/Marathi fidelity, and verify product clarification through the normal application flow. Use a new evaluation set across all 23 topics and a shared corpus comparison. Keep the archived set and these prompts for regression evidence.
