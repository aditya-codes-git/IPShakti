# Local conversation-memory changes

Status: local only. No commit, push, deployment, database migration or dependency change.

## Behavior

- Store bounded extractive memory in the existing server-owned answer context JSON.
- Retain the active subject, latest product facts, corrections and clarification answers, including explicit uncertainty.
- Restore facts before the product-question gate runs. Empty facts from a generic explanation do not erase product facts.
- Resolve ordinary explanatory follow-ups without asking users to confirm an already clear subject.
- Recover older saved clarification replies without rewriting stored conversations.
- Pass compact state and older subject hints to the existing semantic planner.
- Keep current retrieval intent separate from retained product context. Previous assistant answers never become legal evidence.
- Include question relevance in the existing source-support audit without adding another model call.
- Restrict general significance and simple-explanation evidence to the relevant scope provisions.
- Preserve date, jurisdiction, label and product boundaries. Genuine missing facts can still trigger questions.

## Verification

- Full backend suite after the pasted-definition regression fixes: 577 passed, 34 skipped. Skipped tests retain their existing environment prerequisites.
- Regression cases include Gulkand plus nine recipe products, the reported significance question, English/Hinglish follow-ups, explicit unknowns, corrections, stale references, reload/default facts, 22 successive turns, legacy replies, ambiguity and context boundaries.
- Five real-provider public-source cases passed: definition, significance, Hinglish explanation, Gulkand details and its label follow-up. See `live-results.json` for outputs, timings and checks.
- Live evaluation used 15 committed public FSSAI passages with local lexical retrieval and synthetic in-memory conversations. No database was opened and no private conversations were sent.
- Live checks establish an engineering and relevance result for those examples. They are not independent legal review, a deployed hybrid-retrieval benchmark or a guarantee for arbitrary questions.
- Local backend restarted and reported `conversation_v5` / `checked_issues_v7`. Frontend returned HTTP 200 at port 5173.

## Reported four-turn regression

The initial live fixture did not reproduce production candidate selection. A strict purpose-evidence filter could discard all six candidates when Regulation 2 was absent, causing a false empty-evidence outcome. Scope search now explicitly requests Regulation 2, prioritizes it when present and retains other retrieved evidence with a missing-anchor limitation when absent.

General food-versus-medicine comparisons bypass product intake. A request to simplify the latest explanation retains the latest comparison even if the planner points to the earlier definition.

The actual staging lexical query returned six candidates; one scope passage was selected with no missing anchor. No staging passages were sent to model providers during this retrieval check. The exact four-turn user sequence separately passed real-provider tests using only committed public FSSAI/AYUSH text and synthetic in-memory history. Both comparison and simplification were checked for retrieval and explanation of both frameworks. See `reported-chain.json`. This is not an authenticated deployed-chat or hybrid-index benchmark.

## Limits

Pasted formatting regression: the input `1. “What is Ayurveda Aahara?”` bypassed an anchored definition guard. The reasoning layer now strips only presentation wrappers while preserving the verbatim stored question. Explicit named definitions go directly to checked retrieval without a dialogue-planner call. Numbered, quoted, Markdown, bullet and full-width-digit variants have regression coverage. The exact numbered/quoted four-turn sequence passed public-source real-provider tests; see `numbered-chain.json`.

The compact memory preserves active-topic continuity beyond the raw history window. It does not make every abandoned topic permanently searchable. Older subject hints cover the existing 16-turn server window. Ambiguous references and missing source coverage remain explicit rather than guessed.

Memory does not add source documents or extend legal coverage. Provider failures, translation failures and evidence rejection still use the existing bounded fallback behavior.
