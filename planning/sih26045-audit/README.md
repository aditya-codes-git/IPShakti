# IPShakti independent architecture audit · SIH 26045

12 December 2026 · Ministry of Ayush / All India Institute of Ayurveda · Decision requested before implementation

**Do not release as a general Ayurveda IP and regulatory advisor.** Preserve the application shell, PostgreSQL, evidence review machinery and citation controls. Replace the path that decides what the user asked, what authority applies, which evidence is indispensable and whether an answer may be displayed. A limited reviewed pilot is feasible on this stack. Adding more passages to the current decision path would amplify existing mistakes.

[Measured baseline and failures](baseline.md) · [Reproduction notebook](replay.md) · [Target architecture, milestones and acceptance gates](architecture.md)

## Why this decision

1. **Citation enforcement ends at a branch boundary.** The same GI definition request abstained in chat and returned an uncited definition through respond. The latter is the actual conversation entry. A deterministic stub reproduces this. This alone blocks release.
2. **The jurisdiction selector is advisory in one direction.** India admitted PCT and Indian evidence into one generated response, including an unrelated Indian penalty provision. International suppresses most other routes. A badge on an individual source cannot separate the answer sets.
3. **Evidence exists but gets discarded.** Both retrievers found Regulations 13 and 4. Issue selection kept 12 and 13. The displayed coverage accounted for labels alone. Better embeddings cannot fix that loss.
4. **Most required authorities are absent.** Of 436 eligible passages, only two cover the AYUSH drug topic. Only the recipe supplement carries verified date flags. A phytopharmaceutical question got neighboring definitions despite a recorded gap for the requested concept.
5. **Generation and translation add independent failure modes.** Correct PCT retrieval preceded verification failures and rate limiting. Three non-English variants produced no definition. A replacement model would require a controlled comparison.

These are engineering findings against the supplied brief. This audit does not certify legal interpretations, actual reviewer qualifications, regulatory compliance or production behavior. No application or infrastructure change is included.

## System traced

| Boundary | Actual path | Architectural consequence |
|---|---|---|
| Delivery | Dockerfile builds React/Vite, runs one Uvicorn worker. frontend/src/App.tsx sends scoped authenticated saved turns. backend/main.py and conversations.py dispatch through ChatService.respond. | Packaged JSON and database eligibility can diverge. Settings defaults disable knowledge and select baseline. Audited staging overrides both. Record an effective deployment manifest. |
| State | Supabase Auth lookup in auth.py, conversation ownership and idempotence in conversations.py, history, subjects and corrections in conversation_context.py and conversation_memory.py, research findings linked to turn and claim index in database/research_workspaces.sql. | Keep ownership and corrections. Claim position is a fragile identity across regeneration. A workspace is user context, never legal authority. |
| Intent | dialogue.py builds bounded history, calls a structured planner or a definition fast path, accepts general, clarification, legal and verification decisions. languages.py normalizes. classification.py, assessment.py, clarifications.py and question_planning.py reinterpret intent and facts. | Repeated classification can disagree. The two legal vocabularies already diverge. A general response can bypass retrieval. |
| Intake | ProductFacts in models.py stores intended use, formulation basis and therapeutic claims. Adaptive questions and free text add context. classify maps selected values to provisional hints. | No durable typed evidence for text edition, process deviations, ingredient origins, applicant, market or ABS transaction. A candidate name is insufficient for downstream decisions. |
| Collection | scripts/collect_phase1.py gathers candidates. build_phase1_corpus.py uses page ranges, provision patterns and token splitting. Separate Aahara extraction/release scripts add order and recipes. prepare_category_evidence.py creates a review packet with zero published passages. | Candidate counts and linked PDFs overstate answerable scope. Schedule exclusions, partial sections and historical compilations must be explicit. |
| Governance | backend/knowledge.py, database/knowledge*.sql, scripts/publish_knowledge_release.py track snapshots, legal periods, review, tables, publication and events. source_watch.py detects changes. | Useful foundation. Default eligibility also admits technical legacy rows. An explicit date uses verified intervals. Manual workflow dispatch, first 12 manifest entries and no automatic triage SLA do not demonstrate continuing currency. |
| Search | service.py builds one focused question per issue. repository.py filters release, revision, jurisdiction, topic, status and knowledge metadata. English FTS removes frequent terms when possible. BGE-M3 1024-d cosine cutoff 0.35, top 30 per list, reciprocal rank fusion constant 60, locator and recipe ordering, six rows per issue. | Exact locators still compete for slots. Regex over display labels cannot disambiguate instruments. Lexical fallback still requires matching embedding revision. Filtered scans and per-term counts need profiling before expansion. |
| Selection | question_planning.py caps five issues, filters by required terms, definitions, kind and recipe, reserves anchors and caps eight passages / 18,000 text characters. It then removes unassigned passages. | Some requested issues never exist in coverage. Later removal can waste reserved space. Character limits omit other prompt overhead. Multiple excerpts of Section 10 are legitimate parts. Never deduplicate by locator alone. |
| Answer | model_routing.py, generation.py, generation_recovery.py and service.py select providers, generate structured claims, repair, verify, audit and sometimes recheck a supported subset. verification.py checks quotes, locators and selected wording. answer_coverage.py joins issue IDs and evidence. | Good defensive layers. A generator may audit its own work in a separate call. Support for a claim does not prove responsiveness. A single invalid claim can discard an entire draft. |
| Return | Used evidence is rechecked before success. languages.py applies translation and fidelity checks. chat-answer.tsx exposes sources and unresolved issues. thought-line.tsx reports evidence status. media.py, speech_jobs.py and label_review.py support alternate input and playback. | Status, answer prose, localization, speech, cached turns and exports need one final contract. A static disclaimer or a correct quote cannot compensate for the wrong authority. |
| Operations | operations.py keeps 300 process-local samples. main.py readiness uses positive inventory and any prior successful answer. | Restart loses history. A previous success does not establish current upstream availability or per-domain readiness. |

## Requirement ledger

**Partial** means some supporting implementation or measured behavior exists. **Failed** means a counterexample violates the requirement. **Missing** means no complete path or eligible authority was found in the audited release. **Unproven** requires additional testing or independent review. IDs map to work packages in the [plan](architecture.md). Examples from the brief are acceptance scenarios for expert review, never encoded legal conclusions.

| Requirement | Finding and evidence | Work |
|---|---|---|
|R1 Deployable, plain-language Ayurveda guidance for practitioners, researchers, startups, MSMEs and cultivators|Partial. Docker, authenticated chat, workspaces and source views exist. Availability and comprehension by audience unproven.|A,H|
|R2 Explicit India versus international, visibly distinct answers|Failed. App selector resets context, but classification.py:route_topics adds pct first and service.py:243 overrides jurisdiction. Baseline 11–12.|B|
|R3 Classification first for product decisions, minimum clarifications|Partial. Two questions observed for incomplete intake. Three structured fields and multiple intake gates. Roman Hindi definition got a questionnaire. No measured necessity per question.|D,G|
|R4 Classical/generic, authoritative First Schedule formula and method, TK, Section 3(p), TKDL|Partial. Candidate hint, two historical definitions, exclusion and pointers. No validated text/formula/process match or combined posture.|C,D,E|
|R5 Patent-or-proprietary medicine|Partial. Modified basis suggests candidate and separates drug term from patent ownership. No validated ingredient, exclusion or licensing chain.|C,D|
|R6 New/non-classical drug, safety, effectiveness, clinical evidence and separate patent potential|Missing decision pathway. A “new” hint and preparatory data do not supply reviewed criteria or evidence requirements.|C,D|
|R7 Phytopharmaceutical|Failed for definition. Purified fraction hint exists. Service returned adjacent definitions with a specific gap.|B,C,D|
|R8 Ayurveda-Aahar versus other food and nutraceutical|Partial. Regulations and recipe list work on selected questions. Schedule coverage absent, spelling sensitivity, nutraceutical abstained. Recipe presence cannot decide eligibility.|C,D|
|R9 Cosmetic and competing therapeutic claims|Partial intake conflict handling. Missing governing definition in tested path. Cosmetic abstained.|C,D|
|R10 Each route carries regulatory, IP, TK and ABS implications|Missing integrated workflow. fact_topics only adds selected category topics. No mandatory cross-domain obligation inventory.|D,E|
|R11 Patents Act and 2024 Rules, prior art and traditional knowledge protection|Partial. Selected consolidation, Section 3 excerpts and examination guidance. No eligible dedicated Rules instrument. Plural Act route missed. No record-backed prior-art workflow.|C,E|
|R12 GI, trade marks, designs, copyright, trade secrets, plant-variety rights|Missing dedicated evidence and routes for all six. GI uncited. Plant variety protection misrouted. Collection seeds do not establish coverage.|B,C,E|
|R13 Biological Diversity Act including 2023 amendment, 2024 Rules, ABS helper|Partial. Selected rules, amendment, ABS regulations and FAQ. Missing complete reviewed Act lineage and fact-driven checks across actor, resource, origin, activity, transfer and IP stage.|C,D|
|R14 Drug law, advertising including Drugs and Magic Remedies, labelling, food/cosmetic rules|Partial. Historical drug definitions, food provisions, confirmed label observations. No full drug, advertising, general labelling or cosmetics package. Label heuristics do not certify claims.|C,D|
|R15 TRIPS, CBD, Nagoya, WIPO GRATK 2024|Missing all four as eligible regimes. No party, status or applicability model.|C,E|
|R16 PCT, Madrid, Hague, Budapest microorganism deposit route|Partial PCT retrieval, failed scope enforcement. Other three absent. No record-aware filing journey.|B,C,E|
|R17 Key export markets, herbal product access|Missing market-specific law, classification, status and destination selection.|C,E|
|R18 Curated versioned statutes, rules, treaties, pharmacopoeial standards, registry records and case law|Partial. First three represented narrowly. No dedicated reviewed last three collections. Citations in guidance are not source records.|C,E|
|R19 Current law, amendments, effective dates and traceability|Partial. Review and recheck mechanisms exist. Technical rows dominate. Textual “as of” can be rejected before structured date handling. Watch is manual.|C,H|
|R20 Specific mandatory citation, no fabricated authority, safe uncertainty and out-of-scope handling|Failed. GI path, general trivia, dropped provision, irrelevant supported claim. Quote and support audits remain valuable. No measured fabrication rate.|A,B,F|
|R21 Confidence indicator, information-only disclaimer, human IP facilitator|Partial. Standing English composer disclaimer, API disclaimer, static “Partial · dated source snapshots” and trace. No calibrated indication or actionable facilitator route found. Playback omits caveats.|F,G|
|R22 Official free databases, specific record or form, TKDL pointer|Partial. service.py:31–37 supplies IP India, CSIR TKDL, WIPO, Ayush, FSSAI and NBA links. No verified record/form resolution or proof of search.|E|
|R23 Personal paid subscriptions only with explicit logged permission|Missing, appropriately unavailable. No connector grant, scoped execution, revocation or access receipt found.|I|
|R24 Multilingual delivery, national infrastructure such as Bhashini, staged voice|Partial. English, Hindi, Roman Hindi and Marathi paths. Speech capture, confirmed transcripts and English playback. No Bhashini integration found. Three live variants unsuccessful. Native quality unproven.|G|
|R25 Privacy, audit, DPDP alignment and recognised AI controls|Partial. Authentication, ownership, RLS migrations, export/delete, request bounds, metadata handling, review events and allowlisted telemetry. Lifecycle, provider controls and independent assurance unproven.|A,H,I|
|R26 Relational knowledge graph and agentic multi-source reasoning|Partial building blocks. Relational provenance and bounded issue searches exist. No reviewed legal dependency graph or controlled multi-tool execution path.|C,E,I|
|R27 Evaluable accuracy, citation correctness, abstention, multilingual quality|Partial. 70 Stage 1 candidates, 12 Stage 7 cases and substantial regression tests. No independent release-level result on all four dimensions.|A,H|

## Root causes in order of intervention

| Priority | Mechanism and confidence | Discriminating evidence |
|---|---|---|
|P0|Unrestricted conversational prose and divergent scope checks, confirmed|dialogue.py:139–147, 240–246 and final response construction. Live GI plus offline stub. An added GI keyword alone leaves the same branch open to other subjects.|
|P0|Jurisdiction chosen per topic after user selection, confirmed|service.py:242–245 and direct mixed answer. The SQL filter obeys the wrong scope it receives.|
|P0|Requested issues lost before and after SQL, confirmed|question_planning.py:67–165, 220 onward. Food templates skip generic references. Definition takes precedence over category requirements. Coverage sees only planned issues. Cases 4, 7–9 and 13 isolate each loss.|
|P0|Missing applicable evidence and weak primary-question gate, confirmed|Inventory plus cases 15–17. service.py:418–424 allows answered when only an adjacent issue passes. A partial banner still implies usefulness.|
|P1|Fallback ranking and capacity, observed with bounded attribution|Case 9 top six omit definition. Case 13 hybrid missed 39 while lexical found it. Article 33 reached verification then 429. No evidence that changing vector vendor fixes either.|
|P1|Normalization, intake and response parity, observed symptoms|Hindi/Marathi ValueError and Roman Hindi clarification. Capture structured failure reason, normalized concepts and replay under equal quota before blaming translation model.|
|P1|Release coupling and scaling, design risk|One extra release string, recipe-prefix checks, SQL string replacement for eligibility, materialized scans and serial issue calls. No measured load bottleneck. Prove with query plans and concurrency trials.|

## What to stop doing

Stop treating a successful status, matching quote, fetched PDF, green historical report or named product category as proof of task completion. Avoid adding another special-case answer template for every failure. Freeze unrelated interface work for this plan. Defer a new vector database, separate graph service, model fine-tuning and autonomous browsing until controlled comparisons justify them. The highest-value change is an enforceable question-to-evidence contract.
