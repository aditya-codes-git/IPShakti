# Tricky-question failure fixes

The six screenshot questions exposed failures that the initial three production smoke questions did not cover. The data release remains the same 342 passages; these changes address routing, request context and answer validation.

## Causes and changes

| Failure | Cause | Change |
| --- | --- | --- |
| “Patent or proprietary Ayurvedic medicine” withheld | The router recognized the shorter phrase without “Ayurvedic” and searched patent law alone | Recognize Ayurvedic/Siddha/Unani medicine variants; retrieve both drug definitions and patent evidence for ownership comparisons |
| Cultivated medicinal plant forms withheld | Quote copying introduced ellipses; the pinpoint parser also treated “sub-section 2 of section 7” as a standalone Section 2 | One bounded citation correction can select an exact source-span ID; parse sub-provisions separately and accept only cross-references actually present in the cited passage |
| Patent-versus-food-label question showed “Cosmetic candidate” | Previously selected product facts were reused for a general relationship question | Ignore unrelated product facts for general guidance; hypothetical automatic legal relationships do not need a product classification |
| Extra claims caused withholding | Existing safety checks reject the entire answer if any material claim lacks support | Keep those checks; use source-bound correction only for mechanical format/citation failures |

The ordinary generation path is retained. Source-span selection is used only for a correction, avoiding a broader generation-protocol change that caused development regressions.

## API usage and safeguards

- Normal provider attempt: one generation call followed by one support check.
- A format/citation failure or empty non-abstaining draft can add **one** generation correction per provider attempt.
- An explicit abstention or failed semantic support check is not retried to force an answer.
- Unknown quote IDs, quotes attributed to the wrong source, invented pinpoints and unsupported claims remain rejected.
- Groq remains primary; NVIDIA remains the provider-capacity fallback. No Gemini integration is added.
- Correction spans replace the passage text in the correction packet; the complete text is not duplicated alongside those spans.

## Verification

- `tests/test_tricky_questions.py` covers term variants, stale facts, exact source spans, bounded correction and genuine/fabricated statutory cross-references.
- `scripts/evaluate_tricky_questions.py` replays all six screenshot questions using real Cloudflare/Supabase/answer providers.
- Add `--live` to run the same checks through the public Render HTTP API.
- Development and production results are written separately to `planning/tricky-questions-development.json` and `planning/tricky-questions-production.json`.

These tests establish behaviour for the recorded examples, not a guarantee that every model response will pass support checks.

## Production rollout, 7 December 2026

- Application commit: `e3abe6c9331154d14ab2be9ad17c96a737fe6217`.
- Render deploy: `dep-dcb57om8bjmc73c8cd6g`, verified live.
- Unit/regression suite: **129 passed**.
- Updated code with real providers: **6/6 screenshot questions answered**.
- Public Render API: **5/6 answered on the initial pass**. The specification/origin question returned an empty draft despite retrieving the relevant evidence. One targeted follow-up answered it, so **6/6 answered including that follow-up**.
- All three originally withheld screenshot questions answered on the initial updated production pass.
- Production requests used Cloudflare hybrid retrieval. No data re-embedding, compute-plan change or disabling of support checks was needed.

See [the production regression report](../planning/tricky-questions-production.json). The original failed response and follow-up remain in that report; this rollout does not claim that intermittent model-output failures are eliminated.
