# Combined conversation reliability and Phase 5

Engineering implementation on isolated staging. Production promotion and physical-device/legal/native review gates are separate.

Live on [staging](https://ipshakti-staging.onrender.com/). [Deployment receipt](deployment-check.json) distinguishes deployed HTTP/configuration checks from local real-provider checks. Signed-in physical interaction remains pending.

### Hindi follow-up repair

The reported Hindi follow-up reached translation, but malformed provider output and validation failure caused the explicit English fallback. Translation now enforces the exact number of prose strings and permits one correction per provider for invalid JSON, incomplete output, count or claim-integrity errors. HTTP quota/auth failures and explicit safety refusals are not retried. Multilingual fidelity audits have a 1,200-token output allowance instead of the 300-token English audit allowance. Original source quotes, citations and semantic support checks remain mandatory.

Regression checks: 84 language/context/dialogue tests and 65 generation/verification recovery tests passed. [Live translation replay](translation-repair-check.json) passed Hindi and Marathi for the actual reported answer, including Groq-only checks without NVIDIA fallback. These are local provider replays, not signed-in deployed or independent native/legal review. Future provider outages can still produce the clearly labelled English fallback.

## Implemented

| Area | Result |
| --- | --- |
| Conversations | Account-owned title search, manual rename and pin/unpin. A late generated title cannot overwrite a manual rename. |
| Short replies | Database accepts non-blank 1–3 character follow-ups, matching the API. Previously `why` passed API validation but failed the database's five-character constraint. |
| Processing | Stream real understanding/retrieval/drafting/verification/translation/save stages. No draft legal text is emitted; the terminal answer is saved and checked first. Older JSON responses remain readable during mixed-version rollout. |
| Microphone | Explicit start/stop, input meter, 30-second pending-permission deadline, 60-second recording limit, cancellation and disconnected-device recovery. Late transcripts cannot overwrite another draft. |
| Transcript | Review before sending. Low-confidence/repetitive segments produce an uncertainty note; legal references and plant names are not silently corrected. |
| English speech | Remote Orpheus. One authenticated owned-answer speech-job lookup, at most two queued buffers and one in-flight synthesis request. Pause/resume, Stop, whole-answer or selected-paragraph playback. |
| Speech privacy | Short-lived random capabilities travel in a header, not URLs/logs. Audio is memory-only and bounded. No shared cross-account audio cache. Source eligibility and exact answer version are checked before job creation. |
| Playback recovery | Stop cancels pending requests and stalled decoding. Late callbacks from older playback cannot advance newer playback. Decoded replay cache clears on account changes. |
| Label extraction | Readable text links to model-proposed photo regions. Invalid locations are discarded with uncertainty notes while usable text survives. Photos remain transient. |
| Label findings | Observed wording, observation source, cited locator, photo reference and missing evidence are distinct. An unreadable area is not treated as an absent field. A printed licence is never described as verified. |
| Rule-pack honesty | Checks remain source guidance, explicitly not an independently approved compliance checklist. No automatic compliance certification. |
| Accessibility | Labelled controls, keyboard menus/dialogs, clarification focus/escape handling, responsive layouts and reduced motion. This is not a WCAG certification. |
| Source lifecycle | Cache hits and speech jobs cannot silently reuse revoked source claims merely because the release name is unchanged. |

Hindi/Marathi voice input and text remain supported; Hindi/Marathi TTS remains disabled. Hardware and native-language accuracy still need the named acceptance checks.

## Verification evidence

- `frontend/tests/voice.test.mjs` and `frontend/tests/phase5.test.mjs`: recorder/player cancellation, permission failure, late results, automatic stop, replay, decoder cancellation, Unicode streams and compatibility.
- `tests/test_conversations.py`: rollback-only staging storage, ownership, rename/pin/search, short-message persistence, stage-only streaming and cache revocation.
- `tests/test_speech_jobs.py`: once-per-job authentication, capabilities, expiry, cache bounds, paragraph selection, answer-version and source-revocation fences.
- `tests/test_phase5_media.py`: region/text validation, unreadable/missing evidence, observation/rule separation and transcript uncertainty.
- `live-conversation-check.json`: reported three-message chain with real staging Supabase, Cloudflare and answer providers through local streamed HTTP. All nine checks passed. Test auth was overridden locally; this is not signed-in deployed HTTP inference or network-flush timing proof.
- `live-media-check.json`: real Orpheus, Whisper, vision and fact-suggestion HTTP routes with synthetic fixtures. All six checks passed. Five photo regions returned. First short audio segment: **1,446 ms** in one local-server/provider sample, not physical first-audible latency or a percentile benchmark.
- [Acceptance matrix](acceptance-matrix.md): physical-device and independent legal/native gates remain pending. No browser was automated, per the user's instruction.

## Migration and rollback

Apply `database/chat_tools.sql` **before** deploying. It adds `pinned_at` and an index, and expands the question constraint to non-blank input of 1–3000 characters. Existing messages remain intact. Cached-source revalidation reuses the current transaction to avoid nested pool checkouts. Staging had zero legacy non-conforming rows and the constraint was validated.

Equivalent forward migration: `supabase/migrations/20261209010000_chat_tools.sql`. The explicit `scripts/init_database.py --chat-history --project-ref <selected-ref>` command also applies chat tools. For staging, select `.env.staging` through `IPShakti_ENV_FILE`; do not default to production `.env`.

Rollback the application without dropping the new column or restoring the five-character constraint. Older versions ignore pins and still read preserved rows. New clients accept older verified JSON answers; optional speech-job/region features require this version. No destructive down migration is supplied.

## Staging configuration

Enable `FEATURE_VOICE_INPUT`, `FEATURE_TTS`, `FEATURE_LABEL_REVIEW` and `FEATURE_FACT_SUGGESTIONS` after credentials/terms and actual media checks pass. Supplied staging credentials passed those checks. Provider credentials remain private.

Speech jobs expire after 15 minutes, with at most 32 jobs and 8 MiB of encoded server audio. Cancellation/expiry releases cached audio. Client decoded-audio cache: 8 MiB. Free-host cold starts and provider quotas can still affect latency; text remains available when an optional feature fails.

## Final engineering checks

- Full backend suite: **411 passed**, including rollback-only staging storage checks.
- Recorder/player/stream frontend suite: **16 passed**.
- Frontend production build passed.
- Real conversation stream: **9/9 checks passed**.
- Real media smoke check: **6/6 checks passed**.

These counts do not turn the pending physical-device or independent-review matrix rows into passed results.
