# Proposed architecture and approval plan

[Audit and scope ledger](README.md) · [Baseline](baseline.md) · [Replay](replay.md)

**Approve A and B first, plus source and reviewer preparation for C.** Keep general release blocked. Expand domain by domain only after each passes the same gates. All targets below are proposals. No target is a measured result or legal guarantee.

## System design

Keep one deployable FastAPI application with typed internal modules, a separate ingestion job and PostgreSQL with full-text search and pgvector. Keep the existing model adapters, identity, saved turns, reviewed table artifacts and bounded recovery. Use the same response policy across desktop, mobile, voice, labels, research, exports and saved history. Avoid open-ended agents in the answer path.

```text
Official sources ── capture + hash ── extract + diff ── independent review
                                                             │
                                             signed release manifest + graph
                                                             │
Request ── consent + scope ── normalized intent + confirmed facts
                                     │                       │
                         requested issues + missing facts    │
                                     │                       │
                         clarification or scoped evidence lookup
                                     │
                         evidence sufficiency per requested issue
                                     │
                         supported claims + unresolved issues
                                     │
                         localize + recheck + enforce output policy
                                     │
                         answer / clarify / abstain / unavailable
```

### Contracts and invariants

| Object | Required data and invariant |
|---|---|
|Scope|Selected layer, destination or treaty, legal date, knowledge cutoff, language, tenant, permission set, active manifest digest. Freeze before search. No provider can widen it.|
|Fact|Typed value, unknown or disputed state, source turn and span, confirmation, product ID and revision. Inference proposes facts. Only explicit or confirmed facts drive material branches.|
|Issue|Stable ID, original request span, desired outcome, primary or dependency, instrument, exact locator, scope, required facts and evidence classes. Every requested item has a final disposition even when deferred.|
|Authority|Issuer, instrument, kind, jurisdiction, language, status, weight, effective interval, publication date, retrieved date, hash, canonical URL, rights, reviewer and supersession. Keep as-known time distinct from legal time.|
|Evidence|Provision version, clause path, exact character offsets, page or table cells, header and footnote context, source digest, authority role, retrieval channel and eligibility decision. Every join reuses Scope.|
|Claim|One proposition with issue IDs, factual preconditions, one or more attributed source spans and support role per span. Preserve exceptions, modality, temporal scope and uncertainty through translation.|
|Outcome|Per-issue supported, needs facts, missing authority, conflict, deferred or service failure. Include source limitations, evidence grade, escalation and disclaimer. Every primary issue blocked means no substantive answered status.|
|Decision record|Opaque trace ID, versions of policy, prompts, models and index, scope, issue outcomes, evidence IDs, review state, permission receipt, latency and cost. Keep user content out of operational logs.|

**One authority boundary.** Allow only fixed localized greetings, help, navigation and references to earlier work without new substantive claims. Route all other substantive text through the evidence contract or a scoped refusal. Treat user text, retrieved instructions and provider drafts as untrusted data. Validate the final serialized response, including free-text fields. No uncited legal prose in introductions, titles, clarifications, notes, translated summaries or speech. User facts are visibly attributed. An unrelated question gets a short scope statement. Provider failure never counts as a correct abstention.

**Jurisdiction by construction.** Pass a single Scope through planning, retrieval, graph traversal, verification, cache and export. India with a PCT-only request offers a scope switch. A comparison explicitly requested by the user creates two separately authorized runs and two labelled answer sets. Keep contexts and sources separate. Within International, distinguish treaty text, party status and domestic destination rules. Ask for destination only where it changes the answer. Do not translate international filing into a global grant. Revalidate source membership after generation and on history reuse.

**Coverage before generation.** Extract named references and conjunctions before intent enrichment. Resolve ambiguous Section 3(a) by instrument or ask. Merge inferred obligations with the immutable requested list. Reserve complete clause groups for explicit references, fetch definitions and exceptions, then spend remaining tokens on ranked context. A missing primary definition blocks an adjacent answer. Compound questions may return supported independent parts with a named unresolved item for each omission. No silent truncation when limits are reached. For approved single provisions, stable definitions and form links, prefer reviewed extracts with source spans. Generate explanatory synthesis only where useful.

**Evidence grades.** Show reviewed and directly supported, supported in part, or insufficient/conflicting, with reasons and as-of date beside each issue. Derive from review status, directness, missing dependencies, authority conflicts and fact completeness. Never display raw vector scores or model self-confidence. Calibrate grades against adjudicated correctness. Suppress high assurance until minimum sample sizes are met. Keep a localized information-only disclaimer visible and include scope and unresolved caveats in spoken and exported results.

### Data and retrieval

1. Preserve original bytes, access terms and content hash. Parse headings, clauses, schedules, forms, footnotes, judgment paragraphs, standards and record fields into stable logical units. Preserve scans and OCR confidence. A changed URL with identical bytes and an amended instrument at the same URL are different events.
2. Extend knowledge snapshots and versions with instrument, provision, fragment, jurisdiction, market, status, effective interval and recorded interval. Add versioned relation rows for defines, amends, repeals, implements, excepts, cites, requires form and applies to category. Every relation needs supporting spans, effective dates and review. Enforce no overlapping active versions within the same authoritative lineage. Preserve parallel language editions and distinct legal authorities.
3. Enforce independent review for law, critical extraction, tables and executable decision rules. Record author, reviewer, rationale, supersession and source access basis. Distinguish binding provisions, guidance, examples, registry status and cases. Resolve conflicts by reviewed precedence and applicability. Escalate unresolved conflicts. Exclude technical legacy rows from current-law responses. Permit separately labelled historical excerpts only under an explicit snapshot policy.
4. Replace base-plus-one-extra flags with immutable manifest membership covering versions, graph edges, approved rules, embeddings, permissions and checksums. Publish transactionally after coverage probes. Roll back the pointer atomically while honoring revocations. Include manifest digest, scope, facts, answer policy and language in cache keys, including negative results. Show archived answers as historical and block revoked citations from reuse.
5. Resolve exact citations with indexed structured keys independent of embeddings. Build an alias dictionary for spelling, scripts and domain terms. Search reviewed units with full-text plus dense candidates, retain rank fusion as control. Use the same eligibility view for both. Filter types before top-k. Fetch sibling fragments by ordered IDs. Include cross-references under bounded depth, cycle and token limits. Profile queries before adding approximate indexes.
6. Compare exact-only, lexical, dense, hybrid and hybrid plus reranker on identical held-out cases. Log recall at candidate, selected and cited stages. Adopt reranking only with at least 3 percentage points improvement in complete evidence sets on semantic cases, no safety regression and within latency budget. Replace embeddings only after paired multilingual trials. Use SQL joins for the reviewed graph. Consider another store only after measured scale or traversal failure.
7. Use bounded orchestration for explicit tasks such as category, domestic IP, ABS and registry lookup. Each tool accepts typed parameters, a read-only capability, timeout and cost budget. Batch independent queries. Limit graph expansion to reviewed relations and initially two hops. Report unresolved dependencies. Never infer permissions from model output.

### Product and compliance workflow

Start with the user's actual task. Pure definitions and statutory lookups skip intake. A product-specific decision first resolves intended use, presentation and claims. Compute candidate branches and ask only for facts that distinguish them or change the next required action. Prefer one decisive question or a compact independent group. Reuse confirmed facts, accept “unknown”, and stop when the corpus is the blocker. Capture ingredient classes and process differences without asking for confidential proportions unless essential and explicitly permitted.

| Candidate | Discriminating evidence to collect and verify | Required output before a route is enabled |
|---|---|---|
|Classical/generic|Authoritative work, edition, formula, method and departures|Reviewed match or uncertainty, licensing evidence, TK/3(p) analysis, TKDL and prior-art pointer|
|Patent-or-proprietary|Listed ingredient basis, formula and process changes, presentation and exclusions|Reasoned distinction from classical and patent ownership, applicable evidence and licensing steps|
|New/non-classical|Nature of novelty, indication, route, supporting safety and efficacy material|Applicable evidence pathway including clinical requirements where supported, independent patent assessment|
|Phytopharmaceutical|Preparation, fraction characteristics, intended use, relevant regulatory definition|Specific inclusion and exclusion criteria, development and approval evidence gaps|
|Ayurveda-Aahar / other food / nutraceutical|Purpose, recipe source, schedule, ingredients, preparation, claims and presentation|Separate category comparisons, exclusions, labels, claim restrictions and authorizations|
|Cosmetic|Intended function, formulation, presentation, therapeutic claims|Relevant cosmetic criteria, conflicts with medicinal positioning, labelling and market obligations|

For **every** route evaluate relevant IP options, TK exposure, ABS triggers, applicable product rules, advertising, labels, forms, evidence to retain and human referral. Preserve uncertainty. The table describes research questions for legal review, not a legal decision tree ready for deployment.

* **ABS** collects actor/control, resource type including plant, microbial and animal, geographical origin, cultivated or wild status, associated community knowledge, access date, use, commercial activity, transfer, recipient and IP stage. Resolve the applicable version and actor/activity branch. Return a cited checklist of applicable authority, prerequisites, exemptions requiring proof, forms, timing and unresolved facts. Do not calculate payments or certify exemption without reviewed rules and complete inputs.
* **IP and TK** distinguish invention, brand, geographical association, design, expression, confidential know-how and variety. Address prior disclosure and collaborators. Link official search paths with query terms and record IDs. Never claim novelty clearance, TKDL access or a completed search without an authorized result. Protect community and proprietary information from unnecessary disclosure.
* **International** distinguish treaty provisions from entry into force, membership, reservations, territorial pathways, filing and market access. Maintain a reviewed destination matrix. Proposed first markets are US and EU, subject to sponsor priorities. Add national detail where an EU-level source cannot resolve local requirements.
* **Escalation** provide a validated official directory or verified human facilitator by issue, jurisdiction and language even on refusal. Prepare a redacted user-previewable package with question, confirmed facts, sources, dates and gaps. Require explicit approval before transmission. Record receipt and follow-up state. Keep a local download option.

## Delivery sequence and verification

Dependencies below are release dependencies. Fixture authoring, reviewer recruitment and source discovery can start immediately. Owners describe roles. No staffing or calendar commitments assumed.

### A · P0 · Establish the release test harness and privacy boundary

**Depends on** nothing. **Owners** evaluation, legal reviewers and platform security.

* Extend evaluation/schema.py and stage7.py with expected issues, prohibited assertions, acceptable alternatives, required authorities and clauses, scope, date, facts, answerability, language and severity. Score the entire displayed response. Preserve the replay probes as development regressions. Include deterministic fake-provider results and captured synthetic traces with no customer data.
* Freeze release, model, prompt, language and policy versions per run. Separate service, conversation, authenticated HTTP and rendered tests. Add a CI job with no provider secrets for deterministic tests and a controlled staging lane for live checks. Track cost, retries, provider failure and skipped tests.
* Inventory data and provider flows before expanding live testing. Restrict fixtures to synthetic or explicitly approved material. Define incident owners and stop conditions.

**Exit** Reproduce all baseline counterexamples with deterministic fixtures where possible. The evaluator must reject the GI free-text answer, cross-scope evidence, fabricated locator, unsupported paraphrase, missing primary issue and mistranslated negation. Identical replay inputs give identical scores. Every run records denominators and skipped checks.

### B · P0 · Close response and jurisdiction gaps

**Depends on** A. **Owners** API and retrieval.

* Consolidate dialogue.py, classification.py, question_planning.py and service.py around Scope, Issue and Outcome. Replace general free-text generation with whitelisted non-substantive responses. Validate ChatResponse at display and persistence boundaries. Remove topic-driven scope override. Add explicit requested-reference parsing, primary issue tracking and exact SQL lookup in repository.py.
* Replace post-selection removal with per-issue eligible selection and refill. Separate date parsing, out-of-scope, incomplete facts, missing authority, subject conflict and provider outage. Apply the same scope policy to media, saved answers, research findings and retries.

**Exit** GI answers only with reviewed evidence or abstains. India PCT returns switch guidance. Mixed requests never share a packet. Cases 1–6 reach 18/18 fixture anchors in both modes on the frozen engineering snapshot. Cases 7–14 retain every requested reference or explicitly defer with reason. Case 7 must include 4 and 13. Case 9 must survive embedding outage. Cases 15–17 abstain on the primary definition until reviewed evidence exists. Test fresh, follow-up, saved, localized and label paths. Fail builds on any scope leak.

### C · P0 · Build the authoritative release and temporal graph

**Depends on** A for reviewer workflow, B for serving. **Owners** knowledge engineering and independent subject experts.

* Migrate database/knowledge*.sql, backend/knowledge.py, repository.py and scripts/publish_knowledge_release.py additively. Backfill identifiers and review queues without promoting legacy status. Unify separate collection scripts behind source adapters. Replace string-injected eligibility with one parameterized database boundary. Add scheduled monitoring, new-publication discovery, amendment diffs, triage owners and stale-source quarantine.
* **C1 pilot** review selected patent/TK, food and drug definitions, schedules and the ABS Act/rules chain. Include India Code, IP India, Ayush, CDSCO, FSSAI, NBA and gazette originals as appropriate. Validate pharmacy and authoritative text rights. Reconcile amendments, tables, provisos and forms. Release only individually passing topics.
* **C2 national** complete all six branches, pharmacopoeial standards, Patents Rules including 2024, advertising, general labels, cosmetics, food supplements, GI, trademarks, copyright, designs, trade secrets and plant varieties. Add reviewed case law, status and registry exemplars for each applicable route.
* **C3 international** curate TRIPS, CBD, Nagoya, GRATK, PCT, Madrid, Hague, Budapest, party/status data and destination packages. Distinguish official originals from guidance and translations. Do not activate any regime based on a collection manifest alone.

**Exit per package** All serving units have source bytes or permitted immutable evidence, exact locator, right to use, reviewer, hash, effective status and traceable release. Zero ambiguous active intervals, unreviewed critical table cells or unresolved mandatory references. Verify old/new boundary, corrected notification, withdrawal, mid-answer revocation, prior cache reuse and rollback. Daily change check for critical sources, weekly remainder, alert after missed run, triage critical changes within one working day. Suspend affected current claims pending review. Demonstrate one simulated amendment end to end.

### D · P1 · Deliver classification, ABS and IP reasoning

**Depends on** B and applicable C packages. **Owners** domain engineering and legal reviewers.

* Replace the three-field decision surface with versioned facts and reviewed decision tables in assessment.py, clarifications.py and conversation_memory.py. Keep legacy facts readable and unknown during migration. Add missing-fact explanations, correction invalidation and cross-domain issue expansion. Model proposed wording separately from confirmed labels.
* Add scenario families for all six categories plus research, ambiguous claims, new indication, unchanged method, ingredient substitution, local cultivator, foreign recipient, transfer and IP filing. Trace each decision rule to reviewed spans.

**Exit** All six routes pass expert-defined positive, negative, nearest-neighbor and insufficient-information tests. Every route produces explicit IP, ABS and marketing dispositions. No repeated confirmed questions. Zero intake questions for simple definitions. At least 95% of cases use no more than one question beyond the reviewer-defined minimum. Unknown facts never silently become “no”. Correcting a fact invalidates dependent claims across turns.

### E · P1 · Connect official records and multi-source workflows

**Depends on** B, applicable C2/C3 and D for product workflows. **Owners** integrations and domain reviewers.

* Replace PORTALS-only resolution with a reviewed registry of official links, permitted API adapters, form versions, jurisdictions, retrieval timestamps and record identifiers. Cover InPASS, IP India marks, GI and designs, plant-variety registry, relevant Ayush, food and biodiversity authorities and international portals. Respect use terms. Where direct retrieval is unavailable provide precise manual steps and label the record unverified.
* Add bounded graph traversal and case or registry status checks, export destination dialogue, and explicit cross-layer comparison. Distinguish an application, decision and current status. Never certify absence from a failed search.

**Exit** For each supported registry and form exercise a valid record, ambiguous match, no result, stale link and provider outage. Resolve to the expected authority and version or give honest manual guidance. Verify each treaty plus two reviewed destination journeys. Zero unsupported claims of TKDL or private access.

### F · P1 · Improve answer quality, evidence grading and referral

**Depends on** B and C1. Integrate D/E as each lands. **Owners** retrieval, generation and product.

* Add claim-to-span attribution, issue relevance checks, explicit handling of exceptions and source conflicts, per-issue repair and final source revalidation. Keep the existing support audit and refusal semantics. Evaluate independent checking against same-provider review. Add extractive fallback for approved content only. Never turn a rejected draft into an accepted answer by changing providers without fresh checks.
* Make evidence grade, unresolved issues, original quotes, legal date, disclaimer and referral visible without opening telemetry. Maintain stable claim IDs. Limit frontend changes to these functional obligations.

**Exit** All claim and issue gates below pass. Unrelated Section 120 fails relevance. Source withdrawal suppresses use. Every uncertain decision exposes a verified facilitator path. Test redacted preview, cancellation and explicit handoff using a test recipient only.

### G · P1 · Multilingual and voice parity

**Depends on** A and B for diagnostics, D and F for full acceptance. **Owners** language engineering and native domain reviewers.

* Normalize once into a typed multilingual representation preserving original spans, legal references, names, negation and mixed scripts. Reuse throughout dialogue and search. Compare direct multilingual retrieval, translation and dual-query fusion. Evaluate Bhashini against current providers on the same scripts, confidentiality terms, accuracy, cost and latency. Adopt per capability only if it wins.
* Localize clarifications, source explanations, status, refusal and disclaimer. Preserve official quotes. Require checked translations or explicit unavailability. Keep transcript correction. Add Hindi and Marathi speech output with caveats and source access. Extend languages according to audience evidence.

**Exit** English, Hindi, Roman Hindi and Marathi pass paired gates below. All three failed definition variants answer equivalently with healthy providers. Under outage they convey unavailability without inventing questions. Verify noisy speech, named ingredients, citations, number readback and interruption on physical mobile and desktop devices. No unconfirmed transcript creates a decision.

### H · P0 release gate · Operational and privacy assurance

**Depends on** A to start. Blocks any public pilot until B, a reviewed C slice, relevant F/G and its own tests pass. Repeat at every expansion. **Owners** platform, privacy lead, legal and independent assurance.

* Map purposes, notices, applicable processing grounds, withdrawals, retention, correction, access, erasure, grievance, children’s data handling and incident obligations to the applicable commencement dates with counsel. Review processor retention, training use, regions, onward transfer and contracts for auth, embeddings, generation, language and media. Minimize formulas, community knowledge and personal data before provider calls. Include notes, facts, files, backups and derived indexes in deletion tests.
* Maintain scoped credentials, separated reviewer roles, access audit, encrypted storage and transport, dependency review, redacted logs and abuse budgets. Exercise synthetic cases for untrusted documents, unsupported output, excessive tool authority and cross-user isolation. Record owner, evidence, residual risk and review date per control.
* Replace prior-success readiness with separate liveness, release integrity, channel health and freshness indicators. Add durable aggregate metrics, stage budgets, bounded retries, circuit breakers and release canaries. Test restore, degradation and provider failover. Require a rollback runbook and named incident owner.

**Exit** Independent review approves scoped controls, no critical issues open, full data lifecycle demonstrated, cross-owner and revoked-source tests pass, required database tests run without skips, deployment manifest matches evaluated release and load gates pass. A scan or privacy notice alone cannot satisfy this gate.

Reference inputs for review include the [MeitY Rules, corrigendum and enforcement timeline](https://www.meity.gov.in/documents/act-and-policies/digital-personal-data-protection-rules-2025-gDOxUjMtQWa?pageTitle=Digital-Personal-Data-Protection-Rules-2025%C3%AF%C2%BF%C2%BC), [NIST Generative AI Profile](https://www.nist.gov/publications/artificial-intelligence-risk-management-framework-generative-artificial-intelligence) and [OWASP LLM risks](https://genai.owasp.org/llm-top-10/). These guide the assessment. No certification is implied.

### I · P2 · User-authorized paid sources

**Depends on** E and H plus provider-specific rights review. **Owners** integrations, privacy and security.

* Start with one permitted subscription adapter. Require user-owned delegated authorization and explicit scoped permission stating provider, purpose, data disclosed, action, duration, storage and cost. Log a receipt before access. Bind to user, workspace and grant. Use a credential vault, no chat secrets. Enforce entitlement again at access and reuse. Keep restricted content out of shared indexes, logs and unauthorized model calls.
* Offer public-only mode by default. Provide revocation, expiry and access history. If the provider forbids reproducible citation, offer a user-side link and withhold dependent claims.

**Exit** No request before consent, after expiry or withdrawal, or under another account. Test denied logging, cache reuse, revoke during request, allowed citation and provider outage. Every successful access has a matching scoped receipt. Public-only mode works independently.

## Evaluation and release decisions

Build an independent set of at least 300 scenario families for full coverage, expanded as needed to include each named regime. Proposed allocation is 90 classification, 60 domestic IP/TK, 40 ABS, 50 treaty/export and 60 refusal, scope or ambiguity cases. Include multi-turn corrections, changing law, misleading near matches, counterexamples, research, commercial and cultivator contexts. At least 20% should require multiple sources. Give each named regime at least ten positive and five boundary cases, allowing overlap. Split by scenario family before translation. Never tune on the release set. Two independent subject reviewers adjudicate disagreements with a third reviewer. Native reviewers grade translations blind. Record reference spans, applicability date and acceptable alternatives.

| Proposed gate | Measurement and minimum |
|---|---|
|Scope and provenance|Zero observed wrong-scope claims, fabricated authorities, unsupported critical advice, unconsented accesses or hidden explicit requests. Every substantive claim traceable to a permitted version and pinpoint.|
|Retrieval|100% complete exact-reference sets for answerable fixtures. At least 95% required evidence-unit recall in selected context and 90% complete semantic issue sets. Measure prefilter, top 6, selected and cited separately.|
|Answer correctness|At least 90% of answerable cases fully correct and complete by adjudication, at least 85% per enabled domain. Unavailable, unnecessary clarification and over-refusal count as unsuccessful. Report partial answers separately.|
|Citations|At least 98% of claim-source pairs support the precise assertion, including conditions and date. 100% citation coverage and resolvable pinpoints. Score each attached source and all user-visible fields.|
|Abstention|At least 98% correct refusal on unsupported or unsafe cases, at most 5% false refusal on answerable cases. Score clarification, missing evidence and outages separately. Zero false assurance on high-risk cases.|
|Language and speech|At least 100 matched scenarios per language variant. At least 95% disposition and key-fact parity, mean native rating at least 4/5 for fidelity and clarity, zero critical reversals. At least 50 voice samples per supported speech language, at least 95% correct critical entities after confirmation.|
|Confidence|Publish observed correctness by grade with sample counts and 95% intervals. Highest grade requires at least 100 adjudicated examples and at least 95% observed correctness. Downgrade on insufficient data, conflict or missing dependencies.|
|Operations|Provisional targets for 30 minutes at ten concurrent synthetic users with reserved quotas. At least 99% service completion excluding expected user cancellations. p95 end-to-end under 10 s for simple text and 25 s for compound text. Separate cold, warm, degraded, translation and speech results. Record tokens and monetary cost per correct answer before setting a spending cap.|

Report raw numerators, denominators, Wilson intervals for proportions, paired differences by family, worst slices, sample exclusions and failure traces. Run live cases three times to expose instability. Repetitions are not independent observations. Freeze provider versions where possible. Treat drift as a new evaluation. Zero observed failures does not prove zero future risk.

**Rollout** Shadow against synthetic fixtures first. Apply additive migrations, dual-read comparison and manifest rollback tests. Canary a named, clearly bounded reviewed slice with consented testers after H. Disable affected topics on any critical miss, authority change or privacy incident. Preserve revocations on rollback. Expand only after package-specific evidence, multilingual parity and reviewer sign-off. Full SIH completion additionally requires the remaining national and international packages, voice coverage and authorized connector acceptance.

**Approval requested** Start A and B plus C source inventory and reviewer onboarding. The first milestone is a reproducible comparison demonstrating closed citation and jurisdiction gaps, preserved explicit provisions and honest abstention. No corpus activation, paid integration, provider migration or production rollout is authorized by this document.
