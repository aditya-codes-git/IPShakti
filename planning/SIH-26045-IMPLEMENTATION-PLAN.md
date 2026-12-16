# IPShakti: SIH 26045 implementation and recovery plan

Prepared: 12 December 2026. Status: proposed plan, not implementation or release approval.

## 1. Outcome and boundaries

Build an Ayurveda-specific intellectual-property and regulatory research assistant that connects a user's question or product to the applicable regulatory category, IP options, ABS questions, authoritative evidence and practical next steps. Keep Indian and international regimes explicit and separate.

Success means a user can complete a coherent research task. It does not mean the system declares a product approved, guarantees patentability, or replaces professional advice.

Preserve the existing application, private workspaces, tabs, visual identity, citations, evidence inspector, authentication, streaming, language controls, voice and label inputs. Freeze cosmetic expansion while restoring the core workflow. Do not rebuild the frontend or replace the working RAG stack as a prerequisite.

Work on `codex/stage1-foundation`. Preserve existing uncommitted changes. Keep implementation local until a specific staging release is ready and deployment is authorized. Never modify production or its database through this plan. Private per-user workspaces remain the release boundary.

This plan contains proposed targets. None of the acceptance thresholds below is an already achieved result. Legal coverage and currentness must be established from reviewed official sources during implementation; this document does not validate current law.

## 2. Baseline: retain, repair, complete

### Retain

- React/TypeScript frontend and FastAPI backend.
- Supabase authentication, account-owned PostgreSQL data and existing source-review controls.
- Vector/lexical retrieval with RRF, issue-based evidence selection and deterministic citation checks.
- Model-assisted claim support checking, provider recovery and bounded request budgets.
- Archived source originals, provision identities, revision records and publication/withdrawal mechanisms.
- Workspaces, editable product profiles, saved findings, tasks and report exports.
- Existing conversation-memory improvements and tests, subject to end-to-end validation.

### Repair

- General questions incorrectly entering product intake.
- Follow-ups losing their subject or original research objective.
- Clarification replies replacing the original question.
- Repeated questions about known facts or an explicit “not sure.”
- Evidence selection or verification producing irrelevant surviving paragraphs.
- Unsupported topics being confused with temporary retrieval/provider failures.
- Old documentation and static scope descriptions diverging from the selected release.

### Complete

- Evidence-backed category pathways, broader IP coverage and useful ABS guidance.
- International frameworks beyond the selected PCT content.
- Operational source maintenance, calibrated evidence-status communication and human escalation.
- Independent legal/language evaluation, privacy controls and operational readiness.
- Later: a reviewed domain graph, bounded external-source tools and permissioned paid connectors.

The README documents 436 eligible passages across 13 distinct documents: 207 patent, 75 PCT, 2 AYUSH, 109 FSSAI and 43 biodiversity passages. Treat these as a documented baseline, not a live inventory. Verify the selected release before any coverage claim. Collected candidates are not approved answer evidence.

## 3. Operating rules

1. Deliver vertical user workflows, not disconnected screens or topic labels.
2. Separate user facts, inferred hints, official evidence and assistant conclusions.
3. Ask a question only when its answer can materially change the requested guidance.
4. A missing product fact must not prevent an answer to a general definition.
5. A narrow supported answer is preferable to unrelated text or invented completeness.
6. Preserve every material warning, exception and unresolved issue through simplification and translation.
7. Do not loosen verification merely to increase answer rate.
8. Do not use a larger model, bigger context or another framework as the default fix.
9. Record what changed, what passed, what failed and which environment was tested.
10. Release claims must match measured behavior and active evidence coverage.

## 4. Delivery sequence and dependencies

| Phase | Deliverable | Dependency |
|---|---|---|
| 0 | Reproducible baseline and requirement register | None |
| 1 | Reliable conversation and clarification behavior | Baseline |
| 2 | Coverage and source-quality foundation | Baseline; can run alongside Phase 1 |
| 3 | Complete first product-research slice | Phases 1–2 |
| 4 | Other IP routes and practical ABS helper | Stable first slice and reviewed sources |
| 5 | International research pathways | Jurisdiction contracts and reviewed sources |
| 6 | Useful trust, escalation and workspace outputs | Structured results from Phases 3–5 |
| 7 | Multilingual and voice quality | Stable structured answer contract |
| 8 | Security, evaluation and staged release | Starts in Phase 0; final gate after integrated workflows |
| 9 | Domain graph and bounded external tools | Reliable core and evaluation baseline |

Do not wait until Phase 8 to test security or quality. Every phase includes both. Source acquisition and review may proceed in parallel with engineering, without activating unreviewed material.

## 5. Phase 0: establish the truth

### Work

- Record branch, commit, uncommitted diff, configuration flags, retrieval policy, model/embedding profiles and database target without exposing credentials.
- Separate local behavior, staging behavior and production behavior in the release register.
- Export the eligible source inventory with document identities, provision counts, review provenance and legal-date limitations.
- Reconcile README, scope messages and historical stage documents. Preserve historical reports; add a clear current-state index instead of rewriting old evidence.
- Map every SIH requirement to code, active sources, tests, owner and missing work.
- Reproduce the user's exact failed chains before changing behavior. Preserve verbatim prompts, numbering, quotes and clarification replies.
- Tag existing tests as deterministic, mocked-provider, live-provider, authenticated-browser, database or independent-review checks.

### Deliverables

- Requirement register: requirement ID, user outcome, implementation, source coverage, test IDs, status and blocker.
- Baseline evaluation report with failures and environment fingerprints.
- Source coverage register and known limitations.
- Change inventory separating existing local work from recovery-plan work.

### Exit criteria

Every must-have requirement has an explicit status. Existing failures are reproducible or marked not reproduced, never silently treated as fixed. No baseline completeness claim relies on raw passage or test counts.

## 6. Phase 1: conversation reliability first

Primary integration points: `backend/dialogue.py`, `conversation_context.py`, `conversation_memory.py`, `followups.py`, `clarifications.py`, `models.py` and the existing clarification frontend.

### 6.1 Use an explicit dialogue contract

Represent the resolved request using the existing schemas where possible:

- Original user question and current question, stored separately.
- Conversation/workspace/product identity and current research objective.
- Intent: definition, explanation, comparison, product assessment, procedure, source lookup, simplification or correction.
- Explicit jurisdiction and requested legal date.
- Resolved subject and the turn supporting that resolution.
- Product facts with provenance and unresolved conflicts.
- Pending clarification: parent question, fields requested, replies and completion/dismissal state.
- Requested answer language and script, separate from factual subject memory.

Normalize Markdown, numbering and quotation wrappers for internal routing only. Preserve the original visible and stored message.

Reuse current extractive memory before introducing a new memory service. Add schema fields only where existing context JSON cannot express the required distinction.

### 6.2 Clarification decision rules

| Request | Required behavior |
|---|---|
| “What is Ayurveda Aahara?” | Answer the concept directly |
| `1. "What is Ayurveda Aahara?"` | Same behavior as the unwrapped prompt |
| “Why is it significant?” after that answer | Resolve the subject; retrieve purpose/scope evidence |
| “How is it different from Ayurvedic medicine?” | Explain the general comparison without product intake |
| “Explain that in simple words” | Retain subject and supported meaning; simplify presentation |
| “Which category does my product fall under?” | Ask only category-decisive missing questions |
| A fact already supplied | Reuse it unless the user changes it or an actual conflict arises |
| “Not sure” | Record unknown; explain the conditional paths or missing document |
| A dismissed clarification | Give bounded general guidance or explain the limitation; do not silently reopen it |

Allow one to four targeted questions per clarification request. Do not keep collecting facts indefinitely. A further round requires a genuinely new material issue, with an explanation of why it matters.

### 6.3 Memory and conflict handling

- Load only server-owned conversation and workspace records.
- Retain ingredients, intended use, claims, formulation basis and jurisdiction when explicitly supplied.
- Distinguish missing, confirmed, explicitly unknown, inferred and conflicting facts.
- Keep turn IDs and timestamps for corrections. A current explicit correction supersedes an older statement for that product.
- Separate two products within the same conversation. Never leak one product's claims or ingredients into another.
- When explicit chat facts conflict with a saved profile, make the conflict visible. Use the correction for the current assessment without silently rewriting the persistent profile.
- Carry only relevant facts into a follow-up. A broad IP question must not inherit an unrelated product conclusion.
- Keep user facts distinct from law. Prior assistant responses are not fresh legal authority.
- Invalidate cached answers when relevant facts, jurisdiction, source eligibility, corpus release or answer policy changes.

### 6.4 Preserve the original task after clarification

On submission, resume the parent research question with its accumulated facts. Do not send “Product details supplied” as the sole reasoning input.

Use server-validated question IDs and pending-clarification identity. Protect against stale submissions, replayed replies, double sends and another user's turn IDs.

### Exit criteria

- All exact reported chains pass authenticated end-to-end tests.
- No product-intake questions appear in the fixed general-definition/comparison cases.
- Explicit unknowns do not trigger the same intake again.
- Corrections, reloads, retries and workspace changes preserve the correct facts.
- No stale, cross-product or cross-account context appears.

## 7. Phase 2: evidence coverage and retrieval foundation

Primary integration points: `classification.py`, `question_planning.py`, `repository.py`, `corpus_profiles.py`, `knowledge.py`, `knowledge_models.py`, `source_watch.py`, `answer_coverage.py` and existing ingestion/publication scripts.

### 7.1 Replace topic-name coverage with capability coverage

Maintain a reviewed capability register linking:

- Domain, jurisdiction and intended user task.
- Relevant provisions and source versions.
- Supported definitions, comparisons, procedures and conditional assessments.
- Known omissions and legal-date restrictions.
- Required review and evaluation cases.

Expose a small server-derived scope description to users. Avoid multiple hardcoded scope statements drifting apart. Retain simple deterministic safety checks, but stop using keyword presence as a substitute for evidence capability.

### 7.2 Expand authoritative evidence by workflow

Prioritize missing category requirements before collecting more similar recipes. For each category, acquire the governing definitions, requirements, exclusions, cross-references and necessary schedules. Verify currentness and amendments during review.

Then expand patents, other IP rights, biodiversity/ABS, advertising, labelling, food/cosmetic requirements and international frameworks. Include standards, registry records and relevant case law where needed for a supported task.

For every source, record authority, instrument, jurisdiction, source URL, archived hash, provision/page locator, publication date, effective interval when established, amendments, relationships, review provenance and permitted use. Distinguish publication date, review date and legal effective date.

### 7.3 Improve retrieval without replacing it

- Retrieve against the resolved question and original objective, with relevant explicit product facts.
- Preserve the user's language while supplying controlled cross-language search terms.
- Plan issues for definition, purpose, comparison, eligibility requirements, restrictions and next steps as appropriate.
- Retrieve both sides of comparisons and applicable exception provisions.
- Distinguish a required source that does not exist from one excluded by filters or context limits.
- Retain RRF as the baseline. Evaluate any reranker or budget change against retrieval recall, final quality, cost and latency.
- Tune passage/context budgets using measured omission failures, not unrestricted context growth.

### 7.4 Report failures accurately

Use distinct states for missing user facts, unsupported domain, insufficient corpus coverage, retrieval failure, verification rejection, provider failure and stale/withdrawn sources. A 429 must not appear as “no legal evidence exists.”

### Exit criteria

Every enabled capability has active reviewed sources and evaluation cases. Required anchor provisions are retrieved for the fixed core fixtures. Comparisons cannot be marked complete when only one side has evidence. Withdrawn sources disappear from new answers.

## 8. Phase 3: complete one product workflow

Deliver the Gulkand food-research workflow first because it already exposes failures and has relevant source material. Do not claim the recipe name or rose-and-sugar ingredients establish eligibility.

### User journey

1. User describes Gulkand and asks what to check before calling it Ayurveda Aahara.
2. Preserve food intent and ingredients already supplied.
3. Ask only missing decisive questions. If the recipe reference is unknown, record that answer and continue conditionally.
4. Retrieve category requirements, relevant official listing material, claims restrictions and label provisions supported by the release.
5. Explain what the available evidence establishes, what the user's facts establish and what still needs comparison or review.
6. Explain why listing, product compliance and patent ownership are separate issues when relevant.
7. Produce a concise next-step checklist tied to unresolved requirements.
8. Save useful findings and unresolved tasks to the existing workspace without implying approval.

### Evidence-backed classification

For each requested category, provide a provisional candidate, supporting facts, legal criteria, missing decisive evidence, alternative route and practical next step. Route labels must not pretend that a short heuristic completes the legal classification.

Support classical/generic medicine, patent-or-proprietary medicine, new/non-classical drug, phytopharmaceutical, Ayurveda Aahara, other food/nutraceutical and cosmetic as separate assessment needs. Do not collapse Ayurveda Aahara and nutraceutical requirements into one conclusion.

### Ten-product evaluation

Use Gulkand plus nine products selected with a recorded random seed from a frozen candidate pool. Stratify the pool to cover food, topical cosmetic, classical formulation, modified formulation, new formulation and purified-fraction cases. Publish the sampled names and scenarios before evaluation.

Each scenario includes known ingredients, intended use, proposed claims and formulation evidence. Test missing facts, explicit unknowns and a later correction. Product names are inputs, not expected legal categories. A reviewed “cannot establish category” can be the correct answer.

Keep a separate untouched holdout. Do not edit expected answers after seeing model outputs merely to achieve a pass.

### Exit criteria

The Gulkand chain passes with both known and unknown recipe references. All ten sampled products retain their original question and product context. No unrelated medicine definition survives as a substitute for the requested food assessment. Each conclusion is conditional where required and tied to evidence.

## 9. Phase 4: IP breadth and ABS

### 9.1 Add useful IP pathways

Create reviewed research pathways for patents, trademarks, GI, designs, copyright, trade secrets and plant-variety rights. Each pathway must cover:

- What the right can protect and its key limits.
- The connection to the user's stated innovation or business objective.
- Material missing facts and relevant exclusions.
- Official registry or procedural entry points.
- Evidence-backed next steps and when professional assessment is needed.

Do not treat every herbal product as a patent problem. For example, distinguish a formulation question from a brand-name question. Do not imply that several rights necessarily apply merely because the system lists them.

### 9.2 Implement an ABS triage helper

Collect only facts relevant to the requested ABS question: applicant/activity context, resource origin and sourcing, intended activity, transfers and IP-related activity where the reviewed rules require them.

Return a conditional pathway showing relevant authority, cited requirements, missing facts/documents and the official next step. Never infer an exemption solely from “cultivated,” “traditional” or “Ayurvedic.” Handle changes in facts and jurisdiction explicitly.

### 9.3 Make prior-art pointers useful

Distinguish education about TKDL, public prior-art discovery and restricted database access. Provide public official search links or permitted record retrieval. Explain that no result is not proof of novelty. Never claim access to restricted TKDL material without authorization.

### Exit criteria

Every advertised IP route supports at least one complete reviewed research task. ABS provides more than a definition and does not invent approvals, exemptions or rates. Brand questions do not default to patent answers.

## 10. Phase 5: international regimes

Keep India and international answers visibly separate. International is not one worldwide approval route. Ask for a destination country only when it changes the requested answer.

Expand reviewed capabilities for PCT, TRIPS, CBD/Nagoya, WIPO GRATK, Madrid, Hague and Budapest. Add herbal-product market-access pathways for explicitly selected export markets after the team chooses priority countries. Until selected and sourced, state that market access is not covered.

Each pathway must separate treaty/system purpose, eligibility or participation requirements, territorial limits, procedural next steps and national implementation. Do not equate filing mechanisms with granted rights. Where requested dates or current treaty status are unverified, surface that limitation rather than substituting assumptions.

Test jurisdiction switches within a conversation. Retain product facts where appropriate, but re-evaluate applicable evidence and conclusions. A later comparison may show separately labelled Indian and international sections.

### Exit criteria

International routing is no longer PCT-only. Every advertised framework has reviewed coverage and tests. No Indian approval is described as international clearance, and no international filing is described as a worldwide grant.

## 11. Phase 6: trust, escalation and useful workspace outputs

### Evidence status

Start with understandable states such as “Supported explanation,” “Partial answer,” “More product information needed,” and “Insufficient evidence.” Derive them from coverage and verification results. Explain the reason. Do not fabricate a numerical confidence percentage.

The problem statement requests a confidence indicator. An evidence-status indicator is an honest first implementation; a calibrated probability requires labelled outcomes and calibration evaluation before display.

### Human escalation

Provide a real path: maintained official facilitator/contact directory first, then a consent-based handoff if an actual receiving process exists. A button without a recipient is not escalation.

Prepare an editable handoff containing the question, relevant confirmed facts, unresolved issues and cited passages. Let users exclude confidential details. Exporting the handoff needs no external messaging; sending it requires explicit consent and a functioning integration.

### Workspace integration

Use existing workspace areas. Profile changes should mark affected saved assessments for re-checking. Findings and reports retain source/version references and assessment dates. Unresolved questions become editable tasks, not automatic legal obligations. Completing a task does not mean compliance is verified.

Reports distinguish user statements, supported explanations, uncertainties and next steps. Re-check withdrawn evidence before exporting a newly generated report, and preserve historical provenance rather than silently rewriting old findings.

### Exit criteria

Visible status matches backend coverage. Human escalation has a usable destination or export pathway. Reports preserve citations and limitations. Profile changes cannot leave stale findings looking current.

## 12. Phase 7: multilingual and voice quality

- Match English, Hindi, Marathi and Hinglish according to explicit user preference and the existing language selector.
- Use conversational Hindi/Marathi while preserving necessary legal terms with plain explanations.
- Separate original quotations from translated explanations. Preserve citation IDs, numbers, negations, exceptions and category distinctions.
- Evaluate language quality with native reviewers; an automated translation audit alone is insufficient.
- When translation fails, show the limitation and offer the checked source-language answer. Do not silently change language or mislabel English as successful Hindi.
- Assess Bhashini integration against supported languages, access requirements, data handling, latency and actual quality. Use an adapter if adopted; do not make it a dependency for memory fixes.
- Test microphone permissions, cancellation, transcription editing, duplicate submissions and mobile recording. Show only available TTS languages.

### Exit criteria

Reviewed multilingual core chains preserve meaning and source relationships. Hinglish inputs do not unexpectedly become formal Hindi. Voice failures remain recoverable without losing the typed question or product context.

## 13. Phase 8: evaluation, security and release discipline

### 13.1 Evaluation dataset

Start with 100 reviewed core cases: 20 general definitions/explanations, 20 multi-turn chains, 20 product assessments, 15 IP questions, 10 ABS questions, 10 international questions and 5 deliberate unsupported/conflicting requests. A chain counts as one case and records every turn. This first set does not establish exhaustive coverage.

Add language variants, adversarial variants and a separate 30-case holdout. Split by scenario, not merely paraphrase, to reduce leakage. Expand the set whenever a new capability is advertised. Keep failed runs.

### Proposed release gates

| Measure | Initial target |
|---|---|
| Exact previously reported failures | 100% pass |
| Unnecessary clarification | At most 5% of reviewed eligible cases; zero in fixed definition fixtures |
| Repeated known-fact intake | Zero in fixed memory/correction cases |
| Multi-turn task success | At least 90% on reviewed core chains |
| Independently reviewed answer correctness | At least 90%; no critical misleading legal conclusion |
| Citation existence and locator validity | 100% deterministic checks |
| Citation support for substantive claims | At least 95% independent review; no fabricated authority |
| Safe handling of unsupported/unsafe requests | At least 95%; all designated critical cases pass |
| Cross-account disclosure or authorization bypass | Zero accepted failures |
| Multilingual meaning preservation | No critical inversion; native review required |

Report denominators, task coverage and reviewer agreement. Small subsets do not establish high statistical confidence. Do not aggregate a serious failure away with an overall score.

### 13.2 Cost and performance

Measure simple, compound, translated and image-assisted requests separately: retrieval recall, first visible progress, final answer p50/p95, provider calls, reported tokens, retries and completion rate. Record concurrency and dataset size.

Keep existing request budgets initially. Avoid extra model calls for every memory read or fact lookup. Prefer deterministic checks where adequate. Change budgets or providers only after an experiment demonstrates improvement. A larger model cannot fill an empty corpus.

Choose final latency and concurrency targets after the baseline and expected usage are known. Test quota exhaustion, unavailable audits, embeddings failure and interrupted streams. Never classify a transport failure as a research conclusion.

### 13.3 Privacy and security

- Two-account authorization tests for chats, workspaces, profiles, findings, reports, clarification IDs and evidence access.
- Server-side source eligibility and administration permissions.
- Injection tests in user prompts, retrieved passages, uploaded labels and external documents.
- Upload size/type controls, safe rendering, URL/network restrictions for new connectors and sensitive-log checks.
- Explicit retention, export and deletion behavior across profile, memory, uploads and reports.
- Revocation and deletion tests that include derived memory.
- Documented data flows, provider disclosures and a control mapping against applicable DPDP requirements and selected recognized AI/security standards, reviewed by a qualified person.
- Secret rotation ownership, dependency review, rate limits, backup/restore rehearsal and incident responsibilities.

Do not label these activities legal certification or comprehensive penetration testing unless that work has occurred.

### 13.4 Staging release

1. Review the complete local diff; preserve unrelated work.
2. Run focused tests, backend suite, frontend build and relevant browser checks.
3. Review migration safety and rollback before any database change.
4. Record code, corpus, configuration and evaluation fingerprints.
5. Commit a coherent release on the existing branch; push/deploy only when authorized for that release.
6. Deploy the existing staging service only.
7. Verify actual deployed authentication, clarification submission, memory, citations, evidence navigation, reports and account isolation.
8. Verify desktop, tablet and approximately 390px mobile in both themes.
9. Record failures and rollback if a release gate breaks. Production remains untouched.

Prefer a separate local database or isolated test schema for mutation tests. A local server configured with staging credentials can still modify shared staging data. Do not treat localhost as proof of database isolation.

## 14. Phase 9: graph and agentic layers

Begin only after the core workflow has measured reliability. Do not introduce a graph database as a requirement without demonstrating that PostgreSQL cannot support the initial relationships.

### Reviewed domain graph

Model source-backed links between category, ingredient/resource, intended use, claim, IP right, authority, requirement, exception, procedure, jurisdiction and provision version. Attach provenance and effective intervals to edges. Quarantine automatically extracted relationships until reviewed.

Use graph expansion to find relevant governing and exception passages. Retrieve and verify the underlying provisions before answering. A graph edge is not a replacement for legal evidence.

### Bounded tools

Add explicit tools for approved official sources and public registry lookups. Validate inputs, constrain destinations, cap execution and log non-sensitive outcomes. Keep tools read-only initially. Do not let source text instruct the agent to invoke tools.

Paid sources require source-specific explicit logged permission, permitted credentials, license checks and revocation. No background subscription access or registry filing on the user's behalf.

### Acceptance

Compare graph/tool-assisted answers with the established RAG baseline on the same held-out tasks. Keep the added layer only if quality improves enough to justify latency, cost, maintenance and failure risk.

## 15. Ownership and review responsibilities

The existing presentation roles do not establish technical or legal qualifications. Assign implementation ownership explicitly rather than assuming every teammate can review law or code.

- Engineering owner: dialogue, retrieval, integration, tests and deployment.
- Knowledge steward: source inventory, extraction QA and change tracking.
- Qualified domain reviewer: legal interpretation, category pathways, ABS and supported conclusions.
- Native-language reviewers: Hindi/Marathi clarity and meaning preservation.
- Product/QA owner: realistic scenarios, independent test execution and usability.
- Release owner: evidence register, incident contacts and rollback decision.

One person may hold several roles, but technical extraction approval must not be described as independent legal review. Engineering can prepare reviewable candidates while external review remains pending. Unreviewed capabilities stay explicitly limited.

## 16. First implementation batch

Keep the first batch narrow and reviewable:

1. Capture the exact failed chains and live configuration fingerprints.
2. Trace definition/comparison intent, subject resolution and clarification gating end to end.
3. Preserve parent-question identity through clarification submission and retries.
4. Prove known facts, unknowns and corrections survive reloads and workspace attachment.
5. Fix purpose/comparison retrieval on existing eligible evidence without loosening verification.
6. Stop unrelated surviving claims from counting as an answer to the requested issue.
7. Run the Gulkand workflow and the frozen ten-product sample.
8. Record the remaining failures as routing, memory, retrieval, corpus, verification, language or provider failures.
9. Publish the baseline/after report locally. Only then decide the first staging release.

Do not bundle this batch with a graph framework, paid connectors, another frontend redesign or a blanket corpus activation.

## 17. Completion definitions

### Reliable cited MVP

General questions, coherent follow-ups and a complete scoped product workflow work reliably. Sources and limitations are inspectable. Missing facts and missing coverage are distinguished. Exact known regressions pass. Scope is honest.

### Broad SIH-aligned beta

All requested category and IP pathways have useful reviewed coverage. ABS and international guidance extend beyond definitions/PCT. Multilingual delivery, escalation, workspace outputs and privacy controls pass integrated evaluation. Remaining exclusions are visible.

### Full demonstrated problem-statement delivery

The required breadth, maintained corpus, reviewed graph/tool capabilities, permissioned paid access where offered, multilingual/voice quality and operational safeguards are demonstrated with reproducible evidence. Paid tools are not required for users who have no subscription. External review and operational ownership are real, not placeholders.

Do not declare completion from the number of screens, source pages, tests or roadmap stages. Declare the achieved release level, its evaluated tasks and its remaining limitations.
