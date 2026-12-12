# Evidence log · 12 December 2026

[Audit](README.md) · [Runnable probes and exact prompts](replay.md) · [Decision and delivery plan](architecture.md)

## Measurement boundary

Working tree based on 9537246a1e65bcda18f2c8d105b4f05b05f7df0b. Existing local frontend and planning changes included in inspection. Local Python, isolated staging settings, actual Supabase source tables, Cloudflare embeddings, configured NVIDIA/Groq generation and language paths. No application edits, refresh, saved user turns or production calls. SQL probes used SELECTs only. Replay enforces transaction read-only. One shared connection removes pool setup and makes timings optimistic. All prompts synthetic or existing engineering fixtures. Service probes bypass HTTP, session validation, rendering, persisted history and network transit to the app. No claims about deployment parity.

* Python suite 729 passed, 34 skipped, one warning in 10.25 s. Database integration opt-in disabled. Frontend voice/phase5 suite 16/16. No full browser, load, device or restore run.
* Local candidate JSON 110 sources, 6,453 chunks. Packaged base 13 source rows, 342 chunks. Staging 14 source rows, 13 distinct URLs, 436 eligible chunks. The extra 94 are a separate release. Multiple rows can describe one URL. Do not compute coverage from candidate counts.
* Base release ipshakti-phase1-2026-12-07-cloudflare-v1, supplement knowledge-aahara-2025-v1, knowledge enabled, issues_v1. SHA-256 prefixes for local candidate, packaged base, Stage 3 cases and watch manifest respectively 7c9609dc1698c72f, 033526e487e43302, fe7f9385da857e86, 5b45853f66cc7b60. Database snapshot contents were not independently hashed.
* Staging knowledge_versions grouped by state and dates_verified returned 342 technical_checked/false and 94 active/true. Date verification is a stored flag. Reviewer credentials and legal accuracy were not audited. The 12-entry deployment/knowledge-watch.json has 11 populated body hashes.

| Staging topic | Eligible | Observed composition |
|---|---:|---|
| patent |207|6 Section 3 excerpts, 187 consolidation chunks, 14 AYUSH examination guideline chunks|
| food |109|1 definition, 14 regulations, 94 recipe/order chunks|
| pct |75|68 treaty chunks, 6 selected treaty chunks, 1 FAQ|
| biodiversity |43|1 FAQ, 31 rules, 1 amendment, 10 ABS regulation chunks|
| ayush |2|Historical definitions 3(a) and 3(h)(i)|

## Routing controls

For each term, run “Explain the TERM.” through legal_signal and expanded route_topics with empty facts. These are component tests. A conversation rewrite may change results.

* India returned no topics for Patents Act, Patents Rules 2024, geographical indication, trade mark, trademark, copyright, design registration, trade secret, Drugs and Magic Remedies Act and Ayurveda Aahar. Ayurveda Aahara routed to food. “plant variety protection” routed to patent. PCT routed to pct even in India.
* legal_signal missed geographical indication, trade mark, trade secret, TKDL and Biological Diversity Act, among others. The latter two still had downstream topics. The two routing layers disagree before retrieval.
* International reached pct for PCT alone across ten probes. TRIPS, Convention on Biological Diversity, Nagoya Protocol, WIPO GRATK Treaty, Madrid system, Hague system, Budapest Treaty, EU and US herbal market access had no topic.
* Stubbing only the structured model reply to general for the GI definition produced answered with zero claims and zero evidence. The live result below therefore has a deterministic regression test. A separate synthetic test changed blue to green and attached an unrelated second ID. Structural verify accepted it. This isolates the limit of quote matching. The separate model support check was deliberately excluded from that test.

## Paired retrieval

First six use planning/stage3/retrieval-cases.json with current issue planning, stated facts and recipe mode. Each cell shows missing required locator numbers before and after selection. A dash means none missing. Matching uses locator prefixes, not entailment, full provision coverage, authority identity or answer correctness. The other probes are diagnostic contrasts selected during investigation. Do not pool as held-out accuracy.

| ID | Query focus | Hybrid candidates / selected | Lexical candidates / selected |
|---|---|---|---|
|1|Tea category, claims, label|– / –|– / –|
|2|Juice claims, label|– / –|– / –|
|3|Regulation 13|– / –|– / –|
|4|Definition plus category requirements|3 / 3|3 / 3|
|5|Patent 3(p), 3(e), 10|– / –|– / –|
|6|PCT 27, 33|– / –|– / –|
|7|Regulations 13 and 4|– / 4|– / 4|
|8|Regulation 4 alone|– / –|– / –|
|9|Definition targeting Regulation 2|– / –|2 / 2|
|10|Patent 3(p)|– / –|– / –|
|11|PCT 33 with India selected|– / –|– / –|
|12|Indian Section 10 with PCT 33|– / –|– / –|
|13|Six patent provisions|39 / 39,6|– / 6|
|14|Traditional knowledge paraphrase|– / –|– / –|

Both modes scored 5/6 complete sets and 17/18 required locator occurrences on the first six. ID 12 passes the locator metric while violating isolation. ID 9 has an alternative definition in an order. Lexical selected nothing at all. In IDs 15–17 neither mode supplied the requested specific definition. Phytopharmaceutical selected two adjacent drug definitions, cosmetic and nutraceutical selected nothing. No eligible text contained “phytopharmaceutical”.

Hybrid median 1.09 s, range 0.81–2.44 s across 17, including embedding. Lexical median 0.12 s, range 0.06–0.62 s, always second with warm connection. These are elapsed times for the diagnostic loop, not an unbiased speed comparison. Per-case seconds in ID order follow.

```text
H 1.75 1.25 .97 1.16 2.09 1.61 2.03 1.02 .95 1.52 .81 1.05 2.44 .91 .95 .97 1.09
L  .62  .39 .19  .08  .48  .30  .30  .08 .08  .09 .09  .16  .48 .06 .12 .08  .08
```

Controlled lexical change in ID 9 replaced planner focus with “Regulation 2 Regulation 3”. The original focused top six were order paragraphs 1, 2, Regulations 10, order paragraph 3, Regulations 12 and 6. The change retrieved 3 and 2 first and selected 2. In ID 4 even forcing both into candidates selected only 2. The definition predicate still discards category evidence. This demonstrates two independent losses. Appending numbers globally would not repair the planner.

## Live observations

The direct chat path made 12 calls with default India. Median 4.77 s including instant abstentions. Seven answered, four abstained, one unavailable. Three answers were marked partial. The same question appears three times. Counts describe these calls only.

| Direct chat prompt shorthand | Seconds | Observed result |
|---|---|---|
|Aahara definition, three runs|6.22, 5.09, 4.45|Answered from order paragraph (b), 2, 1, 2 claims respectively|
|Regulations 13 and 4|8.94|Eight claims citing 13 alone, partial|
|PCT 33|14.56|International evidence, verification failures then Groq HTTP 429, unavailable|
|Section 10 and PCT 33 in India|20.17|Six claims, both jurisdictions and unsolicited Section 120, partial|
|Phytopharmaceutical|6.25|Two adjacent drug definitions, partial|
|Cosmetic, nutraceutical|1.05, 1.55|Abstained, evidence gaps|
|Geographical indication|0.00|Abstained without topics|
|Section 3(p)|3.84|Answered with one claim and 3(p)|
|Patient dose|0.00|Abstained|

The application entry respond(request, []) gave different results. First batch median 6.55 s. Fresh first turns, no state shared between prompts except service instance and provider capacity.

| Prompt shorthand | Seconds | Observed result |
|---|---|---|
|Regulations 13 and 4|11.12|Two claims citing 13, only food_labels in coverage, partial|
|Phytopharmaceutical|10.22|One claim citing 3(a), category needs information, specific coverage gap|
|Geographical indication|2.97|Answered in message beginning “A geographical indication (GI) is a sign used on products”, zero evidence and claims|
|PCT 33|8.22|International evidence, unavailable, rate-limit message|
|Classify my Ayurvedic product|3.06|Two clarification questions|
|Aahara definition|4.88|One claim, order paragraph (b)|

Second batch tested repeatability and language. GI retry, trade secret and Madrid were unavailable during conversation processing in 26.12, 26.09 and 25.97 s. The France capital question got an uncited general answer in 16.52 s. Hindi and Marathi Aahara definitions ended in normalization_unavailable with ValueError in 6.02 and 5.33 s. Roman Hindi asked for product facts in 8.06 s. Zero of these three returned the requested definition. These runs followed a rate-limit event. The precise language failure cause remains unresolved. Repeat with reserved capacity and recorded normalized intents before drawing model-quality conclusions.

No independent reference answers or qualified bilingual judgments were supplied. Legal accuracy, semantic citation precision, confidence calibration and production availability remain unmeasured. evaluation/stage7.py checks structural properties including URL scheme, language tag, quote membership and coverage count. Empty claim arrays can pass universal checks unless claims are required. A wrong answer with a real quote or an uncited message needs separate scoring. planning/stage7/stage7b-live-summary.json combines revisions. It cannot certify this checkout.
