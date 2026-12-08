# IPShakti — staged implementation plan

**Prepared:** 8 December 2026  
**Starting code baseline:** `d82c632`  
**Basis:** [Production-readiness research and roadmap](IPShakti-Production-Readiness-Research-and-Roadmap.md)  
**Status:** implementation plan only. Creating this document does not start development, deploy changes or authorize spending.

## Intended outcome

A dependable Ayurveda IP and regulatory product with maintained legal evidence, useful conversational context, reproducible work outputs, accessible interaction, secure accounts and tested operations.

The application should handle arbitrary input through a controlled outcome: supported answer, supported partial answer, useful clarification, clear scope boundary or recoverable service failure. It cannot truthfully promise correct answers to every possible question or zero complaints.

The stages below are engineering milestones, not labels such as POC or MVP. Completion is based on evidence, not the number of implemented screens.

## Decisions established for the implementation

- Keep the current React, FastAPI and Supabase PostgreSQL foundation.
- Keep Cloudflare BGE-M3 and PostgreSQL hybrid retrieval as the measured baseline.
- Keep existing model providers until a comparison demonstrates a useful improvement.
- Keep Orpheus English speech, with no browser inference/model downloads. Hindi/Marathi text and voice input remain supported; their TTS stays disabled until separately validated and enabled.
- Let users ask direct questions and open independent modules. Do not force a single product journey.
- Preserve existing conversations, account ownership, source releases and working features during migrations.
- Do not silently restore arbitrary shared API cooldowns. Use actual provider capacity, bounded queues and approved abuse controls.
- Use remotely accessible staging previews for acceptance. The user is not expected to test locally.
- Avoid infrastructure migration, fine-tuning, GraphRAG or multi-agent orchestration unless a measured problem justifies them.
- Paid infrastructure, data licences and outside professional services require an explicit budget decision. Planning freedom is not a billing authorization.

## Stage overview

| Stage | Main result | Depends on |
|---|---|---|
| 1 | Baseline, staging, evaluation and safe-change controls | Existing app |
| 2 | Maintained, version-aware legal knowledge base | 1 |
| 3 | Better evidence retrieval with measurable gains | 1–2 |
| 4 | Context-aware, issue-complete, multilingual answers | 2–3 |
| 5 | Reliable voice, packaging review and accessible chat | 1 and stable contracts from 4 |
| 6 | Product workspaces, checklists, reports and team review | 2, 4–5 |
| 7 | Production security, capacity and recovery proof | Starts in 1; integrates 2–6 |
| 8 | Advanced research, change tracking and document modules | 2–4, 6–7 |
| 9 | Independent release qualification and pilot | Enabled modules from 1–8 |
| 10 | Controlled production launch and ongoing maintenance | 9 |

Security, evaluation, privacy and regression testing apply from Stage 1 onward. Stage 7 is the integrated operational qualification, not the first time security is considered.

## Stage 1 — Establish a trustworthy baseline

**Goal:** make improvements measurable and reversible before expanding capability.

### Work

1. Inventory every existing API, model call, data flow, source release, account operation and user-visible feature.
2. Define the supported legal topics, jurisdictions, input modes and known exclusions in a versioned capability registry.
3. Create a staging environment with separate credentials and synthetic/sanitized data; protect it from indexing and accidental public use.
4. Add feature flags for risky capabilities, versioned migrations and repeatable deployment/rollback procedures.
5. Build the evaluation schema and first 60–80 reviewed scenarios. Record required provisions, facts, expected disposition and unacceptable conclusions.
6. Establish a held-out set that is not used for prompt tuning. Grow to at least 300 reviewed scenarios before final release qualification.
7. Record stage-level timing, provider usage, retry/fallback outcomes and corpus/model/prompt identifiers without default prompt logging.
8. Audit exposed secrets, roles and data access. Rotate private credentials that were disclosed; do not mistake public publishable keys for private secrets.
9. Establish the initial threat model and incident-severity definitions.

### Deliverables

- Capability matrix and baseline quality/latency/cost report.
- Evaluation fixtures and a failure register with owners.
- Staging preview, release checklist and tested application rollback.
- Data-flow/threat diagrams and secret-handling inventory.

### Exit gate

The team can reproduce baseline results, identify a failure stage, deploy a candidate to staging and return to the previous working version. Existing account-isolation and saved-chat regressions pass.

**Do not:** advertise a new accuracy rate from a few successful demonstration questions.

**Roadmap coverage:** I14, I17, I18, I20; foundation for all later work.

## Stage 2 — Build the maintained legal knowledge system

**Goal:** retrieve the right version of an authoritative provision, including its conditions and tables.

### Work

1. Introduce immutable document snapshots and provision-level identities.
2. Track authority, document type, official URL, content hash, notification/effective dates, jurisdiction, language and amendment relationships.
3. Separate discovery, extraction, technical approval, legal review, activation, supersession and quarantine.
4. Review the existing 342 passages against the promised capabilities; retain the previous release intact.
5. Prioritize excluded material by questions it would unlock. Process high-value schedules, tables, cross-page conditions and OCR failures before unrelated bulk ingestion.
6. Benchmark layout-aware parsing against the current pipeline. Preserve table units, merged cells, footnotes and original-page coordinates.
7. Introduce parent/subsection/proviso/Explanation/cross-reference relationships without mixing source wording with generated summaries.
8. Create an admin review interface with document preview, extraction comparison, reviewer decisions and an audit trail.
9. Add source-change discovery jobs that produce review candidates, not automatic current-law answers.
10. Reconcile the legal date and source status for each activated capability with a qualified reviewer.

### Deliverables

- Versioned source/provision schema and reversible migration.
- Reviewed source register and priority extraction backlog.
- Structured table artifacts with reviewer sign-off.
- Candidate corpus manifest, embedding profile and activation/rollback procedure.

### Exit gate

- A historical query and a current query select their correct provision versions.
- Drafts and superseded material cannot enter current-law answers silently.
- Every enabled table-based conclusion has reviewed cells, units and footnotes.
- No confidential upload becomes public legal authority.

**Dependency:** independent legal review is necessary. Engineering can prepare and quarantine material but cannot self-certify its legal completeness.

**Roadmap coverage:** I01–I03; foundations for N03–N05, N10–N12.

## Stage 3 — Improve retrieval without guessing

**Goal:** supply sufficient evidence for every issue while maintaining acceptable latency and cost.

### Work

1. Add an exact provision resolver for section/article/rule references.
2. Introduce bounded issue decomposition for compound questions.
3. Create reviewed aliases for statutory abbreviations, botanical names and supported Hindi/Marathi transliterations.
4. Retrieve semantic and lexical candidates per issue; preserve original legal dates, numbers and negations in query rewrites.
5. Expand to required parent provisions, exceptions and cross-references within a controlled context budget.
6. Select context by issue coverage and source diversity; benchmark alternatives to the fixed six-passage limit.
7. Calibrate similarity cutoffs on actual labelled cases. Do not turn similarity or RRF scores into confidence percentages.
8. Compare RRF-only retrieval with a separately hosted/appropriate reranker. Adopt it only if measured answer quality improves enough to justify latency and cost.
9. Add narrowly scoped embedding/retrieval caches keyed by model/profile, corpus, legal date and permission boundaries.
10. Profile SQL and database-pool waits. Introduce ANN only if exact search becomes a demonstrated bottleneck; compare filtered recall against exact results.

### Deliverables

- Retrieval experiments with old/new results, costs and latency.
- Gold evidence sets for compound and cross-language queries.
- Cache invalidation tests and a retrieval-debug view for authorized reviewers.

### Exit gate

Required-evidence recall meets the agreed target on the held-out set, exact-reference behaviour does not regress, and gains translate into better final answers. Cloudflare failure uses the correctly scoped lexical path and reports degradation honestly.

**Rollback:** switch the retrieval-policy flag back to the baseline without reingesting or deleting data.

**Roadmap coverage:** I04–I05 and retrieval portions of I09/I15.

## Stage 4 — Make reasoning, context and multilingual answers dependable

**Goal:** answer the user's actual question with supported conclusions and controlled memory.

### Work

1. Separate question intent, product classification, jurisdiction and effective date.
2. Maintain confirmed product facts with provenance, uncertainty and correction history.
3. Introduce bounded conversational context and explicit reference resolution for follow-ups.
4. Treat previous assistant answers as conversational history, never as legal authority; retrieve fresh evidence for new conclusions.
5. Ask only decisive missing questions. General legal questions must not require unnecessary product details.
6. Replace all-or-nothing handling with per-issue outcomes: answered, partial, missing facts, conflicting authority, coverage gap or service failure.
7. Retain deterministic quote/pinpoint checks and strengthen checks for applicability, exceptions and material omissions.
8. Evaluate the verifier's own mistakes and false refusals against reviewer labels.
9. Validate model routing and bounded fallback on task outcomes. Remove redundant calls where measurements show they add no useful protection.
10. Expand the language glossary and matched-language tests. Preserve original quotes and formal references while checking translated legal meaning.
11. Persist the exact facts, source release and answer version used. Mark older answers when later changes may affect them; do not rewrite history silently.

### Deliverables

- Versioned conversation/product-context model.
- Structured answer contract and transparent coverage/error states.
- Native-reviewed English/Hindi/Marathi evaluation slices.
- Routing/verification comparison report and regression fixtures.

### Exit gate

- Corrections invalidate dependent conclusions.
- A new product cannot inherit unrelated facts.
- Compound questions receive supported issue-specific results.
- No release-critical translation changes a decisive condition, negation or statutory reference.
- Covered questions are not routinely refused simply because the verifier lacks evidence of an irrelevant cross-link.

**Roadmap coverage:** I06–I09 and reasoning portions of I15/I17.

## Stage 5 — Stabilize voice, vision and the complete chat experience

**Goal:** optional interaction features must not make the core application harder to use.

### Voice input

- Keep explicit recording, visible recording state, cancellation and transcript review.
- Test silence, background noise, interruptions, legal references, botanical names and code-switching.
- Preserve typed chat when microphone access or transcription fails.
- Confirm ambiguous important entities instead of silently guessing corrections.

### English voice output

- Keep Orpheus; no local model, GPU or browser speech-synthesis fallback.
- Benchmark first audible audio and entire-answer continuity on actual devices.
- Improve segment boundaries and bounded prefetch; cache unchanged replay audio within account boundaries.
- Evaluate one authenticated speech job per owned answer to reduce repeated authentication overhead.
- Add pause/resume and paragraph selection if device tests establish reliable behaviour.
- Speak only answer paragraphs. Keep sources, status introductions and footer text out of playback.
- Keep Hindi/Marathi TTS disabled; show text normally.

### Packaging review

- Connect extracted text to image regions and retain unknown/unreadable states.
- Confirm category and facts before applying a reviewed rule pack.
- Show observed text, relevant rule, possible issue and missing evidence separately.
- Never describe an unreadable field as absent or a printed licence as verified.

### Chat/UI

- Test persistent composer tools, controlled scrolling, long answers and reopening saved chats.
- Make clarification panels keyboard accessible and preserve focus correctly.
- Add saved-chat search/rename/pin and clear unsaved/retry states.
- Show real processing stages; do not stream unverified legal claims to conceal latency.
- Test WCAG 2.2 AA requirements, reduced motion, screen readers, mobile keyboards and 200% zoom.

### Deliverables and exit gate

A named browser/device matrix and recorded results for full speech playback, cancellation, denied permissions, poor networks, OCR uncertainty, keyboard use and mobile layout. No known freeze, lost composer control, duplicate message or misleading compliance status remains unresolved in the release set.

**Roadmap coverage:** I10–I13, I19; N09 interface foundation.

## Stage 6 — Add durable product workspaces and professional outputs

**Goal:** make IPShakti useful for continuing real work, not only individual questions.

### Work

1. Add multiple named product workspaces, each with its own confirmed facts, documents, labels and chats.
2. Link conversations to a product optionally; preserve the direct-question experience.
3. Add a source explorer with provision/date/status filters and highlighted original-page inspection.
4. Generate an evidence dossier from a frozen answer/fact/source version, exportable as PDF/DOCX.
5. Add reviewer-approved checklists with owner, evidence, unknown/not-applicable states and cited requirements.
6. Add product/label version comparison and selective re-evaluation of affected checks.
7. Add explicit expert-review handoff with user-controlled sharing and correction history.
8. Introduce organization roles only with complete permission tests: owner, contributor and reviewer.

### Deliverables

- Product dashboard and source explorer.
- Reproducible dossier and checklist exports.
- Reviewer workflow, comments, approval history and role matrix.

### Exit gate

An expert can reconstruct a result from its facts and sources. A changed label cannot reuse an unrelated old review. Exported qualifications match the displayed result. Cross-account and cross-organization access tests pass.

**Roadmap coverage:** N01, N02, N05, N07, N09, N10, N13.

## Stage 7 — Prove production security, performance and recovery

**Goal:** qualify the integrated service under failure and load.

### Security and privacy

- Exercise ownership controls across all APIs, caches, exports and document paths.
- Audit the backend database role, grants, RLS assumptions and pooled-connection state.
- Verify provider data settings, retention, deletion, incident obligations and confidential-data disclosures.
- Isolate file parsing; defend against malformed files, decompression bombs, active content and hostile document instructions.
- Restrict future fetchers against SSRF and unauthorized networks.
- Apply secret/dependency scanning, security headers and export escaping.
- Review legal/privacy obligations with qualified advisers; do not infer compliance from enabled features.

### Capacity and latency

- Measure warm/cold operation and per-stage p50/p95/p99.
- Reuse outbound clients and examine authentication/pool overhead.
- Coordinate actual provider limits, bounded queues, circuit breakers, deadlines and retries.
- Test real account/model availability and terms acceptance during deployment preflight.
- Test controlled overload and graceful degradation at approved concurrency levels.

### Recovery and release operations

- Select approved always-on production resources before claiming always-on service.
- Create encrypted off-site backups and restore to a separate environment.
- Include objects/manifests/configuration in recovery, not just database tables.
- Test application rollback and backward-compatible migrations.
- Establish incident owners, status communication and feature kill switches.

### Exit gate

No unresolved critical security finding; successful restore/rollback evidence; measured capacity/latency within published targets; safe outcomes for 429, timeouts, provider outages, malformed responses, database loss and interrupted saves.

**Roadmap coverage:** I14–I18, I20 and operational qualification of all enabled features.

## Stage 8 — Expand through independently gated modules

**Goal:** add depth without weakening the stable core or pretending that collection equals coverage.

Implement these as separate feature flags. Each requires a mini-specification, data/access assessment, evaluation set and operating-cost estimate before coding.

| Wave | Module | Mandatory prerequisite |
|---|---|---|
| 8A | Reviewed regulatory watchlists and affected-work alerts | Reliable change detection, legal review and explicit notification preferences. |
| 8A | Provision/version/jurisdiction comparison | Correct version graph and country-specific applicability. |
| 8B | Prior-art research notebook | Authorized data sources; search reproducibility; no patentability/FTO guarantee. |
| 8B | Private PDF/document questions | Isolated parsing, storage, retrieval permissions and deletion. |
| 8C | Governed official-web discovery | Allowed sources, safe fetching, provenance and quarantine before legal activation. |
| 8C | Fee/ABS calculators | Legally reviewed tables, units, effective dates, actor conditions and exact calculation fixtures. |
| 8C | Official-form draft assistance | Current forms, confirmed facts and mandatory user review; no automatic filing/payment. |
| 8D | Low-bandwidth/mobile application mode | Clear offline dates and no false claim of current-law verification. |
| Deferred | Hindi/Marathi speech | Explicit future decision, server-side voice evaluation and privacy/quota assessment. |

Failure of an expansion module must not prevent a previously qualified core release. Do not market a disabled or unreviewed module as functional.

**Roadmap coverage:** N03, N04, N06, N08, N11, N12, N14–N16.

## Stage 9 — Independent release qualification

**Goal:** establish that the enabled release is ready for ordinary users and difficult inputs.

### Work

1. Freeze the candidate code, corpus, prompts and configuration manifest.
2. Run the 300+ reviewed scenarios, holdout set and historical complaint regressions.
3. Have qualified reviewers evaluate legal correctness, completeness and inappropriate certainty.
4. Have native speakers review the language slices.
5. Run device, accessibility, concurrency, privacy, restoration and failure tests.
6. Run a controlled real-user pilot on the candidate release, with consent and support coverage.
7. Convert every serious pilot failure into a reproducible fixture and rerun affected gates.
8. Publish the supported-capability matrix, known limitations, service status and escalation route.

### Proposed minimum release gates

| Area | Gate |
|---|---|
| Critical legal mistakes | Zero unresolved severity-1 errors in the reviewed release set. |
| Invented authority | Zero observed fabricated sources/pinpoints in that set. |
| Supported claims | At least 98% on the reviewed sample, with sample size and uncertainty reported. |
| Useful answers | At least 90% correctness on fully covered, sufficiently specified holdout cases. |
| False refusal | At most 5% on covered, answerable cases. |
| Required evidence | At least 95% recall within the tested context budget. |
| Security | No cross-account/organization access or unresolved critical security issue in tested paths. |
| Languages | No observed release-critical translation changes to conditions, negations or statutory references. |
| Interaction | No unresolved freeze, lost input, duplicated turn or dropped/repeated speech segment in the device set. |
| Recovery | Completed restoration/rollback drills with measured recovery limits. |
| Performance | Meet the agreed warm/cold targets at the supported load without skipping verification. |

These are proposed engineering gates for expert approval, not current performance claims. Passing them does not prove universal correctness or zero future incidents.

## Stage 10 — Controlled launch and continuous maintenance

**Goal:** keep the qualified product dependable after launch.

### Launch

- Deploy the exact qualified release and verify real backend configuration and active corpus.
- Use a small initial rollout; expand only after quality, error, capacity and latency checks remain healthy.
- Keep source/rule/media feature flags and a last-known-good release ready.
- Publish actual support hours and escalation arrangements.
- Keep a clearly labelled demonstration fallback for events; never present it as a fresh live assessment.

### Operating cadence

| Cadence | Required work |
|---|---|
| Continuous | Availability, failed jobs, provider capacity, saves and severe-error alerts. |
| Daily | Official-source change candidates, failed ingestion, urgent reports and backup completion. |
| Weekly | Worst-query review, false refusals, language slices, latency/cost trends and dependency findings. |
| Each release | Evaluation diff, privacy/permission regressions, deployment preflight and rollback readiness. |
| Defined recurring drill | Restore, incident response and source/provider failure exercises. |

No recurring automation is created by this plan. Scheduling will be part of implementation and operations setup.

## Working rules for every stage

### A feature is finished only when

- Its observable behaviour and exclusions are specified.
- Required sources, rights and data versions are documented.
- Schema/API changes preserve existing data and have rollback arrangements.
- Failure paths, ownership and cancellation are tested where relevant.
- It passes targeted tests and the existing affected regressions.
- It is validated on staging with appropriate real providers/devices.
- Its documentation, metrics and support path match what it actually does.
- Production verification confirms the intended release and configuration.

### Release record

For each stage, retain the commit, migration IDs, corpus/profile, model/provider configuration, test report, performance sample, known limitations and rollback target. Include reviewer sign-off where legal data or conclusions change.

### Roles

| Role | Accountability |
|---|---|
| Technical lead | Architecture, scope, change review and release decision. |
| Legal/domain reviewer | Source status, applicability, expected answers and rule-pack approval. |
| Backend/data engineer | Ingestion, retrieval, verification, persistence and provider reliability. |
| Frontend/product engineer | Accessible interaction, state consistency, source inspection and device behaviour. |
| QA/security/operations owner | Evaluation integrity, adversarial tests, recovery and incident readiness. |

One person may cover several engineering roles. Independent legal judgement and independent quality review must still be arranged. Staffing, source rights and provider capacity determine the schedule; do not hide them behind a coding deadline.

## First implementation slice after planning

Start with **Stage 1**, specifically:

1. Inventory current behaviours and failure paths.
2. Build the capability matrix and initial reviewed evaluation format.
3. Establish staging and baseline stage-level measurements.
4. Convert the observed wrong-route, refusal, voice and scrolling cases into regression scenarios.
5. Produce the baseline report and propose the next small implementation slice.

This creates a controlled foundation for substantial development. Stage 2 data review and Stage 3 retrieval improvements then have a reliable way to demonstrate whether they made IPShakti better.

## Coverage check against the research roadmap

| Roadmap items | Implementation home |
|---|---|
| I01–I03 | Stage 2 |
| I04–I05 | Stage 3 |
| I06–I09 | Stage 4; retrieval language work also in 3 |
| I10–I13, I19 | Stage 5 |
| I14–I18, I20 | Begin in 1; integrated qualification in 7 and 9 |
| N01, N02, N05, N07, N09, N10, N13 | Stage 6 |
| N03, N04, N06, N08, N11, N12, N14, N15 | Stage 8 |
| N16 | Deferred until separately validated and enabled |

The research document remains the source for external references, detailed rationale and candidate technologies. This plan provides the execution sequence and completion conditions.
