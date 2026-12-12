# SIH26045 · Milestone 2 evidence report

**Decision · Keep all three packages closed.** The engineering rehearsal passed. No independently accepted serving units were added. Current-law coverage, authoritative answer accuracy and production readiness remain unproven. No production activity or persistent staging migration occurred.

The roadmap names work packages. This milestone covers [C1–C3](../sih26045-audit/architecture.md#c--p0--build-the-authoritative-release-and-temporal-graph) after A, B and C preparation. [Acceptance criteria](acceptance.md) and seven independent checks were frozen at d9d72ac before application changes. All seven initially failed. Milestone 1 remains at b778f2d. Its tests and existing reports are unchanged. [Reproduction and operator guide](operations.md).

## Measured results

| Check | Milestone 1 | Milestone 2 | Interpretation |
| --- | --- | --- | --- |
| Frozen acceptance | 32 passed | 32 passed | Existing cases unchanged |
| Offline Python | 761 passed, 34 skipped | 778 passed, 35 skipped | 17 new offline tests and one extra database test |
| Database-enabled Python | 793 passed, one failure before final evaluator addition | 810 passed, one failure at 9717ec4 | Same conversation assertion. Two later offline tests passed in the final offline suite. The extended database scenario passed separately in 48.52 s. |
| Frontend | 16 voice, 7 question checks | 16 and 7 passed | Existing local frontend, no UI edits |
| Snapshot lexical and hybrid | 17/17 each | 17/17 each in three trials | Same ordered locators in all 17 cases per mode and trial. 436 eligible passages. |
| Live | 6/6 in last three repeats | 6/6 twice | Four expected abstentions, two answers each time. HTTP 429 recovered on the paired prompt in run two. |
| Monitored staging URLs | 12/13 | 13/13 | 12 historical hashes. Section 3 still lacks a trusted baseline. |
| Reviewed releases accepted | 0 | 0 | New evidence remains isolated. |

The full database failure remains [test_conversations.py line 190](../../tests/test_conversations.py#L190). The assertion expects conversation_v3, while the response reports conversation_v5. [Milestone 1](../sih26045-m1/README.md) reproduced this before this work. No expectation was changed. Intermediate checks caught a readiness query regression, corrupted punctuation and a misplaced generation budget decorator. All four affected checks passed after fixes. The remaining warning concerns the Starlette test client and AnyIO.

### Retrieval timing

Medians in seconds over the same 17 prompts. Provider and network time are included. The initial trials overlapped other checks. The isolated trial and fresh control ran sequentially without a concurrent database suite.

| Run | Lexical | Hybrid |
| --- | ---: | ---: |
| Frozen Milestone 1 | [0.344](../sih26045-m1/after-lexical.json) | [1.312](../sih26045-m1/after-hybrid.json) |
| First | [0.312](lexical.json) | [1.125](hybrid.json) |
| Recheck | [0.766](recheck-lexical.json) | [1.578](recheck-hybrid.json) |
| Isolated | [0.516](isolated-lexical.json) | [1.594](isolated-hybrid.json) |
| Fresh b778f2d control | [0.688](control-lexical.json) | [1.422](control-hybrid.json) |

Against the frozen baseline, isolated medians increased by 172 ms lexical and 282 ms hybrid. Against the fresh control, lexical improved by 172 ms and hybrid regressed by 172 ms. Isolated totals were 16.813 and 30.000 seconds versus 17.843 and 24.125 in the fresh control. The control loaded backend Python modules from git archive b778f2d in memory using the unchanged staging harness. Its backend_revision identifies that code and revision identifies the workspace. These sequential samples cannot separate SQL cost from network and provider variability. The strict path has no real-package latency baseline. [Live run one](live.json) and [run two](recheck-live.json) test dispositions and evidence presence. Neither independently grades legal correctness or multilingual parity.

## Evidence coverage

[Queue](queue.json) reconciles 14 staging records, 13 unique URLs and all seven earlier candidate hashes. [Initial capture](candidates.json), [retry](retry.json), [alternate sources](alternates.json), [record attempts](records.json) and [public pages](pages.json) contain 61 distinct leads across the batches. Repeated attempts count once. Re-reading the local archive verified 47 distinct SHA-256 digests. 33 await review. 28 are on hold including 14 failed captures. The consolidated queue supersedes initial pending flags. Raw files remain outside Git. Hash verification establishes byte identity only.

| Package | Captured | Remaining release blockers |
| --- | --- | --- |
| C1 pilot, 16 | IP India Act, patent guidance and Section 3 page, CSIR TKDL access page, Ayush and CDSCO drug material, FSSAI notifications and recipes, NBA FAQ and rules, WIPO Lex [Act](https://www.wipo.int/wipolex/en/legislation/details/23111) and [amendment](https://www.wipo.int/wipolex/en/legislation/details/23716) | Verify commencement, gazette originals, 2024 rules and later changes, forms, exceptions and links. Establish First Schedule and pharmacy text rights. Two of two definition pages and 170 of 172 recipe pages have sparse extracted text. TKDL pointer gives no protected database access. |
| C2 national, 18 | Patent notices, GI legislation and register list, marks, designs, copyright, varieties, trade secret overview, advertising and magic remedies, food labels, supplements and cosmetics. C1 drug texts also support review of classical, proprietary, new and phytopharmaceutical distinctions. | No licensed pharmacopoeial package, complete amendment chains, verified judgments or route-by-route registry status. WIPO judgment landing page is insufficient. PDF response failed format validation. Trade secret guidance requires primary evidence. A register list cannot verify current individual rights. No classification decision was enabled. |
| C3 international, 13 | TRIPS, CBD, Nagoya, [GRATK text](https://www.wipo.int/wipolex/en/text/593055) and status sheet, PCT text, status and FAQ, Madrid, Hague, Budapest, EMA herbal page and FDA botanical guidance | Review treaty versions, party status, dates, reservations, translations and national applicability. Confirm PCT status document rights before use. Destination guidance lacks complete binding market-access regimes. |

Two earlier patent leads mislabeled as 2024 are held. [Lead b](https://ipindia.gov.in/storage/uploads/docs-operator/abe2c205-8792-4743-be37-716b51eb9a0e.pdf) contains a 2020 notice. [Lead d](https://ipindia.gov.in/storage/uploads/docs-operator/530b41ba-96f5-4e6a-abf0-8761b4d0f684.pdf) contains a draft. Leads a and c need reconciliation against operative editions. The advertising PDF begins with a press release before gazette material. Interpret each part separately. The queue records failures against original IDs even when another issuer provided a copy. Direct India Code retries failed and PCIMH connections failed. No TLS bypass or inferred approval.

## Architecture and verification

* **Eligibility and traceability.** A shared parameterized predicate replaced SQL policy insertion. The opt-in channel checks revision, model, selected immutable manifest, member fingerprints, effective intervals, reviewed tables, observed hashes and active status. Snapshot mode remains separate. Search, research excerpts, inventory, readiness, response rechecks and conversation cache reuse apply eligibility. Each reviewed hit carries its manifest and version. Changed selection invalidates cached claims. Previous saved history and every downstream export were not audited for retroactive removal.
* **Temporal graph.** Sealing checks exact spans, jurisdiction, mandatory targets and interval coverage. It rejects duplicate or overlapping versions within a normalized instrument, locator and language key. Registry links affect fingerprints. Independent intake must still detect duplicate instruments under different IDs, missing links and legal misinterpretation. Existing indexing remains separate. New topic metadata does not enable new query routes.
* **Amendment rehearsal.** [Rollback-only PostgreSQL test](../../tests/test_release_postgres.py) covers missing selection, missing observations, unreviewed table, separate reviewers, prior version on 31 December 2023, successor on 1 January 2024, both search modes, jurisdiction partition, immutable manifest, stale selection, cache invalidation, changed bytes, explicit resolution, 25-hour expiry, withdrawal and replacement with corrected bytes. Rollback cannot resurrect withdrawn evidence. [Control tests](../../tests/test_review_controls.py) simulate revocation during localization, recheck failure, overlap, invalid references and reviewer access. Synthetic data does not prove substantive agreement between a source PDF and its transcription.
* **Monitoring.** [Report](watch.json) shows 10 unchanged URLs, changed NBA and WIPO FAQ bytes, one missing baseline and 26 unfamiliar PDF links across four indexes. Re-fetches of Section 3 and the WIPO FAQ produced different hashes even within this session. Legal significance remains unknown. Review owners are roles. No person acknowledged triage. Daily and weekly schedules, missed-report alerts and a local page comparison tool are committed. The heartbeat script passed local simulations for missing, fresh, stale and expired artifacts. Hosted scheduling, independent alarm delivery and the one-working-day SLA remain unverified. The report job cannot mutate reviewed observations.
* **Limits.** The grant of rights, legal scope, preparer identity and completeness of citations need independent confirmation. The seal records reviewer assertions. It cannot establish their truth. No approved corpus exists for evaluating strict-mode answer quality. Direct collector imports into the registry remain manual. The legacy topic-specific scripts remain available. No real release was selected. No subsequent roadmap package was started.

Checkpoints include d9d72ac for frozen gates, 489786b for reviewed retrieval, 9717ec4 for reviewer controls and monitoring, and 369fb34 for source reconciliation and the corrigendum rehearsal.
