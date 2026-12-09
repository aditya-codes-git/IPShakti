# Hinglish response matching

Auto mode now matches Romanized Hindi/Hinglish with Latin-script Hinglish replies (`hi-Latn`). Explicit language choices take precedence. Devanagari Hindi remains `hi`; Marathi remains `mr`. The answer-language picker includes Hinglish. Transcription maps this presentation mode to Hindi rather than passing an invalid language code to Whisper. TTS remains English only.

Dialogue planning, normalization, structured responses, verification replies, static failure messages and saved-turn language validation support this mode. Source quotes, exact citations, numerical references and legal support audits remain mandatory. The translation prompt uses a separate script-specific style instruction to avoid contradictory Devanagari examples.

Focused language/dialogue/context checks: 86 passed. Frontend production build passed. Real provider detection selected `hi-Latn` for the user scenario; live translation and source-support audit passed after removing conflicting script instructions. This is local provider evidence, not signed-in deployed acceptance.

Apply `database/hinglish.sql` before deploying; it only expands the allowed saved-turn language values and preserves existing rows. Equivalent migration: `supabase/migrations/20261209020000_hinglish.sql`. Staging migration applied. Production unchanged.

Deployment pending: Render connector and CLI are unavailable in this agent session. Push the branch, then deploy existing staging service `srv-dcbsdb3rjlhs73ciq1lg` from `codex/stage1-foundation`. Do not create a service or deploy production. Verify `/api/health` includes `hi-Latn`, then ask a new Hinglish question using Auto.
