# IPShakti · first implementation milestone · SIH 26045

12 December 2026 · Branch `codex/stage1-foundation` · **Hold release. Stop before the next milestone.**

[Original audit](../sih26045-audit/README.md) · [Preserved baseline](../sih26045-audit/baseline.md) · [Roadmap](../sih26045-audit/architecture.md) · [Reviewer preparation](review-intake.md)

## Decision

The measured defects in jurisdiction selection, missing named provisions, uncited general replies and adjacent definitions have reproducible controls. The six live cases passed three times after a second correction to generation. These are development scenarios on the same 436 eligible passages. No legal accuracy, multilingual parity or production-readiness claim follows from these counts.

### Before and after

| Metric | Original application | Corrected | Interpretation |
|---|---:|---:|---|
|Frozen milestone tests|4/21|21/21|Same assertions, synthetic provider and repository fixtures|
|Additional regression controls|—|11/11|32/32 total, including clean Git archive without local environment files|
|Original Stage 3 complete locator sets|5/6 each|6/6 each|18/18 required occurrences after correction, hybrid and lexical|
|Extended staging checks, hybrid|11/17|17/17|Mixed requests must stop before retrieval. Explicit deferral allowed only if named.|
|Extended staging checks, lexical|11/17|17/17|Same policy and prompts with text-only embedding adapter|
|All requested in-scope locator occurrences|26/30 each|29/30 each|Section 6 remains explicitly deferred by the five-issue cap. No credit as a retrieved locator.|
|Offline Python tests|729 passed, 34 skipped|761 passed, 34 skipped|No existing assertion changed. Added 32 tests.|
|Frontend voice and packaging|16/16|16/16|Separate clarification suite also passed 7/7. No frontend edits.|

The [original 17 paired probes](../sih26045-audit/replay.md) bypassed the service policy. The new [staging harness](../../scripts/check_sih_milestone.py) exercises ChatService.chat and records the packet handed to a stub which always abstains. The two switch cases require no packet, and the three missing-definition cases require a coverage gap and no generation. They do not count as successful retrieval. Explicit references use exact locator filtering even in the hybrid configuration. The first six fixtures are unchanged. Timing and scope comparisons below use the same new harness before and after.

* **Hybrid** median 1.110 s before, 1.312 s after, a 202 ms increase. Total 22.016 s before and 21.890 s after. [Before](before-hybrid.json) · [After](after-hybrid.json)
* **Lexical** median 0.422 s before and 0.344 s after. Total 11.188 s before and 7.922 s after. [Before](before-lexical.json) · [After](after-lexical.json)
* Samples include early exits, hosted latency and differing issue counts. No causal speed claim. Hybrid configuration still requests embeddings for exact-only turns, even though SQL resolves those references without vector ranking. The cloud fallback works with no vector. This leaves avoidable overhead.
* All runs use the configured staging profile, synthetic inputs, actual hosted search and the same release names, counts and fixture digest. No claim of byte-identical database snapshots. Inference provider versions behind aliases can change.

### Live conversation results

All live trials used fresh `respond(request, [])` calls through the configured providers. No account, persistence, browser or production deployment was involved. [First corrected retrieval run](after-live.json) · [Draft fix](final-live.json) · [Repeat 1](repeat1-live.json) · [Repeat 2](repeat2-live.json)

| Scenario | Original symptom | Observed in each of three post-fix runs |
|---|---|---|
|Geographical indication|Uncited definition on first conversation call|Abstained with no evidence or claim|
|PCT Article 33 under India|International source retrieved, generation unavailable|Switch before search|
|Indian Section 10 with PCT Article 33|Mixed direct answer including unrelated Section 120|Switch before search|
|Phytopharmaceutical definition|Answered neighboring definitions despite missing primary evidence|Abstained, no adjacent claims|
|Regulations 13 and 4|Only 13 survived selection|Both cited. Seven, eight and seven claims in 9.188, 15.250 and 14.891 seconds|
|Ayurveda Aahara definition|Answer from order paragraph (b), text fallback empty|Answered from Regulation 2 in 5.546, 6.813 and 9.016 seconds|

The first retrieval correction supplied both regulations, yet the model spent eight claims on Regulation 13. That run scored 5/6 and is retained. A new failing test isolated the omission. The prompt now reserves one point per supported named provision before expansion. A missing citation with evidence in hand uses the existing one-repair budget. Missing evidence never triggers a request to invent support. The repaired draft still undergoes citation and support checks. The three final runs scored 6/6 each. Two paired calls encountered Groq HTTP 429 and recovered. Provider-reported input/output token totals were 8,908/624, 8,984/679 and 13,521/1,268 respectively. These exclude unreported usage. Billing cost is unknown.

The six-case live gate checks dispositions and source presence. A passed paired case may still be partial in substantive coverage. Three repeats share six prompts. They do not represent 18 independent questions. The larger 25-call audit sample and this focused live sample have different compositions. Do not compare their aggregate answer rates.

## Changes and requirement coverage

| Work and SIH requirements | Delivered evidence | Remaining limit |
|---|---|---|
|A · R20, R25, R27|Independent [expectations](../../evaluation/schema.py), [serialized response checks](../../evaluation/milestone.py), optional Stage 7 integration, [offline CI](../../.github/workflows/sih-acceptance.yml), [acceptance suite](../../tests/test_milestone_acceptance.py) and opt-in staging replay. Oracle rejects wrong disposition, unsupported fixture text, false quote, wrong authority, dropped references, reversed negation and scope/date/fact mismatches when configured.|Fixture whitelists and forbidden assertions do not establish semantic correctness for arbitrary prose. No independent expert labels, load trial or hosted CI execution.|
|B · R2, R15–16|Immutable scope at service boundary. Topic detection can recognize PCT in India for switch guidance. Search cannot override user scope. Wrong-layer sources withheld before generation. Saved responses, speech, export and research snapshots check source scope.|Cross-layer comparisons are declined with instructions to ask separately. Only PCT has international coverage. No new treaty or market content.|
|B · R3, R6–9, R20|Preserve explicit references through dialogue and slot limits. Route named provisions separately. Reject ambiguous instrument selection. Filter before spending context. Require primary issue evidence and a matching supported claim. Definition and category requirements now receive distinct issues.|Existing topic recognition and three-field intake remain limited. Named-reference grammar does not cover every citation form or instrument. A partial response can still omit supported details and must expose missing issues.|
|B · R19–20, R22|Server-owned general messages, scope-aware abstention, checks on clarification text, exact quote validation for each attached ID, legacy packet screening and current eligibility recheck before cache reuse. Invalid legacy responses are withheld without deleting stored originals.|No change to technical legacy eligibility or date review policy. Intake screening is heuristic. The response contract does not prove entailment, review translated answers independently, or certify every original document.|
|C preparation · R11, R13–14, R18–19|[Inventory](source-inventory.json) for 14 staging records and seven unapproved leads. Reviewer roles, onboarding, conflicts, adjudication, data-flow boundaries and stop conditions in [intake](review-intake.md).|No external recruitment, legal sign-off, source activation, scheduling or schema changes. Only 94 date-verified records remain. Manual watch misses the recipe URL and one watched URL has no baseline hash.|

No expansion into D–I. Confidence calibration, actual human handoff, multilingual/voice parity, paid sources and production privacy assurance remain open. Original Hindi, Marathi and Roman Hindi definition failures have not been re-evaluated for language quality. Localized scope-switch guidance has a deterministic Hindi test only. The [audit ledger](../sih26045-audit/README.md) still governs all other requirements.

## Verification and regressions

* Database-enabled suite at 0e15b28 ran without skips. 793 passed, one failed in 153.28 s. This includes 33 of 34 passing database tests. The subsequent evaluator-only checkpoint added one further passing offline case. The final offline suite passed 761 with the 34 opt-in database cases skipped. Both Python runs reported one warning.
* The first synthetic test draft lacked mock database and embedding configuration. The fixture was corrected before the red checkpoint. The comparison starts at that corrected fixture, with an international positive control.
* The first database-enabled run found that a malformed cached packet skipped the existing revocation check. The check now runs before packet validation. The revocation regression test passed on rerun.
* Existing database test `tests/test_conversations.py:190` expects `conversation_v3` for the follow-up policy. The app reports `conversation_v5`. Isolated replay on an archive of 9537246 reproduced the same failure with HTTP 200. The version and assertion are unchanged. Resolve the supported metadata contract before claiming a green integration suite.
* PowerShell execution uses the repository virtual environment. The hosted CI workflow was added but not dispatched. All checked-in evidence contains synthetic results, public source metadata or aggregate diagnostics.

### Reproduce

Run from the repository root. Use a fresh output filename per diagnostic. Staging scripts reject a different release profile or inventory count. The live and hybrid modes require the corresponding provider configuration and consume quota.

```powershell
$env:IPShakti_TEST_DATABASE='0'
.venv/Scripts/python.exe -B -m pytest -q -p no:cacheprovider tests/test_milestone_acceptance.py
.venv/Scripts/python.exe -B -m pytest -q -p no:cacheprovider
npm --prefix frontend run test:voice
npm --prefix frontend run test:questions
.venv/Scripts/python.exe -B scripts/check_sih_milestone.py lexical tmp/m1-lexical.json
.venv/Scripts/python.exe -B scripts/check_sih_milestone.py hybrid tmp/m1-hybrid.json
.venv/Scripts/python.exe -B scripts/check_sih_milestone.py live tmp/m1-live.json
```

The separate opt-in integration suite creates synthetic fixtures inside rollback transactions. Use only isolated staging.

```powershell
$env:IPShakti_TEST_ENV_FILE='.env.staging'
$env:IPShakti_TEST_DATABASE='1'
.venv/Scripts/python.exe -B -m pytest -q -p no:cacheprovider --tb=line
$env:IPShakti_TEST_DATABASE='0'
```

### Git checkpoints

| Commit | Boundary |
|---|---|
|9537246|Original application|
|7d4c1b4|Frozen audit and prior baseline|
|84f9030|Independent acceptance cases before fixes|
|e885750|Scope, citation and persistence boundaries|
|f35a5c4|Issue preservation, primary evidence and cache correction. Paired staging reports measured here.|
|6ce4a10|Named provision coverage in generation. Three live repeats measured here.|
|0e15b28|Localized switch and clarification screening|
|04b8e98|Independent Stage 7 integration and source/reviewer preparation|

No migration or data rollback required. Review commits independently. Do not revert unrelated working-tree changes. A rollback to the original service would restore the known scope and citation defects.
