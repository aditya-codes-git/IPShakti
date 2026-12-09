# Packaging follow-up repair

## Observed failure

Production's signed-in request metrics showed `dialogue_kind=legal`, followed by
`retrieval_mode=not_run`, no answer provider, and `application_status=abstained`.
This was not a Cloudflare quota failure or a retrieval similarity failure.

A synthetic real-provider reproduction rewrote the Hinglish message to
"What should I check before printing the packaging of my Ayurvedic herbal tea?"
The downstream topic router returned no topics. A further probe showed an invalid
general-mode compliance draft after the primary planner failed structured output.

## Changes

- Recognize herbal tea as a food retrieval subject.
- Carry the related, owned history's subject into retrieval when a follow-up does
  not explicitly identify another supported topic. Prior source titles can supply
  a search subject; previous generated explanations never become legal evidence.
- Keep medical/date exclusions and jurisdiction boundaries ahead of topic hints.
- Allow one invalid-schema/plan correction per planner provider. Transport and
  quota failures do not receive this format repair. Unknown history references
  still fail over immediately. Existing per-request call/deadline bounds remain.
- Keep Auto output in Latin Hindi when multiple Hindi grammatical markers are
  present, even if the planner guesses English. Explicit preferences still win.
- Accept natural Hinglish checklist imperatives without requiring a particular
  Hindi word in every item. Script, numbers, statutory references, citations and
  independent translation fidelity checks remain enforced.

## Validation

- Full backend suite: **427 passed, 29 skipped**.
- Final synthetic live-provider reproduction: `answered`, `hi-Latn`,
  `translated_checked`, `cloudflare_hybrid`, eight verified claims.
- Earlier probes exposed planner failures and English translation fallback; the
  final result is recorded in `packaging-followup-check.json`.
- The live-provider probe ran local patched code with real providers and read-only
  production retrieval. It did not impersonate a user or exercise signed-in HTTP
  against the deployed fix. Re-test the same follow-up in the live conversation.

Rollback: deploy `80f070a0d0dd5ec5af2221f82fe285125b89b800`; no schema or environment
changes are needed for this patch.
