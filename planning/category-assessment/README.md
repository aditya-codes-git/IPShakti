# General assessment: local implementation

Date: 12 December 2026. Scope: improve shared product-research behavior without product-name patches. Local only; no push, deployment, migration or source activation.

## Changes

- Added `backend/assessment.py`: product-independent regulatory task detection, fact-based research topics, category evidence requirements and a bounded generation brief. Product names are not legal categories or eligibility evidence.
- Use explicit intended use to route an unfamiliar product. A cosmetic/medicine label question no longer defaults to food merely because it contains “labelling.” Explicit cross-regime questions retain their separate topics. Patent questions do not inherit unrelated product-category work.
- Read explicit statements of cosmetic, medicinal and research use, and formulation basis. Negated, hypothetical and interrogative wording does not become a confirmed fact. An unchanged book recipe remains a user report, not verified compliance with an authoritative formulation.
- Reuse the existing semantic planner to extract supported-language facts. Each suggestion needs an exact quote from the current user message, a valid field/value pair and server-side quote matching. The planner cannot import assistant assertions or invented quotes. Deterministically recognized facts retain precedence over contradictory suggestions. Provenance and explicit uncertainty are stored in the existing owned context JSON.
- Normalize non-English user input before clarification, so facts reach the server's intake gate even when the planner omits optional fact suggestions. Preserve the original visible/stored message and distinguish translated user statements from confirmed form values. This can add language processing to a non-English request; no fixed latency improvement is claimed.
- Extend clarification control: a recognized product form is not required once intended use is explicit; a no-treatment-claims cosmetic assessment does not require book-recipe intake. Once the decisive intake is complete or explicitly unknown, missing legal evidence becomes a limitation rather than arbitrary extra questions.
- Questions about missing source criteria resume the existing research instead of reopening product intake. Short Romanized packaging follow-ups retain the owned subject during planner outages; explicit new-product wording still resets it. Romanized grammatical markers are shared by normalization and script selection.
- Plan separate evidence needs for cosmetic, new/non-classical, phytopharmaceutical and nutraceutical questions. Retain ordinary medicine definitions separately where relevant. Do not substitute Ayurveda Aahara regulations for nutraceutical criteria or drug definitions for cosmetic/label requirements.
- Filter category-specific evidence by required concepts before generation and coverage accounting. Concept presence is necessary retrieval evidence, not proof of entailment or a category determination. Missing evidence remains a visible coverage gap.
- Include a structured assessment brief in the existing generation request: user facts, research path, unknowns, criteria, conditions, exclusions and the boundary against approval/eligibility conclusions. No additional model call is introduced for this brief or fact extraction.
- Increment answer policy to `checked_issues_v9`; old cached answers cannot silently bypass the revised pipeline. Existing saved chats remain readable.

Existing RRF retrieval, citation/span checks, support audits, source eligibility, account ownership, jurisdiction and legal-date guards remain enabled. No model, UI framework or memory service was replaced.

The local backend was restarted after verification. Its team-gated health response confirmed `conversation_v5` / `checked_issues_v9`, staging configuration and the selected existing corpus release. Local frontend remains at `http://127.0.0.1:5173`. No deployed service was changed.

## Tests

`tests/test_general_assessment.py` includes 93 cases. It uses reproducibly generated unfamiliar labels across different intended uses, plus source gaps, negations, category distinctions, unsupported scope, first-turn uncertainty, semantic fact provenance and unnecessary intake. These are development regressions, not an independent legal holdout.

Backend suite at the latest completed run: **701 passed, 34 skipped**, one existing AnyIO deprecation warning. Database-dependent skips are not passed checks.

`scripts/evaluate_assessment_scope.py` prepares six newly sampled scenarios outside the earlier ten-product recipe sample. It uses real providers and active staging evidence through read-only database connections. Synthetic turns stay in memory; it never reads saved user chats or writes database rows. It separates continuity/intake checks from any claim of legal accuracy.

The initial live findings are retained in `live-initial-findings.json`. They exposed extra cosmetic/nutraceutical intake and missing cross-language fact transfer. The initial Hinglish scenario also inadvertently requested English in the test helper; the evaluator now uses Auto and records the actual returned language. These failures prompted the general contract fixes rather than product-specific answers.

The [live summary](live-summary.json) links the latest completed result for each scenario: **6/6 workflow contracts passed across focused runs**. Raw reports retain their own completion flags and code fingerprints. These results span local revisions and are not a single final-release acceptance run. An abstention due to a real evidence gap can satisfy a continuity contract, but is not a successfully answered regulatory task.

The latest Hinglish run retained all supplied facts and its subject without repeated intake. Its first answer failed translation validation and retained checked English with a visible notice; the follow-up returned Hinglish. Do not describe this as fully reliable multilingual delivery. Earlier provider and connection failures remain recorded.

A slow retry was traced to a PostgreSQL pool connection-health check. The evaluator now uses read-only connections with bounded SQL/lock settings and TCP keepalive options. These are test-process settings, not changes to deployed database configuration or proof that every platform's network stalls are bounded. Connection delays still require operational review; they are not missing legal evidence.

## Official evidence prepared, not published

[source-review-packet.json](source-review-packet.json) contains three official-source packets and twelve complete review pages, including adjacent context:

1. CDSCO Drugs and Cosmetics Act PDF: category definitions, including the cosmetic definition.
2. Existing Ministry of Ayush compilation: Rule 158(B) safety/effectiveness material and its tables. This compilation is historical and must not be represented as current licensing law.
3. Existing CDSCO New Drugs and Clinical Trials consolidation: new-drug/phytopharmaceutical definition material and context.

Original hashes, URLs, local archive paths, matched concepts, page numbers, extraction boundaries and required review checks are recorded. New official Act bytes are cached under ignored `data/processed/category-sources/`. No preparation failures were recorded.

**Zero new passages were activated.** The existing knowledge publication workflow distinguishes extraction/technical checks from legal approval and activation. Its role documentation states: “Source managers can register official URLs, compare extractions and quarantine content. They cannot legally approve, activate or supersede provisions.” See [knowledge-system.md](../../docs/knowledge-system.md).

Before publication, reviewers must check exact provision boundaries, all table cells and footnotes, amendments, commencement dates, dependencies and category interpretation. These packets deliberately preserve full pages; they are not ready-to-index approved provision spans. Review freshness does not prove legal currency.

## Reproduce

```powershell
.\.venv\Scripts\python.exe -m pytest tests/test_general_assessment.py -q
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\python.exe scripts/prepare_category_evidence.py --fetch-official
.\.venv\Scripts\python.exe scripts/evaluate_assessment_scope.py --run
```

The live evaluator consumes provider quota. Default invocation without `--run` only lists synthetic cases. All work remains on the existing branch and does not modify production or deployed staging.

## Remaining boundary

This change improves how arbitrary product descriptions are handled. It does not make every category's law available, certify currentness, supply an independent legal review, or finish the broader SIH IP/ABS/international scope. The next evidence step is qualified review and controlled publication of the prepared candidates, followed by independent answer-quality evaluation on untouched scenarios.
