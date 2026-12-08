# Conversation routing

IPShakti accepts natural conversation rather than requiring a list of follow-up phrases.

| Message | Processing |
| --- | --- |
| Legal question or follow-up | Resolve the actual question, retrieve fresh official passages, generate and verify cited claims. |
| Verify an explanation | Explain how to inspect citations and show available source links after checking evidence eligibility. No new legal conclusion is invented. |
| Ordinary conversation or general knowledge | Give a conversational reply. It is not represented as a source-verified legal answer. |
| Essential ambiguity | Ask a useful question based on the message and history. Do not require irrelevant product details. |
| Planner outage | Try checked retrieval for an explicit domain question; otherwise report the processing failure without calling it a coverage problem. |

## Context and cost

- The server supplies up to six owned earlier turns to the semantic planner, with bounded user text and assistant excerpts, capped at 6,000 serialized history characters in total.
- NVIDIA normally plans the turn; Groq is the alternate and preferred planner for Hindi/Marathi input.
- Usually one planning call is added per uncached turn, with at most one alternate-provider attempt.
- Planning and legal generation share the existing request-local deadline and call bound. There is no new shared user/key rate limit.
- Previous assistant wording may identify a term. It never becomes legal authority; legal follow-ups retrieve and verify fresh evidence.
- Jurisdiction, legal-date, account and conversation boundaries still apply. New products do not inherit unrelated form values.
- `conversation_v3` / `checked_issues_v3` invalidate old refused-answer cache entries. Semantic follow-up retries do not reuse a stale refused answer.
- Both saved-chat and standalone chat HTTP routes use the semantic dispatcher. Label review keeps its dedicated confirmed-input flow.

## What this does not certify

Natural conversation does not add missing legislation to the database, prove product authenticity, or replace independent legal review. When a point cannot be established, the application explains the evidence or service limit. Words such as “guarantee”, “fees”, “eligibility” and “exemption” no longer discard an otherwise covered question before retrieval. The generator and verifier still cannot certify an individual approval/exemption or invent a fee. User-facing POC branding and the blanket “outside the checked POC coverage” refusal have been removed.

## Evidence

- `tests/test_dialogue.py`: unseen paraphrases, bounded history, provider fallback, foreign-reference rejection, general replies, verification and legal-path enforcement.
- `tests/test_issue_planning.py`: semantically resolved text cannot fall back into the old lexical reference guard.
- `planning/stage4/live-dialogue-chain.json`: the reported three-message chain passed using the saved-chat HTTP route, real isolated staging database, semantic planner, Cloudflare embeddings and answer providers. Test auth was overridden locally; all synthetic data rolled back. This is not signed-in deployed HTTP inference.
- First exploratory live run failed because both planners labelled a resolved legal subject as clarification with an empty clarification message. The valid standalone subject now enters checked retrieval rather than being rejected or asking the user to confirm their own question. The later successful report replaces that exploratory run; the failure is recorded here explicitly.
- Additional live probes resolved an unseen founder-oriented paraphrase, answered a greeting and returned `102` for `17 × 6`.

Independent legal/native review and held-out quality benchmarks remain separate release gates.

## Final verification

- Full backend suite: **392 passed**, including opt-in rollback-only staging persistence checks.
- Frontend production build passed.
- Real-provider reported conversation: **7/7 checks passed**; definition follow-up used fresh Cloudflare hybrid retrieval and verification response exposed source links.
- Planner history and extra provider attempts are bounded; request-local deadlines include planning.
- `planning/stage4/semantic-deployment-check.json`: staging reports semantic routing and context v3; updated UI text and the authentication requirement passed deployed HTTP checks. Signed-in deployed inference is a separate acceptance check.
