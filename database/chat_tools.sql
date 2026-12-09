-- Expand-only Phase 5 change. Older application versions ignore pinned_at.
-- Roll back the application without dropping this column or losing pin choices.
alter table ipshakti.conversations add column if not exists pinned_at timestamptz;
create index if not exists conversations_owner_pinned_recent_idx
  on ipshakti.conversations(user_id, pinned_at desc nulls last, updated_at desc, id);
-- Align storage with the API's non-blank one-character conversational input.
alter table ipshakti.chat_turns drop constraint if exists chat_turns_question_check;
alter table ipshakti.chat_turns add constraint chat_turns_question_check
  check (length(btrim(question)) between 1 and 3000) not valid;
