# Dedicated Groq language account

## Configuration

Optional `GROQ_LANGUAGE_API_KEY` routes normalization, translation and translation-fidelity checks to a dedicated Groq credential. Non-English dialogue interpretation uses it too. The existing Groq answer generator, English source audits, speech, transcription, vision and fact suggestions retain `GROQ_API_KEY`. No key rotation or credential pool is introduced.

Save the second organization's key privately in `.env.staging`. A placeholder is present in both private local dotenv files and public example files. Never post the value in chat. This setting is optional: absent values preserve the previous behavior. The language account uses the existing GPT-OSS model setting. It must have access to that model.

Groq limits are organization-wide: https://console.groq.com/docs/rate-limits . Two keys belonging to the same organization do not establish separate quota. An actually distinct organization can isolate language consumption from answer/media consumption, but each organization still has its own limits. This does not guarantee availability or remove verification failures.

## Boundaries

- Different configured keys get separate request-local cooldown scopes (`groq` and `groq_language`). Identical keys deliberately share the normal scope. The app cannot prove organization separation merely by comparing key values.
- Both scopes share the same per-answer inference call/deadline safety budget. A dedicated account does not reset the 90-second or 12-call recovery bounds.
- Language HTTP usage records use `groq_language` as a non-secret label. No key or fingerprint is logged.
- An exhausted dedicated language account does not cause automatic cycling through other Groq accounts. Existing bounded NVIDIA fallback remains, with all translation/fidelity checks. Failure can retain a labelled checked English answer.
- No production environment changes, new paid resources or database migrations are required.

## Evidence and pending activation

122 focused language/account/dialogue/generation tests passed. Mock transport checks prove the dedicated credential is sent only on language requests, a main-account 429 does not suppress a dedicated language request, and a language-account 429 does not suppress the main answer request. Identical-key configuration keeps shared cooldowns.

Actual second-account model access, quotas and staging language quality remain unverified until the user saves the credential. Before activation, run a bounded model/access check and Hinglish evaluation, configure only staging's private environment, deploy the accepted branch and verify `dedicated_language_configured` in protected staging health. Do not report the account as working from unit tests alone.
