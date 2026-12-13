# SIH 26045 Milestone 3

Package D implements product intake, cross-domain checks and reviewed excerpt selection. The [roadmap](../sih26045-audit/architecture.md#d--p1--deliver-classification-abs-and-ip-reasoning) requires independent review of the corresponding C packages. No real legal rules or new serving documents were approved. The six candidate routes are navigation aids. Legal accuracy and production release remain open.

## Try the guided review

Use local staging with the latest backend. In PowerShell, run .\scripts\run_staging.ps1 -Build from the repository root on an available port. Sign in with the staging gate and staging account. Select India and English. Use synthetic examples.

1. Start a new chat with **Assess my product**. Choose Food, then No for therapeutic claims. Identify the recipe basis or choose Not sure. Inspect the open checks for product route, IP, access and benefit sharing (ABS), and marketing.
2. Send **Change therapeutic claims to yes**. Expect the food route to become unresolved. Earlier history remains available with a change notice on reload.
3. Send **Check ABS** in the same chat. Try a cultivated plant, a foreign recipient and a filing. Verify the unresolved checklist. No fee, exemption or official approval should be inferred.
4. Try **Check IP** for confidential know-how, or **Check marketing** with different draft and printed wording. These questions collect information for review. They do not search registries or certify packaging.
5. In a new chat ask **What is Ayurveda Aahara?**. The definition should go to the existing retrieval flow without a product questionnaire.

These English commands remain available for detailed intake. The shorter conversation below uses ordinary language. English category responses carrying an assessment brief also surface open checks. Structured continuation uses the most recent compatible saved turn. Dates and open text are user statements. No access-date calculation, definitive classification or personalised legal clearance is enabled.

## Natural conversation follow-up

### Herbal oil replay update

The earlier abstention expectation below applies when no eligible reference is available. The original short intake skipped snapshot retrieval. The new snapshot path looks up exact provisions through the repository and checks jurisdiction, URL, passage digest and continued eligibility before showing a plain-language explanation with the original quote. Reviewed channels still require sealed clauses. This change covers selected food and medicine definitions and disease claims. It does not decide approval or provide a complete classification service.

The reported Food and No exchange returned FSSAI Regulations 2 and 3 against staging data. A cooking follow-up kept the product. Changing No to Yes in a separate run returned Regulation 8. Medicine with a new formulation returned Sections 3(a) and 3(h)(i) from the dated compilation. The first five regression cases failed before the fix. All seven now pass. Offline results were 831 passed and 36 skipped. The database-enabled subset passed 54 tests. The frontend build and seven question tests passed. The staging service replay used real repository reads and simulated conversation storage. Browser sign-in, live translation, broad conversational accuracy and independent legal review remain unverified.

In India mode, ask “Which category does my herbal oil belong to?” Reply “It's a food.” Then answer “No” to the disease claim question. Expect a food review starting point and an abstention without reviewed authority. Follow up with “What about sharing benefits with growers?” Expect one question about who obtains the resource. Try “Actually, it's a cosmetic” immediately after the food review in a separate run. The old claim answer should clear.

Clear classification requests and short, unambiguous replies use local handling. Other wording goes through the existing interpreter. A first classification plan asking only about use can enter the same flow after the server resolves stated facts. The short path collects decisive product facts or one initial domain detail. The remaining checks stay open. Specific legal questions still need retrieval. No authority was added.

### Verification

* Checkpoint 905eb87 froze 17 tests before implementation. Seven safeguards passed on the original code. Ten conversation cases required an unexpected model call. All 17 passed after implementation, along with four additional regression cases at fb64dc4. This measures local handling of selected examples. It cannot establish broad intent accuracy.
* The existing normalized-facts test caught a duplicate question during development. Resolving evidence of user statements before semantic routing fixed it. The full offline suite passed 824 tests with 36 skips, up from 803 passes with the same skip count. The database-enabled run of test_m3_flow, test_m3_contract and test_natural_review passed 47 tests including synthetic rollback checks. The question and voice suites passed 7 and 16 tests respectively.
* Local timing used tests.test_m3_flow.turn with the fixture pipeline and a mock interpreter. Repeat “Can you help me classify my herbal capsules?”, “It is a food.” and “No” 100 times with fresh history. Across 300 turns, median time was 0.37 ms and p95 was 0.53 ms. Interpreter, embedding and generation calls were zero. These timings exclude HTTP, persistence, rendering and live provider latency.
* Hindi, Romanized Hindi and Marathi prompts and option handling were tested with controlled input. Translation and semantic planner outputs were simulated. Live paraphrase recall, native-speaker quality, full browser interaction and end-to-end latency remain unverified. Some portal labels remain in English. Localized checks summarize domains and omit the detailed English missing-field list. Unrecognized option answers can remain unknown. Interrupted conversations and ambiguous product switches still need evaluation.
* The earlier legal review gates and live retrieval limitations below remain open. No independent legal accuracy or minimum-question score follows from these tests.

## Evidence and release constraints

The three existing ProductFacts remain readable. Version 2 of the assessment is stored in owned answer context. It records the research route, answers, update fields, invalidations, outstanding questions and checks. A missing value differs from an explicit unknown. Proposed and printed wording remain distinct. Product, jurisdiction and date boundaries constrain continuation. A stale reply is rejected, and dependent facts are removed when a controlling fact changes. Older answers are retained as history. There is no retroactive deletion of saved copies.

A reviewer may include optional clauses in an attestation using backend/release_gate.py. A clause specifies a research route, domain, controlled equality conditions and an exact source quote with character offset. The authenticated staging reviewer seals these into the existing content-addressed manifest. Only the selected channel can return them. The repository applies the existing date, jurisdiction, source, hash, observation and review restrictions. The assistant rechecks membership before returning exact excerpts with partial coverage. A clause is a source selection rule. It cannot issue a binding outcome. No model-generated rule or free-text answer can be added to a manifest through chat.

The rollback test exercises a synthetic provision, before-date exclusion, matching at current date, mismatch by route, change of claim, source withdrawal and digest tracing. It uses fixture vectors. [Milestone 2 operations](../sih26045-m2/operations.md) still govern independent review, sealing and observation. Live legal activation remains blocked by rights, completeness, unresolved references, OCR and reviewer decisions. Hosted monitoring and its response SLA remain unverified.

## Engineering results

[Acceptance](acceptance.md) was frozen at d0f68bb before application edits. Ten checks failed initially. The previous baseline is bc1f76b. No previously tracked test or staging evaluator changed. No frontend implementation changes were needed. Previous local work remained outside these commits.

* Offline Python passed 803 tests with 36 opt-ins skipped, up from 778 and 35. Frontend tests passed 16 voice and 7 question cases. No interactive browser result is claimed. The full staging suite passed 836 tests in 202.76 seconds before the final stale form and contrary answer refinements. All 26 Milestone 3 checks passed on the final code with staging enabled, including the rollback rehearsal. Each Python suite reported one warning. These runs are reported separately.
* [Navigation](navigation.json) exercised six routes, research and unknown use through the dialogue entry point with synthetic input. No question ID repeated within a scenario. Five routes asked six questions each, cosmetic five, research two and unknown use one. Each batch had at most four fields. All eight withheld unsupported conclusions. The longer ABS checklist can request thirteen fields over four batches. The tests exercise a cultivator, transfer, foreign control and recipient, IP filing, confidential know-how, contrary indications, method changes, substitution, corrections and stale replies.
* The decision scenarios are engineering fixtures. Their route labels and question counts have no independent expert adjudication. The 95% minimum-question gate and expert positive, negative, adjacent and insufficient-fact matrix remain open. The existing human review process must decide acceptable source spans and minimum facts per scenario.
* The previous conversation failure was a routing metadata mismatch on the chat-only adapter. That adapter now reports the legacy conversation_v3 follow-up policy. The current context and full dialogue policy remain conversation_v5. No historical data or test expectation was rewritten.
* An exact provision lookup used to call the embedding provider before Repository.search discarded its vector. The default now skips embedding when every query is an exact reference. Mixed and semantic requests retain their original path. The telemetry decorator now wraps chat again. No serving database migration or deployment occurred.

## Staging measurements

The read-only harness used the same 436 passages and unchanged 17 prompts as Milestone 2. Reports identify HEAD at run time. Some implementation changes were in the working tree. The compatibility profile explicitly set EXACT_LOOKUP_WITHOUT_EMBEDDING=false. All runs used the existing snapshot channel.

| Trial | Frozen passes | Same ordered locator lists as isolated M2 | Median seconds |
| --- | ---: | ---: | ---: |
| [Lexical](lexical.json) | 17/17 | 17/17 | 0.484 |
| [First hybrid](hybrid.json) | 2/17 | 5/17 | Unusable after connection failure |
| [Hybrid retry with exact shortcut](retry-hybrid.json) | 10/17 | 17/17 | 1.187 |
| [Hybrid compatibility](compat-hybrid.json) | 17/17 | 17/17 | 1.985 |

The first hybrid run produced a database OperationalError and provider timeouts. The subsequent fresh connections succeeded. The cause of the connection loss is unresolved. Seven retry failures reflect the frozen requirement for cloudflare_hybrid mode even on exact requests. Those seven returned text_only with the same evidence. These are still failures against that mode contract. A compatibility run preserves the original mode, with higher median time than the M2 isolated 1.594 seconds.

The seven exact cases took a median 0.609 seconds versus 1.594 in M2 and 1.750 in compatibility mode. Combined time was 16.797 seconds versus 14.000 in compatibility mode. One exact request took 10.469 seconds. Skipping unused calls is deterministic. Overall latency improvement is unproven. These samples include network and provider delays.

[Live](live.json) passed 6/6 disposition and source checks. Four abstentions and two answers matched the prior pattern. The two answered cases took 52.515 and 97.438 seconds versus 10.719 and 6.078 in the [M2 repeat](../sih26045-m2/recheck-live.json). The [final repeat](recheck-live.json) passed 6/6 with paired and definition times of 15.922 and 14.61 seconds. These delays undermine usability. No strict-channel legal quality score follows from the live snapshot cases.

## Reproduction

Use fresh output names. Hybrid and live runs use provider quota. Database tests require the existing isolated staging profile.

```powershell
$env:IPShakti_TEST_DATABASE='0'
.venv/Scripts/python.exe -B -m pytest -q -p no:cacheprovider
npm --prefix frontend run test:voice
npm --prefix frontend run test:questions
$env:IPShakti_TEST_DATABASE='1'
$env:IPShakti_TEST_ENV_FILE='.env.staging'
.venv/Scripts/python.exe -B -m pytest -q -p no:cacheprovider tests/test_m3_flow.py tests/test_release_postgres.py
$env:IPShakti_TEST_DATABASE='0'
.venv/Scripts/python.exe -B scripts/check_sih_milestone.py lexical tmp/m3-lexical.json
.venv/Scripts/python.exe -B scripts/check_sih_milestone.py hybrid tmp/m3-default.json
.venv/Scripts/python.exe -B scripts/check_sih_milestone.py live tmp/m3-live.json
$env:EXACT_LOOKUP_WITHOUT_EMBEDDING='false'
.venv/Scripts/python.exe -B scripts/check_sih_milestone.py hybrid tmp/m3-compat.json
Remove-Item Env:EXACT_LOOKUP_WITHOUT_EMBEDDING
```

Checkpoints include d0f68bb for criteria, 3300116 for exact retrieval and follow-up metadata, and c989c15 for assessment, review clauses and testing. No package E or later work was started.
