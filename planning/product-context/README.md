# Product clarification context regression — 10 December 2026

## Failure reproduced

The reported Gulkand question was replaced by a planner rewrite about patent/proprietary medicine when the user submitted Food / Not sure / No. `resolve_context` combined that rewrite with the questionnaire summary, omitting the original product question. A regression using that bad rewrite failed before the fix.

## Changes

- A validated clarification reply resumes its owned saved question directly. It does not ask another model to identify a subject already fixed by the parent turn.
- The generation payload retains the original question and the actual server-authored questions/answers. Latest answers supersede conflicting earlier facts. Uncertainty stays unknown.
- Routing, issue planning, retrieval and model-difficulty selection use the original subject, independently of questionnaire labels. Those labels cannot introduce an unrelated medicine topic.
- Food-product category questions also retrieve the named recipe, when the reviewed supplement is selected. Exact catalogue names/aliases receive explicit-document priority alongside the existing RRF calculation. Shared ingredients alone do not establish a match.
- A claim naming a numbered recipe must cite that recipe, not only the order announcing the list. The observed may/must and mandatory/optional reversals also receive deterministic rejection.
- `conversation_v4` and `checked_issues_v6` invalidate reuse of earlier cached answers on retry. Historical messages are not rewritten.
- No schema, authentication, browser, provider-key or frontend changes were required.

## Ten-product test

Gulkand was fixed as the reported regression. Nine more products were sampled from the 91-entry catalogue using seed **20261210**, before running the checks:

1. Gulkand
2. Chitta Modaka
3. Narikela Ksheerika
4. Mudga Modaka
5. Sevika Modaka
6. Kwathika / Kwathita
7. Parus-haka Kola Panaka
8. Madvadi Takra
9. Kharjuradi Mantha
10. Yava Ksheera

**Final result: 10/10 passed.** Each natural first turn produced clarification questions. Each submitted reply retained the original question and Food intent, produced verified claims, cited its named recipe, avoided unrelated patent/proprietary medicine definitions and did not start another question loop.

The test used real staging data, Cloudflare embeddings, PostgreSQL retrieval and live answer providers. Saved-turn rows were simulated in memory; it did not create user chats or exercise Google sign-in. Two separate real PostgreSQL rollback tests proved clarification save/reopen, original-question restoration and owner isolation. All synthetic database data was rolled back.

The earlier **8/10** and **9/10** runs are retained. They identified exact-name retrieval and recipe-citation gaps; products were not replaced to improve the score. These are contextual/citation regression checks, not independent certification of every legal interpretation or a guarantee that a live provider can never fail.

## Verification

- Full backend suite: **515 passed, 31 skipped** in the normal run.
- Selected real staging save/reopen and ownership checks: **2 passed**, rollback only.
- Existing frontend interfaces remain unchanged.
- Final ten-product evidence: [`ten-products.json`](ten-products.json).

Reproduce with `python scripts/evaluate_product_context.py`. It uses at most two concurrent cases and writes a result after every completion. Provider errors remain failures; the runner does not turn them into passes.

The original failing question was:

> I make Gulkand from rose petals and sugar and want to sell it as food. What should I check before calling it Ayurveda Aahara?

The completed answers were Food, Not sure, and No. A user can retry that failed details message after refreshing the deployed app; the original saved question remains its parent.
