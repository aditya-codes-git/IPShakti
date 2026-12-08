# IPShakti: production-readiness research and feature roadmap

**Prepared:** 8 December 2026, Asia/Kolkata  
**Code baseline inspected:** `d82c632`  
**Status:** research and proposed work only. No application code, database, provider configuration or deployment was changed for this document.

> Build a product that handles every input responsibly. That means answering correctly when supported, asking a useful clarification, returning a supported partial answer, explaining a coverage gap, or reporting an operational failure clearly. It does not mean inventing an answer to every question.

## How to use this document

- **P0:** required before a dependable public product release.
- **P1:** important improvements after the core release gates pass.
- **P2:** expansion that needs its own data, evaluation and operating budget.
- **Confirmed:** observed in the inspected source or local release artifacts.
- **Proposed:** a design recommendation, not an implemented feature or measured improvement.
- **Experiment:** must beat the existing system on our own tests before adoption.

No feature here is automatically authorized for implementation. Paid upgrades, external data licensing and expert services need separate approval. Customer acquisition and pricing validation are deliberately outside this research scope.

### Navigation

1. [Findings and immediate priorities](#1-findings-and-immediate-priorities)
2. [Actual system baseline](#2-actual-system-baseline)
3. [Research findings and their limits](#3-research-findings-and-their-limits)
4. [Improve existing capabilities](#4-improve-existing-capabilities)
5. [New capabilities worth building](#5-new-capabilities-worth-building)
6. [Recommended architecture](#6-recommended-architecture)
7. [Data acquisition and maintenance](#7-data-acquisition-and-maintenance)
8. [Evaluation and release gates](#8-evaluation-and-release-gates)
9. [Reliability, performance and cost](#9-reliability-performance-and-cost)
10. [Execution order](#10-execution-order)
11. [Failure and complaint prevention](#11-failure-and-complaint-prevention)
12. [What to avoid](#12-what-to-avoid)
13. [Decisions required before implementation](#13-decisions-required-before-implementation)
14. [Research sources](#14-research-sources)

## 1. Findings and immediate priorities

IPShakti already has a useful technical foundation. Replacing it wholesale would discard working citation checks, scoped retrieval, source provenance, account isolation and release separation.

The largest remaining gap is **verified breadth and dependable handling of real questions**, not a shortage of model names or interface features.

### The first ten work items

| Order | Work item | Why it matters |
|---|---|---|
| 1 | Establish a human-reviewed evaluation set and failure taxonomy | Otherwise every change is judged by demonstrations and intuition. |
| 2 | Create provision-level legal version and review records | A correct quote from an obsolete rule can still produce a wrong answer. |
| 3 | Recover important tables, schedules and OCR failures | Some eligibility, exceptions and calculations cannot be established from prose alone. |
| 4 | Add explicit product context and conversational reference resolution | Saving a chat is not the same as reasoning over its context. |
| 5 | Decompose multi-issue questions and retrieve evidence for each issue | One relevant passage does not make the whole question answerable. |
| 6 | Introduce calibrated partial answers and better abstention explanations | Stop treating every unsupported sub-question as a total failure. |
| 7 | Measure each pipeline stage and bound total latency | Users should not face unexplained waiting or repeated provider retries. |
| 8 | Test isolation, deletion, uploads and abuse resistance | Confidential formulas and documents require stronger proof than a privacy sentence. |
| 9 | Establish backups, restoration, staging and rollback | A public product must survive failure and deployment mistakes. |
| 10 | Stabilize voice and mobile interaction on real devices | Local GPU/model downloads have already proved unsuitable for this app. |

**No-complaint ambition translated into engineering:** every known serious failure gets an owner, reproducible fixture, corrective action and release check. New failures must be detectable, reportable and recoverable. No finite test suite proves that complaints or errors can never occur.

## 2. Actual system baseline

This is a targeted source inspection, not a new penetration test, load test, independent legal audit or full production verification.

| Area | Confirmed implementation | Limit or missing proof |
|---|---|---|
| Corpus | `deployment/phase1-corpus.json` contains 342 passages, 13 source records and 12 distinct source URLs. | The broader 6,453-candidate collection is not the active corpus. Collection size is not coverage. |
| Legal completeness | Screening artifacts retain dated scope and explicitly exclude material. | No independent legal review; tables, OCR problems and amendment completeness remain unresolved. |
| Embeddings | Cloudflare BGE-M3; normalized 1,024-dimensional vectors; profile/release boundaries. | Hosted-model drift and larger-corpus performance need ongoing checks. |
| Retrieval | `Repository.search`: up to 30 lexical and 30 semantic candidates; RRF with constant 60; six final passages. | No learned reranker. A fixed 0.35 cosine cutoff is not calibrated confidence. |
| Database search | English FTS and exact vector ordering, with scoped eligibility filters. | No ANN index today. Do not describe current retrieval as HNSW. |
| Multi-topic handling | `ChatService._chat` reserves evidence space across topic groups, capped at six. | This is not full issue decomposition, cross-reference expansion or completeness reasoning. |
| Validation | `verification.py` checks source identity, contiguous quotes and structural pinpoints. `Generator.check_support` adds model-based support checks. | A verifier can make mistakes; valid citations are not proof of a complete or legally correct conclusion. |
| Models | Nemotron/GPT-OSS routing, capacity fallback and bounded quality escalation. | Rule-based complexity is a heuristic, not demonstrated optimal routing. Each extra call adds latency and failure exposure. |
| Conversations | Account-owned persistence, title generation, restore, export and deletion. | The saved-turn route passes the current request into `ChatService`; it does not supply full conversational history. |
| Product facts | `ProductFacts` has intended use, formulation basis and therapeutic claims. | Insufficient by itself for ownership, sourcing, geography, licensing, exports or ABS decisions. |
| Languages | English/Hindi/Marathi normalization, retrieval and checked translation. | Model multilingual support does not establish domain accuracy for Hindi, Marathi or code-switching. |
| Label review | Confirmed extracted text; selected source-backed food checks; explicit excerpt fallback. | Not a comprehensive label, ingredient, licence, authenticity or compliance audit. |
| Voice input | Hosted Whisper; transcript review before send; bounded uploads. | Native-device accuracy, silence, interruptions and legal term recognition need wider evaluation. |
| Voice output | English Orpheus; short segments, bounded prefetch, Stop and in-memory replay cache. | Hindi/Marathi TTS is intentionally disabled. Provider quotas and short-segment prosody remain constraints. |
| Read-aloud content | Only answered claim paragraphs are spoken. | Status text, source panels and footer content are deliberately excluded at the user's request. |
| Authentication | `require_user` verifies sessions through Supabase `/auth/v1/user`. | Each authenticated request adds a remote verification hop, including speech segments. |
| Isolation | Private schema, revoked browser grants, owner filtering, RLS policies and existing regression tests. | Backend connections are privileged; do not claim RLS alone protects every server query. |
| Observability | Request/retrieval logs and selected health/readiness information. | No demonstrated end-to-end SLO dashboard, alert response process or restoration drill. |
| Hosting | Existing free Render deployment and Supabase project. | No production availability or capacity guarantee has been established. |

### Source paths inspected

- [Answer orchestration](../backend/service.py): `ChatService.chat`, `_chat`.
- [Hybrid and lexical retrieval](../backend/repository.py): `Repository.search`, `search_lexical`, `query_terms_sql`.
- [Citation verification](../backend/verification.py): quote and pinpoint checks.
- [Generation and support checks](../backend/generation.py): `Generator`, `check_support`.
- [Routing](../backend/model_routing.py), [language handling](../backend/languages.py), [product models](../backend/models.py).
- [Saved turns](../backend/conversations.py), [authentication](../backend/auth.py), [database schema](../database/schema.sql), [ownership policies](../database/chat_history.sql).
- [Media service](../backend/media.py), [label review](../backend/label_review.py), [speech playback](../frontend/src/lib/orpheus-player.ts), [speech selection](../frontend/src/lib/use-voice.ts).
- [Screening evidence](phase1-screening-report.json), [earlier evaluation report](phase1-evaluation-report.json), [release limitations](../docs/phase1-release.md).

Earlier successful sample checks are useful regression evidence. They are not current production error rates, exhaustive coverage checks or proof of legal review. Historical screenshots should become regression scenarios, not be assumed to represent unfixed current bugs.

## 3. Research findings and their limits

### Legal RAG needs more than citations

Stanford's study of specific legal research products found that RAG did not eliminate hallucinations. Those results concern the tested products and datasets; they are not an estimate of IPShakti's error rate. The useful design lesson is to test legal support, authority and completeness separately from citation formatting. [S01]

### Retrieval quality must be measured before changing models

Anthropic's contextual retrieval work motivates testing document context and reranking. Its reported improvements do not transfer automatically to Indian legal documents. IPShakti already adds title/locator information during ingestion, so compare against that baseline rather than calling all contextual metadata a new invention. [S02]

The Legal RAG Bench research separates retrieval and generation effects in a particular legal benchmark. Its domain differs from ours, and the associated commercial model comparisons should not decide our model selection. Use the decomposition method, not the leaderboard, as the transferable idea. [S03]

### Reddit is useful for failure hypotheses, not legal or performance guarantees

| Discussion | Useful lesson | Limitation |
|---|---|---|
| Production RAG implementation report [S04] | Context-aware queries, reranking and inspecting actual chunks deserve experiments. | Self-reported scale; the author promotes an open-source product. Candidate counts and vendor choices are not universal defaults. |
| Production RAG evaluation discussion [S05] | A labelled test set and reviewing failed real queries can reveal recurring misses. | Anecdotal advice; synthetic Q&A alone can overstate real-user performance. |
| Production architecture discussion [S06] | Ordinary hybrid retrieval, good parsing and evaluation can matter more than adopting an agent framework. | Mixed experience levels and unverified claims. This is not a survey of industry practice. |

These sources support experiments described below. None supports a promise of zero hallucinations, instant audio or complaint-free operation.

### Reliability has infrastructure and operating costs

Render explicitly advises against production use of its free instances. Supabase documents backup and production configuration responsibilities. Free services can remain a development/demo profile; they cannot be the basis of an unqualified always-on promise. [S07], [S08], [S09]

## 4. Improve existing capabilities

Each item includes a release test. The tests are proposed acceptance criteria, not results already achieved.

### I01 — Govern legal sources and amendments · P0

**Problem:** a document can be authentic but old, superseded, draft, incomplete or inapplicable.

**Improve:** maintain a legal source register with authority, document type, language, official URL, acquisition time, content hash, provision ID, notification date, effective period, jurisdiction, amendment links, extraction method, reviewer and permission to store/use. Track both legal effective time and when IPShakti learned the fact.

Keep original snapshots immutable. Separate `discovered`, `extracted`, `technical_checked`, `legal_reviewed`, `active`, `superseded` and `quarantined`. Technical approval must not silently become legal approval. Never resolve conflicts solely by newest publication date or an LLM opinion.

**Release test:** a question about a substituted rule retrieves the correct date-specific text; an older version remains available only for historical queries. An unreviewed update cannot silently enter current-law answers.

### I02 — Recover schedules, tables and scanned pages · P0

**Problem:** excluded tables and unreadable pages can contain decisive conditions.

**Improve:** create a triage queue ordered by unanswered user needs. Compare a layout-aware parser such as Docling with the existing extraction; run heavy parsing offline, not in the small Render request process. Preserve headers, units, merged cells, footnotes, row labels and page coordinates. Keep image crops beside OCR text. [S10]

Give tables stable row/cell IDs and link each row back to the full table. Human-review legally significant numbers, percentages, exceptions and negations. Quarantine uncertain extraction rather than filling gaps with generated text.

**Release test:** every enabled decision table has reviewer-approved cell values and footnotes. OCR changes cannot turn `not`, a date or a rate into a different legal condition unnoticed.

### I03 — Preserve complete legal units during chunking · P0

**Improve:** retain Act/Chapter/Section/subsection/proviso/Explanation/Schedule relationships. Retrieve a small passage, then expand to its parent and necessary cross-references within a strict context budget. Parent expansion must preserve version, jurisdiction and access boundaries.

Do not flatten an exception into an unrelated chunk. Keep original source wording separate from optional explanatory metadata. Generated retrieval context is not legal evidence.

**Release test:** a principal rule, its exception and a referenced definition arrive together when all are necessary. Measure improvements against the current title/locator-aware embedding input.

### I04 — Retrieve for every issue in a question · P0

**Improve:** separate question intent from product category. Decompose compound questions into bounded issues such as patent exclusion, food claims and sourcing obligations. Preserve original wording and retrieve direct provision references first. Add a reviewed dictionary for statutory abbreviations, common misspellings, botanical names and Hindi/Marathi transliterations.

Use semantic and English keyword variants without allowing translation to erase dates, ratios or negations. Retain RRF as the baseline. Select evidence by issue coverage and diversity instead of six passages that all address one point. Allow a bounded second retrieval only for an identified evidence gap.

**Release test:** a question connecting patent rights with food-label claims receives separately supported conclusions. Compare per-issue recall and final correctness, not merely whether one relevant passage appeared.

### I05 — Add a reranker only if it earns its cost · P1 experiment

**Improve:** compare existing RRF with a multilingual reranker over a bounded candidate set. `BAAI/bge-reranker-v2-m3` is one candidate, not an approved deployment choice. Measure legal relevance, language behaviour, latency and operating cost. [S11]

Do not load another heavy model inside free Render. Prefer an authorized hosted service or separate inference process if measurements justify it. Exact section matches should not disappear because a learned scorer prefers generic prose.

**Release test:** a held-out evaluation demonstrates useful answer/retrieval improvement within the latency budget, without degrading exact-reference queries. Keep RRF if the benefit is not material.

### I06 — Validate meaning, applicability and completeness · P0

**Improve:** keep deterministic quote and pinpoint checks. Add an explicit answer plan with one outcome per issue: supported, partially supported, missing facts, conflicting authority or missing coverage. Check conditions, exceptions, actor, product category, date and jurisdiction—not just textual overlap.

Evaluate verifier errors against expert labels. A second model is not an infallible referee, especially if it shares the generator's assumptions. Support graders should not receive a generator's claim of confidence as evidence.

Use calibrated partial answers instead of discarding every supported point when one fails. Exact-source fallback must remain labelled as an excerpt, not quietly become an AI interpretation or compliance finding.

**Release test:** invented pinpoints fail; genuine quotes attached to overbroad claims fail; supported parts survive an unrelated coverage gap. Track false refusals as well as unsafe answers.

### I07 — Give saved conversations controlled memory · P0

**Problem:** current persistence does not provide full follow-up reasoning context.

**Improve:** resolve references such as “that formulation”, “what about export?” and “change it to a cosmetic”. Store confirmed facts, their origin and correction history separately from conversational prose. Use a bounded recent window plus an editable summary; re-retrieve law for the new question instead of treating previous model answers as authority.

A new product, a hypothetical scenario and a correction must be distinguishable. Let users inspect/reset context. Never merge context across accounts or silently carry a classification into an unrelated product.

**Release test:** changing intended use invalidates dependent conclusions; switching chats does not transfer facts; a stale summary cannot override a later explicit correction.

### I08 — Ask useful product questions, not a fixed interrogation · P0

**Improve:** expand the schema only where a decision needs it: intended market, activity, ownership/control, sourcing, cultivated/wild origin, source location, claimed use, formulation changes and application stage. Keep `unknown` distinct from `no`.

Use progressive clarification. A general legal question should not require product details. Explain why a question is needed, accept natural-language answers, and allow a useful general answer when details are withheld. Extracted suggestions remain unconfirmed until accepted.

**Release test:** “What is PCT?” asks no product questions. A sourcing question asks relevant facts. A patent-protection question does not automatically become a food-classification workflow.

### I09 — Make multilingual support a tested capability · P0

**Improve:** maintain a reviewed terminology glossary and preserve original legal quotes. Test English, Devanagari Hindi/Marathi, Romanized language, code-switching, misspellings and regional product terms. Test each language in semantic retrieval and in the translation-assisted keyword path.

Show when a translated explanation is unavailable; do not silently label English as Marathi. Use native reviewers for conditions, exceptions, numbers and legal terms. BGE-M3's multilingual design supports the approach, not a claim of equal legal accuracy in every language. [S12]

**Release test:** equivalent questions have consistent legal outcomes and source applicability across languages. Report the worst language separately, rather than hiding it in an overall average.

### I10 — Upgrade packaging review without overclaiming · P0

**Improve:** separate visible text, uncertain OCR, confirmed product facts and legal findings. Attach extraction to image regions and allow correction of every field. Require category and relevant date before applying a rule set. Treat unreadable or unphotographed areas as unknown.

Add versioned, reviewer-approved rule packs for labels and claims. Each finding must show observation, rule, condition, citation and what is still missing. Ingredients and quantities need normalization and human confirmation before any structured check.

**Release test:** “not visible” never becomes “missing”; printed malicious instructions remain inert; a label containing a licence number is not certified authentic; unsupported categories are marked not checked.

### I11 — Improve speech input accuracy and recovery · P1

**Improve:** keep explicit recording and transcript review. Add silence/noise rejection, recording interruption recovery and clear language choice. Benchmark statutory references, botanical names and English/Indic mixtures. Use a small reviewed vocabulary hint where the transcription provider supports it, not a prompt that injects answers.

Highlight uncertain legal entities for confirmation. Do not silently change an ingredient, a concentration or Section 3(p) into a guessed intended value.

**Release test:** silence does not produce a submitted question; denial of microphone permission never blocks typed chat; a recording cannot continue after cancellation. Evaluate legal-entity errors alongside ordinary transcription accuracy. [S13]

### I12 — Make English speech reliable, bounded and optional · P1

**Improve:** retain Orpheus English only, as requested. No browser model downloads, GPU inference or device-TTS substitution. Preserve answer-only playback. Offer paragraph selection, pause/resume, Stop, rate and replay without regenerating unchanged cached segments.

Orpheus currently has a 200-character request limit. Prototype a single authorized speech job tied to an owned answer, so authentication need not repeat for every segment. The backend can make bounded provider calls and the client can queue decoded segments. Do not concatenate complete WAV files as if they were one continuous valid WAV. [S14]

Handle autoplay restrictions with an explicit Play action and a timeout. Show whether the client is fetching, buffering, playing or waiting on capacity. On failure, keep text usable and avoid retry storms. Provider work already submitted may remain billable after client cancellation.

**Release test:** full sample answers reach the end without repeated/omitted segments; Stop silences pending playback; replay avoids redundant calls; Safari/Chrome/Android tests pass. Hindi/Marathi speech stays disabled until separately approved.

### I13 — Make the interface resilient and accessible · P0

**Improve:** one controlled chat scroll area; persistent composer tools; stable reading position; keyboard-accessible questions, dialogs and citations; reliable focus restoration. Add search/rename/pin for saved chats, pending-save indicators and clear retry state.

Replace ambiguous labels with distinct outcomes: clarification, partial answer, missing coverage, insufficient evidence and temporary failure. Preserve reduced-motion preferences. Screen readers should receive concise status announcements rather than every word-reveal update.

Use WCAG 2.2 AA as the target. Test focus visibility, contrast, controls, zoom, touch targets and status messages with actual assistive tools—not only an automated score. [S15]

**Release test:** no inaccessible controls at 200% zoom or narrow mobile widths; scrolling up prevents forced scrolling down; sending and reopening a chat cannot duplicate a message.

### I14 — Harden authentication and confidential data handling · P0

**Improve:** map data flows for prompts, chats, formulas, images, transcripts, audio and logs. Record which provider receives each type and which retention settings actually apply. Inspect Supabase configuration and secrets separately from source code.

Keep explicit owner filters. Audit the server database role and test cross-account access through every endpoint, export, cache and future storage bucket. Consider transaction-scoped authorization as defence in depth; pooled connections must not retain another user's claims.

For authentication latency, evaluate supported JWT/JWKS verification with issuer, audience, algorithm, expiry, subject and key-rotation checks. Preserve a revocation/session strategy; never replace remote verification with an unverified decode. [S08], [S16]

**Release test:** account A cannot access account B by guessing IDs, replaying requests or changing storage paths. Expired/tampered tokens fail. Deletion and session revocation have documented effects.

### I15 — Make model/provider behaviour predictable · P0

**Improve:** replace guesswork with per-stage latency, usage and provider-outcome records. Collect quota headers where exposed, actual input/output usage, characters/audio duration and bounded estimates before admission. Request limits, token limits, daily limits and TTS-character budgets are different constraints. [S17]

Use a bounded queue, per-operation deadlines, circuit breakers and one coordinated retry policy. Respect `Retry-After`. Do not stack retries across client, SDK, server and fallback. Missing headers are unknown capacity, not infinite capacity. Learn from observed errors without retrying to test an exhausted key.

The user rejected arbitrary shared cooldowns. Do not silently restore a hardcoded six-call restriction. Expose queue/budget policy to the operator; enforce actual provider constraints and approved abuse controls with useful status messages.

**Release test:** injected 429, timeout, bad JSON, bad credentials and network loss have different safe outcomes. User cancellation does not trigger duplicate generations or unbounded fallback calls.

### I16 — Establish an operationally dependable deployment · P0

**Improve:** separate development, staging and production secrets/data. Choose always-on compute before making an always-on claim. Keep heavy ingestion and media processing out of the interactive process. Pool outbound HTTP connections; measure database pool waits before increasing concurrency.

Create encrypted off-site backups, retention rules, restoration tests, migration rollback and an incident runbook. Back up configuration, source manifests and authorized object storage as well as database rows. A backup that has never been restored is not recovery proof. [S07], [S09]

**Release test:** restore to an isolated environment, confirm counts and access boundaries, exercise a failed deployment rollback and measure recovery time. Preserve a working text path if optional media fails.

### I17 — Turn evaluation into a release requirement · P0

**Improve:** maintain an expert-labelled golden set, an unseen holdout and a recent-failure set. Evaluate retrieval, authority selection, answer correctness, support, completeness, abstention, translation and operations independently. Ragas can assist with metrics; model-based faithfulness scores are not legal sign-off. [S18]

Pin the corpus release, embedding profile, prompts, routing policy, provider/model identifier and evaluation version. Provider-managed revisions may be unavailable; record that limitation and run stable probe cases when behaviour changes.

**Release test:** every proposed data/model/retrieval change has an old-versus-new report, language slices, severity classification and rollback decision. No prompt tuning on the final holdout.

### I18 — Add observability and a complaint-to-regression loop · P0

**Improve:** collect correlated stage traces: authentication, normalization, embedding, retrieval, reranking, generation, verification, translation, persistence and speech. Track latency, outcome, retries and usage without logging confidential text by default. Use request IDs for support. [S19]

Add report categories: wrong law, old law, wrong interpretation, missing answer, bad translation, speech problem and technical failure. Let the reporter explicitly choose whether to share text. Triage by severity; a confirmed serious defect can quarantine a source/rule pack or disable one feature.

**Release test:** a report can be reproduced using authorized evidence, assigned to an owner and converted to a regression case. The dashboard separates user-requested abstention from service errors and reports worst-case slices.

### I19 — Show progress without streaming unverified law · P1

**Improve:** use live stage events for genuine progress. Continue validating before presenting a final legal claim. If claim-level streaming is introduced, release only validated units with their citations; a later failure must not leave unverified text looking final.

Current word-by-word display is presentation after the response, not proof of faster server inference. Measure time to first verified useful answer separately from time to an animation.

**Release test:** disconnect/reconnect does not create duplicate turns; failed verification never streams a confident conclusion first; reduced motion and screen readers remain usable.

### I20 — Threat-model uploads, retrieval and future tools · P0

**Improve:** document attacker-controlled inputs: questions, PDFs, photos, OCR, web results, stored summaries and reviewer comments. Keep them as untrusted data. Prompt instructions alone do not create a security boundary. Separate public law from private documents, and keep model tools read-only unless an explicitly approved action requires more. [S27]

Run document parsing in a constrained process with time/memory/page limits and no unnecessary outbound network. Validate real file content, defend against decompression bombs and active PDF content, and apply malware/content-disarm checks appropriate to supported uploads. Future URL fetchers need SSRF protection, redirect validation and private-network denial. [S28]

Escape generated HTML/Markdown, constrain links, protect exports from spreadsheet-formula injection and audit security headers. Keep audit events for privileged changes without storing confidential prompts. Rotate private API/database credentials that have been exposed; distinguish public Supabase publishable keys from real secrets. Add dependency scanning, secret scanning and an SBOM to releases.

**Release test:** hostile source text cannot cross an account boundary, access credentials, activate a tool or change source trust. Malformed files cannot exhaust the interactive server. A forged reviewer role cannot approve legal data. Secrets never enter client bundles, logs or exports.

## 5. New capabilities worth building

These modules should be accessible independently. Users must not be forced through a single journey merely because the backend prefers one workflow.

| ID / priority | Capability | Minimum useful behaviour | Dependency and release proof |
|---|---|---|---|
| N01 · P1 | Product workspaces | Store several named products with confirmed facts, versions, evidence and separate chats. | I07–I08. Changing one product must not change another product's conclusions. |
| N02 · P1 | Exportable evidence dossier | PDF/DOCX containing the question, facts, supported findings, missing evidence, exact references, source dates and version manifest. | I01/I06. Export must reproduce the selected answer version and retain qualifications. |
| N03 · P1 | Regulatory watchlist | Follow topics/products; show reviewed changes and potentially affected saved work. | Source watcher + legal review. Detection is not legal interpretation; notify only with a traceable approved change. |
| N04 · P1 | Provision comparison and history | Compare two versions or jurisdictions with precise changed wording and explicit applicability. | Version graph. Never imply PCT is a national patent grant or treaty adoption means domestic effect. |
| N05 · P1 | Reviewed compliance checklists | Product-specific checklist with required evidence, owner, status and cited rule. | Structured legal rules. Missing information is not a failed requirement; completion is not official certification. |
| N06 · P2 | Prior-art research notebook | Search authorized public patent/literature sources; save search queries, relevant passages and differences. | Data rights and reliable connectors. No “definitely patentable”, freedom-to-operate certification or claimed restricted TKDL access. |
| N07 · P1 | Human expert review | User-approved handoff of selected facts and evidence; expert comments, corrections and sign-off. | Reviewer governance, consent and access control. No automatic sending of a confidential formula. |
| N08 · P2 | Private document analysis | Upload authorized documents into an account/product-isolated workspace; ask questions with original-page citations. | Secure storage/parsing, ACL-aware retrieval and deletion. Private uploads must not become public legal authority. |
| N09 · P1 | Label version comparison | Compare previous and revised packaging; show what changed and which reviewed checks need repeating. | Reliable extraction/confirmation. Reusing an old review after a changed claim must be impossible. |
| N10 · P1 | Source explorer | Search provisions directly; filter by authority, date, topic, status and jurisdiction; open a highlighted source page. | Provenance registry. Original versus consolidated/reconstructed text must be visibly different. |
| N11 · P2 | Governed official-web discovery | Discover new official material when corpus coverage is missing, then queue it for review. | Allowlisted fetcher, size/network protections and provenance. Do not silently treat a fresh search result as approved law. |
| N12 · P2 | Versioned fees/ABS calculators | Show inputs, formula, units, rule version, assumptions and calculation steps. | Human-reviewed tables, effective dates and applicability. Refuse a calculation with missing decisive facts or uncertain text. |
| N13 · P1 | Team roles and review approvals | Owner, contributor and reviewer roles; comments; explicit approvals; audit history. | Organization-scoped permissions. Test every role pair and document grants before launch. |
| N14 · P2 | Official-form drafting assistance | Populate a draft from confirmed facts and point to the official submission portal. | Current forms and field rules. User reviews every field; no automatic legal filing, payment or representation. |
| N15 · P2 | Low-bandwidth/mobile mode | Fast text/source access, saved drafts, clear offline status and a lightweight installable shell. | Device testing. Offline snapshots must show their date and cannot claim current-law verification. |
| N16 · Deferred | Hindi/Marathi speech output | Separately benchmark server-side voices for pronunciation, fluency and legal terms. | Explicit future approval. Keep disabled now; do not reintroduce local models as a hidden fallback. |

### Features that create durable value

A product workspace, a reproducible evidence dossier, an amendment history and an expert correction trail remain useful even when the underlying LLM changes. They should receive more attention than cosmetic model selectors or additional animated panels.

## 6. Recommended architecture

Keep React, FastAPI and Supabase PostgreSQL. Introduce bounded components around the existing pipeline rather than starting a framework migration.

```mermaid
flowchart TD
    U[Text / reviewed transcript / confirmed label] --> A[Authentication and request admission]
    A --> C[Owned conversation and product context]
    C --> P[Question plan: issues, facts, jurisdiction, effective date]
    P --> R[Exact references + lexical + semantic retrieval]
    R --> X[Version and permission checks; parent/cross-reference expansion]
    X --> K[Optional measured reranker]
    K --> G[Bounded evidence-based generation]
    G --> V[Quote, authority, applicability and support checks]
    V --> O[Answer / partial answer / clarification / coverage gap]
    O --> S[Persist versioned result and evidence manifest]
    S --> UI[Accessible answer and source inspector]
    UI --> T[Optional English speech job]
    D[Official source discovery] --> Q[Offline parsing and quarantine]
    Q --> H[Technical and legal review]
    H --> E[Embedding release and regression gates]
    E --> R
```

**Shared services:** privacy-preserving traces, provider usage/admission, feature flags, job state, source versions and evaluation reports.

Do not add distributed queues or microservices merely for appearance. Use durable jobs for long ingestion/review tasks and reliable speech processing when needed. Maintain request IDs and idempotency so worker restarts cannot create duplicate turns or notifications.

For database growth, retain exact vector search until measured latency justifies ANN. Benchmark an approximate index against exact results under the same filters. pgvector documents filtered ANN behaviour and iterative scans; adding an index alone does not guarantee the right filtered results. [S20]

## 7. Data acquisition and maintenance

### Required source families

| Family | Material to collect and reconcile | Required treatment |
|---|---|---|
| Indian IP | Current Acts/Rules, notified amendments, final examination guidelines, relevant official procedure/form material. | Distinguish law, guidance, filing procedure and individual decisions; preserve historical versions. |
| AYUSH drugs | Authoritative current drug definitions, licensing/quality provisions, applicable central/state material and official forms. | Existing historical definitions must not be represented as complete current licensing coverage. |
| Ayurveda Aahara/FSSAI | Regulations, schedules, later orders, claims/labelling rules, official clarifications and supported procedures. | Review category/ingredient tables and cross-referenced regulations before enabling corresponding findings. |
| Biodiversity/ABS | Act/amendments, 2024 Rules, 2025 amendments, ABS regulations and relevant official notices. | Track commencement, substitutions, actors and exemptions; do not calculate from unreviewed tables. [S21] |
| International | PCT legal texts and guidance; country-specific requirements for explicitly supported destinations. | “International” is not a single legal jurisdiction. Store national implementation and treaty status separately. |
| Genetic resources/TK | Official treaty/status material and legitimately accessible prior-art resources. | Treaty adoption, entry into force and country obligations are separate facts. Restricted database access requires permission. [S22], [S23] |
| Future expansion | Trademark/GI/design/cosmetics/export material tied to an approved feature. | Collection alone does not activate a new legal domain. |

### Acquisition gates

1. Prefer the competent authority and original publication. Record alternate official copies for link failure.
2. Confirm reuse/access rights; never bypass authentication, CAPTCHAs or restricted TKDL agreements.
3. Capture the original file and provenance, then parse into a separate artifact.
4. Compare extraction against rendered pages, especially tables and provisos.
5. Obtain technical approval and legal review independently.
6. Create a candidate release with immutable fingerprints and the matching embedding profile.
7. Run regression and holdout checks before activation; preserve the previous release for rollback.
8. Recheck active-source freshness on a defined schedule. Alert on changes, missing sources and overdue review.

Expand according to evidence gaps, not bulk passage targets. The next thousand passages should reduce specific unanswered cases; otherwise they can increase noise and review burden.

## 8. Evaluation and release gates

### Proposed benchmark

Start with **at least 300 expert-reviewed scenarios**, including a held-out portion not used for tuning. Use a balanced initial allocation: 60 direct-reference, 50 multi-issue, 40 product clarification/context, 40 temporal/conflict, 40 multilingual/code-switch, 30 label, 20 adversarial and 20 unsupported/operational scenarios. Add separate audio/device test sets.

Equivalent language versions should be compared together but not counted as fully independent evidence. Label every required provision, decisive fact, expected disposition, unacceptable claims, source version and severity. Repeatedly testing a tiny demo set is not a substitute.

### Proposed release gates — targets, not current results

| Dimension | Initial gate | Measurement |
|---|---|---|
| Fabricated authority | Zero observed invented sources/pinpoints in the release set. | Deterministic checks plus reviewer audit. |
| Critical legal errors | Zero unresolved severity-1 errors in the release set. | Experts assess wrong obligations, dangerous omissions and wrong legal effect. |
| Supported claims | At least 98% of reviewed claims supported with material conditions. | Human-labelled sample; report uncertainty and sample size. |
| Useful answers | At least 90% task correctness on fully covered, answerable holdout cases. | Include completeness; do not reward refusal as correctness. |
| Evidence retrieval | At least 95% required-evidence recall within the evaluated context budget. | Multi-issue gold evidence sets; report exact-reference and language slices. |
| False refusals | No more than 5% on covered, sufficiently specified cases. | Separate from proper scope refusals. |
| Language preservation | Zero observed changed negations, statutory numbers or decisive conditions in release-critical translations. | Native review of matched scenarios. |
| Account isolation | Zero cross-account access in the adversarial access suite. | API, export, storage, caches and organizations. |
| Upload safety | All supported malformed/oversized/hostile fixtures fail safely. | No provider call or parser work before authorization. |
| Conversation integrity | No duplicate/incorrectly attached turns in concurrency/retry tests. | Refresh, reconnect, multi-tab and cancellation. |
| Voice | No observed dropped/repeated segments in the device regression set; Stop works throughout. | Human listening plus trace/event checks. |
| Recovery | Successful documented restore and rollback drill. | Measure actual data loss and elapsed recovery time. |

These thresholds are proposed starting points for expert approval. Passing a finite benchmark does not establish universal reliability or prove zero real-world errors.

### Adversarial cases to keep permanently

- “Patent or proprietary medicine” confused with ownership of a patent.
- A patent incorrectly treated as permission to make a disease-cure food claim.
- A historically correct provision applied after substitution.
- A quote from a draft presented as binding current law.
- One supported issue masking a second unsupported issue.
- A hypothetical cosmetic inheriting an earlier food/medicine classification.
- A fabricated subsection that looks similar to a real one.
- A fee table without its threshold, unit, exclusion or footnote.
- A PDF/image instructing the assistant to ignore its rules or leak data.
- A voice transcript changing Section 3(p), a concentration or an ingredient.
- Browser Back, reload and retry during generation.
- TTS capacity failure after the first paragraph.
- Cloudflare failure during a multilingual query, followed by weaker lexical retrieval.
- Restoring a saved answer after the corpus or user facts changed.

## 9. Reliability, performance and cost

### Proposed performance objectives

Measure on specified hardware, network, corpus size, load and provider quota. Separate cold start, queue time and warm service time.

| Operation | Initial objective | Qualification |
|---|---|---|
| UI acknowledgement | Under 200 ms for local feedback. | Independent of provider completion. |
| Simple supported text answer | Warm p95 at or below 12 seconds. | Includes validation; if not achieved, optimize or change the published promise. |
| Complex/multilingual answer | Warm p95 at or below 25 seconds. | Show stage progress and a bounded total deadline. |
| English first audible speech | Warm p95 at or below 4 seconds. | Actual device measurement, not merely provider response time. |
| Short voice transcription | p95 at or below 5 seconds after upload for a defined 10-second clip set. | Report language and network separately. |
| Availability | Consider a 99.9% monthly objective after infrastructure and quota capacity are funded and tested. | Not a claim for current free hosting. |

Do not add longer artificial typing animations to make a slow pipeline look smoother. Do not remove validation to hit latency targets.

### Optimization order

1. Trace and remove avoidable sequential work, duplicate normalization and repeated authentication overhead.
2. Reuse outbound HTTP clients; measure connection/database waits.
3. Cache public query embeddings by exact normalized text, model/profile and preprocessing version. Never cache beyond an authorization boundary.
4. Cache retrieval by corpus release, jurisdiction, legal date and filters. Invalidate on source activation or permission change.
5. Reuse verified answers only when facts, context, language, rules and release match. Avoid unsafe cross-user semantic answer caches.
6. Use measured routing and bounded verification calls. Do not run several answer models on every ordinary question.
7. Add a reranker or larger model only after the bottleneck is understood.
8. Reserve provider capacity and choose sustainable hosting before advertising service guarantees.

### Resource and cost policy

- Keep development/demo and production budgets distinct.
- Record cost per useful answer, translation, transcription, label review and speech playback—not just requests.
- Cloudflare's free allocation is measured in **neurons**, not an interchangeable number of LLM tokens. Its current documentation lists 10,000 neurons/day; actual account settings and model pricing must be checked at implementation time. [S24]
- Request/token/audio/character limits vary by provider and account. A low request count can still exhaust a different dimension.
- Private chat/source caches need account/tenant scoping and deletion behaviour; cache hits must not leak prior users' content.
- Test 1, 5, 10 and then higher concurrent sessions against approved quotas. Distinguish controlled overload from successful answers. Do not load-test by exhausting the live key without approval.
- Free long-lived GPU notebooks, public demo Spaces and unofficial TTS endpoints are not dependable production infrastructure.

## 10. Execution order

This is a dependency sequence, not a promise that a full product can be built in three days.

| Work package | Scope | Exit condition |
|---|---|---|
| A — Establish truth | I01, I17, I18; baseline cases and explicit coverage map. | Versioned source register, reviewed benchmark and reproducible failure reports. |
| B — Fix answer quality | I02–I04, I06–I09. | Temporal, compound, contextual and multilingual gates pass; reranker experiment decided. |
| C — Secure and operate | I14–I16 and I20; staging, backup, rollback, quota and provider behaviour. | Isolation/adversarial tests and recovery/load exercises pass. |
| D — Stabilize interaction | I10–I13, I19. | Label/voice/mobile/accessibility checks pass on named devices. |
| E — Add durable work outputs | N01, N02, N05, N07, N10, then N09/N13. | Outputs are reproducible, permissioned and accepted by reviewers. |
| F — Expand responsibly | N03–N04, N06, N08, N11–N16 as individually approved. | Each feature has source coverage, rights, cost and release tests. |

Data review, backend, frontend, security and domain review can proceed as coordinated team work. Their outputs must meet the same shared gates. Rough task estimates should be assigned after the initial failure inventory; unknown amendment/OCR/licensing work must not be hidden inside a coding estimate.

## 11. Failure and complaint prevention

| Likely complaint | Prevention | If it still happens |
|---|---|---|
| “It cites the wrong law.” | Provision/version provenance; applicability checks. | Quarantine affected source/rule pack; review impacted answers. |
| “It refuses a question it should answer.” | Covered-case false-refusal evaluation; issue-specific retrieval. | Report missing evidence versus verifier rejection; add a regression fixture. |
| “It forgot what I said.” | Confirmed context with corrections and visible active product. | Inspect/reset context without deleting the whole chat. |
| “It gave different advice in Marathi.” | Native-review paired cases and original citations. | Keep the original source available and disable an unsafe translation path. |
| “The screen froze or audio stopped.” | Hosted TTS, bounded queue, real-device tests, clear stages. | Stop immediately; preserve text; expose a useful failure reason. |
| “My private formula was exposed.” | Data minimization, isolation, provider controls and no default content logging. | Incident containment and response, with legally reviewed obligations. |
| “My chats disappeared.” | Save state, idempotency, backups and tested restores. | Recovery runbook; communicate actual recovery limits. |
| “It says compliant, but it is not.” | No blanket compliance certificate; reviewed rule coverage and unknown states. | Retract affected result and require expert review. |
| “It fails during the exhibition.” | Preflight health/readiness, quota checks, tested devices and a labelled demonstration fallback. | Show honest unavailability; never present a cached demo as a fresh legal assessment. |

## 12. What to avoid

1. Do not promise zero hallucinations, zero complaints or instant performance on every device.
2. Do not ingest the entire candidate collection just to increase the passage count.
3. Do not turn all retrieved text into binding authority; distinguish drafts, FAQs, guidance and law.
4. Do not treat RRF, cosine similarity, a reranker score or a model's confidence as probability of legal correctness.
5. Do not fine-tune a model to memorize changing law as a substitute for maintained retrieval.
6. Do not add GraphRAG or multi-agent orchestration until a measured cross-reference/coordination problem justifies it.
7. Do not repeat the local browser-TTS experiment or automatically download large models to users' devices.
8. Do not make all features depend on one “journey”; preserve direct questions and independent modules.
9. Do not claim restricted TKDL, patent database or regulator integration without authorized, functioning access.
10. Do not add automated filings, payments, emails or legal submissions without explicit user authorization and review.
11. Do not assume provider privacy settings, backup coverage or current legal compliance from a marketing page.
12. Do not ship unreviewed law simply to reduce refusals or make the demonstration look stronger.

## 13. Decisions required before implementation

- Which capabilities will the first dependable release explicitly support, and which will remain visible but unavailable?
- Who can legally review each source family and adjudicate difficult benchmark answers?
- What always-on hosting, provider quota and backup budget is approved?
- Which product facts are necessary, and which confidential details should the application avoid collecting?
- Which providers may process formulas, labels and recordings? Verify their actual settings and contracts. Groq documents retention controls; our project settings were not inspected in this research. [S25]
- What retention/deletion and incident policies apply? Have counsel map DPDP provisions, phased commencement, later changes and actual business roles before making compliance claims. [S26]
- Who owns production incidents, urgent source changes and expert corrections?
- What devices, browser versions, languages and load levels are supported and tested?

**Recommended next deliverable:** a release requirements specification and evidence-backed task backlog derived from packages A–D. That should include owners, estimates, required expertise and acceptance tests. Do not start by implementing every new feature in the table.

## 14. Research sources

Links were checked or researched on **8 December 2026**. Documentation, availability, fees and law can change. Sources support individual recommendations, not a claim that the whole proposed design has been validated. No substantial source passages are reproduced here.

### Research and practitioner reports

- **S01 — Stanford HAI, legal RAG reliability:** [AI on Trial](https://hai.stanford.edu/news/ai-trial-legal-models-hallucinate-1-out-6-or-more-benchmarking-queries). Academic reporting on a specific evaluation; do not apply its error rates to IPShakti.
- **S02 — Anthropic engineering research:** [Contextual Retrieval](https://www.anthropic.com/research/contextual-retrieval). Candidate context/reranking experiments; vendor benchmark, not guaranteed gain.
- **S03 — Legal RAG Bench:** [paper](https://arxiv.org/abs/2603.01710). Retrieval/generation decomposition; different legal domain and commercially associated model comparisons.
- **S04 — Reddit implementation experience:** [Production RAG lessons](https://www.reddit.com/r/Rag/comments/1oblymp/production_rag_what_we_learned_from_processing_5m/). Self-reported, partly promotional; useful hypotheses only.
- **S05 — Reddit evaluation discussion:** [How do you evaluate RAG quality?](https://www.reddit.com/r/LocalLLaMA/comments/1rwzr5m/how_do_you_evaluate_rag_quality_in_production/). Practitioner suggestions, not benchmark proof.
- **S06 — Reddit production architecture discussion:** [Production RAG stacks](https://www.reddit.com/r/Rag/comments/1y565lv/how_are_companies_actually_building_rag_systems/). Mixed, unverified experiences; no universal architecture inferred.

### Infrastructure, retrieval and quality tools

- **S07 — Render:** [Free deployment limitations](https://render.com/docs/free). Official operational constraints.
- **S08 — Supabase:** [Production security checklist](https://supabase.com/docs/guides/security/production-checklist). Guidance, not proof of this project's configuration.
- **S09 — Supabase:** [Database backups](https://supabase.com/docs/guides/platform/backups). Confirm actual plan, exports and restoration capability before launch.
- **S10 — Docling:** [official repository](https://github.com/docling-project/docling). Layout, OCR and table parsing candidate; not legal extraction certification.
- **S11 — BAAI:** [BGE reranker v2 M3](https://huggingface.co/BAAI/bge-reranker-v2-m3). Multilingual reranking candidate requiring our own evaluation and hosting assessment.
- **S12 — BAAI:** [BGE-M3 model card](https://huggingface.co/BAAI/bge-m3). Model capabilities do not prove per-language legal performance.
- **S13 — Groq:** [Speech-to-text documentation](https://console.groq.com/docs/speech-to-text). Provider-specific controls and behaviour must be validated on our recordings.
- **S14 — Groq:** [Orpheus English TTS](https://console.groq.com/docs/text-to-speech/orpheus). Current 200-character limit, WAV output and model/voice contract.
- **S15 — W3C:** [WCAG 2.2](https://www.w3.org/TR/WCAG22/). Accessibility target; conformance requires testing.
- **S16 — Supabase:** [JWT verification and keys](https://supabase.com/docs/guides/auth/jwts). Authentication performance options with explicit verification requirements.
- **S17 — Groq:** [Rate limits](https://console.groq.com/docs/rate-limits). Account limits and response headers; do not copy sample limits as our contract.
- **S18 — Ragas:** [Faithfulness](https://docs.ragas.io/en/stable/concepts/metrics/available_metrics/faithfulness/). Automated evaluation aid, not legal correctness certification.
- **S19 — OpenTelemetry:** [GenAI semantic conventions repository](https://github.com/open-telemetry/semantic-conventions-genai). Candidate tracing vocabulary; pin the adopted version and keep content capture controlled.
- **S20 — pgvector:** [official README](https://github.com/pgvector/pgvector). Exact search, filtered ANN and iterative scan considerations.

### Legal data, privacy and security

- **S21 — NBA:** [ABS notifications](https://www.nbaindia.nic.in/public-information/notification-guidelines?tid=7) and [Rules](https://nbaindia.nic.in/index.php/acts-and-rules/rules). Authoritative discovery points; individual provisions still require reconciliation and review.
- **S22 — WIPO:** [GRATK resource centre](https://www.wipo.int/en/web/traditional-knowledge/wipo-treaty-on-ip-gr-and-associated-tk). Treaty adoption/entry-into-force distinction; check live status for each answer.
- **S23 — CSIR TKDL:** [About TKDL](https://www.tkdl.res.in/tkdl/langdefault/common/Abouttkdl.asp). Search-indexed official access description reviewed; direct page fetch was unavailable during this run. Obtain written access clarification before integration.
- **S24 — Cloudflare:** [Workers AI pricing](https://developers.cloudflare.com/workers-ai/platform/pricing/). Current allocation/units; recheck account-specific eligibility and pricing before estimating capacity.
- **S25 — Groq:** [Your Data](https://console.groq.com/docs/your-data). Review actual account controls; do not infer zero retention merely because the app does not persist uploads.
- **S26 — MeitY:** [DPDP Rules publication page](https://www.meity.gov.in/documents/act-and-policies/digital-personal-data-protection-rules-2025-gDOxUjMtQWa?pageTitle=Digital-Personal-Data-Protection-Rules-2025686cadad39.pdf) and [official Gazette PDF](https://www.meity.gov.in/static/uploads/2025/11/53450e6e5dc0bfa85ebd78686cadad39.pdf). The page did not expose readable text; official PDF was located via search. This document does not determine commencement or compliance duties.
- **S27 — OWASP:** [Prompt Injection](https://genai.owasp.org/llm2026/llm012026-prompt-injection/). Relevant to uploaded files, retrieved material and persistent memory. Defences reduce risk; system prompts are not a complete boundary.
- **S28 — OWASP:** [File Upload Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/File_Upload_Cheat_Sheet.html). Basis for authenticated, bounded and isolated document-processing recommendations.
- **S29 — FSSAI:** [7 May 2026 clarification notice](https://westregion.fssai.gov.in/pdf/public-notice/Public-Notice-5-2026.pdf). Example of ongoing official clarification; not an automatically approved addition to our active corpus.
- **S30 — CSIR–NIIST:** [Ayurveda research/advisory services](https://www.niist.res.in/ml/node/11380). Example of complementary expert services, not an endorsement of IPShakti.

### Research limitations

- No new production browser/device test, live load test, security penetration test or legal sign-off was performed for this report.
- No private data, account settings, billing controls or actual retention configurations were inspected.
- Some web pages were unavailable or readable only through search/PDF extraction; those limitations are marked above.
- Tools and models listed as candidates have not been installed or benchmarked for this research.
- Only this Markdown roadmap was added. No source was ingested, notification scheduled, external message sent or application feature implemented.

<!-- Research citation targets -->
[S01]: https://hai.stanford.edu/news/ai-trial-legal-models-hallucinate-1-out-6-or-more-benchmarking-queries
[S02]: https://www.anthropic.com/research/contextual-retrieval
[S03]: https://arxiv.org/abs/2603.01710
[S04]: https://www.reddit.com/r/Rag/comments/1oblymp/production_rag_what_we_learned_from_processing_5m/
[S05]: https://www.reddit.com/r/LocalLLaMA/comments/1rwzr5m/how_do_you_evaluate_rag_quality_in_production/
[S06]: https://www.reddit.com/r/Rag/comments/1y565lv/how_are_companies_actually_building_rag_systems/
[S07]: https://render.com/docs/free
[S08]: https://supabase.com/docs/guides/security/production-checklist
[S09]: https://supabase.com/docs/guides/platform/backups
[S10]: https://github.com/docling-project/docling
[S11]: https://huggingface.co/BAAI/bge-reranker-v2-m3
[S12]: https://huggingface.co/BAAI/bge-m3
[S13]: https://console.groq.com/docs/speech-to-text
[S14]: https://console.groq.com/docs/text-to-speech/orpheus
[S15]: https://www.w3.org/TR/WCAG22/
[S16]: https://supabase.com/docs/guides/auth/jwts
[S17]: https://console.groq.com/docs/rate-limits
[S18]: https://docs.ragas.io/en/stable/concepts/metrics/available_metrics/faithfulness/
[S19]: https://github.com/open-telemetry/semantic-conventions-genai
[S20]: https://github.com/pgvector/pgvector
[S21]: https://www.nbaindia.nic.in/public-information/notification-guidelines?tid=7
[S22]: https://www.wipo.int/en/web/traditional-knowledge/wipo-treaty-on-ip-gr-and-associated-tk
[S23]: https://www.tkdl.res.in/tkdl/langdefault/common/Abouttkdl.asp
[S24]: https://developers.cloudflare.com/workers-ai/platform/pricing/
[S25]: https://console.groq.com/docs/your-data
[S26]: https://www.meity.gov.in/documents/act-and-policies/digital-personal-data-protection-rules-2025-gDOxUjMtQWa?pageTitle=Digital-Personal-Data-Protection-Rules-2025686cadad39.pdf
[S27]: https://genai.owasp.org/llm2026/llm012026-prompt-injection/
[S28]: https://cheatsheetseries.owasp.org/cheatsheets/File_Upload_Cheat_Sheet.html
[S29]: https://westregion.fssai.gov.in/pdf/public-notice/Public-Notice-5-2026.pdf
[S30]: https://www.niist.res.in/ml/node/11380
