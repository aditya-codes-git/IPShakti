# Hinglish response matching

Auto mode now matches Romanized Hindi/Hinglish with Latin-script Hinglish replies (`hi-Latn`). Explicit language choices take precedence. Devanagari Hindi remains `hi`; Marathi remains `mr`. The answer-language picker includes Hinglish. Transcription maps this presentation mode to Hindi rather than passing an invalid language code to Whisper. TTS remains English only.

Dialogue planning, normalization, structured responses, verification replies, static failure messages and saved-turn language validation support this mode. Source quotes, exact citations, numerical references and legal support audits remain mandatory. The translation prompt uses a separate script-specific style instruction to avoid contradictory Devanagari examples.

Focused language/dialogue/context checks: 86 passed. Frontend production build passed. Real provider detection selected `hi-Latn` for the user scenario; live translation and source-support audit passed after removing conflicting script instructions. This is local provider evidence, not signed-in deployed acceptance.

Apply `database/hinglish.sql` before deploying; it only expands the allowed saved-turn language values and preserves existing rows. Equivalent migration: `supabase/migrations/20261209020000_hinglish.sql`. Staging migration applied. Production unchanged.

Deployment completed through the privately configured Render API fallback. Commit `d6ae140d5bfebac55f24b7c2dd902c52ad3a1ce4` is live on staging; deployment `dep-dccfkfnlot8c73couck0`. Protected health confirms `hi-Latn` in supported answer languages. See `hinglish-deployment.json`. Production unchanged. Signed-in answer/device acceptance remains pending.
