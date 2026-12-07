# Saved chats

| Behaviour | Implementation |
|---|---|
| Immediate sidebar entry | First submitted prompt creates an optimistic entry; it says Unsaved until the server confirms. Empty drafts are not stored. |
| Automatic naming | One NVIDIA Nemotron request uses up to the first 1,000 prompt characters; at most 96 output tokens. Title generation runs in the background. |
| Title failure | Keep the first prompt as a short title. Chat saving and answers continue. |
| Restore | Click a sidebar chat; prompts, verified answers, citations, jurisdiction and product facts are restored. The selected chat ID is in `?chat=` for refresh. |
| No repeated typing animation | Restored answers display immediately. New answers keep the existing word-by-word reveal. |
| Retry / clarification | Same message ID updates the existing turn. Completed identical requests return their saved answer. A new fact selection can regenerate that turn. |
| Language | Auto/English/Hindi/Marathi is stored per turn. A changed language or failed translation can regenerate the same turn. |
| Interrupted response | Saved prompt remains. Recently running responses are polled; abandoned requests become retryable after three minutes. |
| Delete | Removes the owned conversation and all its turns after confirmation. |
| Data controls | Account settings exports owned history or clears it with typed confirmation. See [account settings](account-settings.md). |
| Across devices | The same signed-in account can load saved chats; the sidebar loads on sign-in, with pagination. No realtime cross-device subscription. |

## Storage and security

- `ipshakti.conversations`: owner ID, title, title status, timestamps.
- `ipshakti.chat_turns`: ordered user prompts, product facts, jurisdiction, full server-verified response JSON, elapsed time and retry state.
- Private schema outside the Data API; browser roles have no direct schema/table access.
- RLS is enabled on both tables with owner policies as defence in depth.
- Every backend operation checks the verified Supabase user ID. The browser cannot submit an owner ID or a fabricated saved answer.
- Response headers use `Cache-Control: private, no-store`.
- Deleting an auth account cascades to its conversations and turns. Signing out does not delete saved data.
- Chat text is stored in Supabase; the first prompt is also sent to NVIDIA for naming. No prompts or titles are written to application logs.

Saved history is a UI/persistence feature. The RAG answer pipeline still receives the current question and product facts, not the whole conversation. It does not yet resolve references such as “explain your previous answer.”

## Setup

The existing team project has the additive schema applied. For a new authorised project, first initialise the base schema, then run:

```powershell
.\.venv\Scripts\python.exe scripts/init_database.py --project-ref YOUR_PROJECT_REFERENCE --chat-history
```

The SQL is in `database/chat_history.sql`; no schema changes run at app startup. Existing `DATABASE_URL`, Supabase Auth settings and `NVIDIA_API_KEY` / `NVIDIA_MODEL` are reused. No extra hosted service is needed. Old unsaved browser chats cannot be recovered.

## Validation

- **154 tests passed** with the database checks explicitly enabled; all synthetic users/chats and temporary test grants were rolled back.
- Tests cover missing auth, owner isolation, RLS under temporarily granted reads, atomic/idempotent creation, duplicate inference prevention, saved response round-trip, clarification updates, stale attempts, title fallback and delete cascade.
- One real NVIDIA request generated a title successfully; its synthetic database data was rolled back.
- Frontend production build passed. No browser automation was used.

To run the full database checks against the explicitly configured team database:

```powershell
$env:IPShakti_TEST_DATABASE='1'
try { .\.venv\Scripts\python.exe -m pytest -q } finally { Remove-Item Env:IPShakti_TEST_DATABASE }
```

The seven database checks are skipped in ordinary runs without that opt-in. No test users or messages are committed. Production HTTP verification can prove route protection and the deployed bundle; a signed-in UI flow remains a user check.
