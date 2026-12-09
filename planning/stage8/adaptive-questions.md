# Adaptive clarification

## User experience

- A panel slides above the composer; it is not a modal popup.
- The planner selects 1–4 questions from the current prompt and compatible saved history.
- One question is displayed at a time, with relevant choices, free text and “Not sure”.
- Back/Next preserves answers. Dismissing and reopening preserves the current draft in memory.
- Questions, navigation and uncertainty controls support English, Hindi, Hinglish and Marathi.
- Final submission creates a new **Product details supplied** message. It does not repeat the original prompt.
- Saved replies survive reload and retry. Drafts not yet submitted are not stored across page reloads.

## Trigger and boundaries

### Product-context guard repair

A production trace exposed a missing failure-path test: both planner outputs failed validation,
then the standalone retrieval fallback answered the user's product-category request with general
medicine definitions. The first live-provider success did not prove reliable triggering.

`backend/clarifications.py::product_questions` now independently checks individual product-category
requests for missing description, intended use, proposed claims and formulation information.
Valid model-tailored questions remain preferred. Invalid-planner fallbacks and incorrect successful
legal plans must ask the missing details instead of bypassing this guard. The safe fallback uses
field-specific questions in English, Hindi, Hinglish or Marathi. Existing supplied details are retained;
general definitions and legal-regime relationship questions do not enter this product gate.
Verified submitted clarification batches still proceed to conditional retrieval without another round.

Regression tests force planner parse failures, timeouts and a wrong successful legal plan, and assert
that source/answer generation is not called before the questions are returned. The cache answer version
is `checked_issues_v5` so earlier incorrect results are not reused by a retried request.

Repair commit `dfeda514fff5278bf3f0dc18b428f613656c6fbb` is live on production and staging.
The full backend suite passed 446 tests (30 opt-in skips); the subsequently added HTTP failure-path
case also passed in the focused 19-case adaptive suite. It posts the exact product question through
the real chat endpoint with mocked authentication and a deliberately invalid planner, and receives
four questions without embedding or generation calls. This is local API fault injection, not a
signed-in production browser test. Production health confirms `clarification_gate=product_context_v1`
and `answer_version=checked_issues_v5`. Receipt: `adaptive-gate-deployment.json`.

The semantic conversation planner asks for missing facts that change an answer, such as a product's form,
intended use, claims or formulation basis. It receives the selected jurisdiction, confirmed facts and bounded
owned history. It must not ask users to choose the legal category they are asking the app to determine.
Known facts should not be requested again. Ordinary definitions do not need a product questionnaire;
an explicit definition guard also prevents observed model over-questioning.

The whole question batch is planned before display. Back/Next does not make an API call. The batch is
not regenerated after each individual selection. Once all answers are submitted, uncertainty is retained
and the normal retrieval/verification pipeline runs; it does not start another product-question round.
Missing source coverage remains an evidence limitation, not a reason to keep asking for product details.

The dedicated Groq 20B credential handles structured conversation plans when available. NVIDIA remains
the planner fallback. Answer generation still uses the existing difficulty-based Nemotron/GPT-OSS routing.
Existing request-level call/deadline bounds and provider-refusal rules remain enforced.

## Backend

- `backend/models.py`: bounded question/reply DTOs; at most four questions/answers; unique IDs and choices;
  250-character typed answers. Question text is bounded to keep replies inside existing saved-turn limits.
- `backend/dialogue.py`: tailored planning, definition bypass, one clarification round and checked-answer dispatch.
  Semantic legal mode skips the old three-field form; standalone legacy/internal adapters remain compatible.
- `backend/clarifications.py`: resolves replies only against compatible, owned prior turns. Server question labels
  replace client display text. Missing, foreign or stale plans fail safely. Answers remain user statements.
- `backend/conversations.py`: saves reply metadata in existing private `input_context` JSON and unpacks it on read.
  No SQL migration, new public table or copying of private chats is needed. Existing label JSON stays unchanged.
- `backend/service.py`: uncertainty may produce conditional/partial guidance; classification never grants approval.

All legal explanations still retrieve eligible official evidence and pass citation/support checks. User details,
question choices and old assistant explanations never become official legal evidence.

## Frontend

`adaptive-questions.tsx` handles progress, native radio keyboard navigation, typed answers and Back/Next.
`clarification-panel.tsx` retains the existing inline motion, reduced-motion behaviour, dismissal and focus restoration.
`App.tsx` submits structured replies with the owned parent turn ID. `lib/clarifications.ts` validates the display summary.

## Validation

- Release commit: `9baebf09014bc3b8669efb5bc7f391d4c27f956d`, live on production and staging.
- Backend: **442 passed, 30 skipped**. Separate opt-in rollback-only staging persistence/isolation run:
  **25 passed**. These are overlapping suites, not additive counts of unique tests.
- Frontend build passed. Seven question/markup checks and existing voice/chat regressions passed.
- Final real-provider flow asked three selectable questions, then produced a verified hybrid-retrieval
  answer without a second question round.
- Production health advertises `clarification=adaptive_v1`; the updated frontend bundle, 342-passage
  manifest and anonymous history rejection were checked. Receipt: `adaptive-deployment.json`.

- Backend regression suite, private staging rollback-only persistence/isolation checks, frontend question tests,
  existing voice/chat tests and production build were run. Exact results accompany the release receipt.
- `adaptive-trigger-check.json`: real-provider vague product prompt produces tailored selectable questions;
  a general definition skips them.
- `adaptive-live-check.json`: synthetic product conversation completed clarification and returned a checked
  Cloudflare-hybrid answer without another question round. This exercised local code and real staging providers/DB,
  not a signed-in browser session on Render.
- No browser was used. Rendered markup tests cover one-question display, choices, typing, uncertainty,
  draft restoration and escaping; visual/device interaction acceptance remains a separate manual check.

## Rollback

Previous application commit: `65f56fe87fd5d343e32395f14be17acdd3c528b2`. No schema rollback is needed.
Keep all saved data. The older application does not understand structured reply metadata when retrying
new reply turns; their text and saved answers remain available, and the question can be asked again manually.

## Test prompt

“Which regulatory category does my Ayurvedic product fall under, and can I sell it as a medicine?”

Expect tailored questions. Supply the product details or choose “Not sure”, then check the cited answer.
“What does Ayurveda Aahara mean?” should answer directly without a product questionnaire.
