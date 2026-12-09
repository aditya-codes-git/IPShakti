-- Additive private storage; run explicitly, never on application startup.
create table if not exists ipshakti.conversations (
  id uuid primary key,
  user_id uuid not null references auth.users(id) on delete cascade,
  title text not null check (length(title) between 1 and 80),
  title_status text not null default 'pending' check (title_status in ('pending','ready','fallback')),
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now()
);
create index if not exists conversations_owner_recent_idx on ipshakti.conversations(user_id, updated_at desc, id);
alter table ipshakti.conversations add column if not exists pinned_at timestamptz;
create index if not exists conversations_owner_pinned_recent_idx
  on ipshakti.conversations(user_id, pinned_at desc nulls last, updated_at desc, id);
create table if not exists ipshakti.chat_turns (
  id uuid primary key,
  conversation_id uuid not null references ipshakti.conversations(id) on delete cascade,
  sequence bigint generated always as identity,
  question text not null check (length(btrim(question)) between 1 and 3000),
  jurisdiction text not null check (jurisdiction in ('India','International')),
  facts jsonb not null,
  answer jsonb,
  error text,
  seconds double precision,
  status text not null default 'queued' check (status in ('queued','generating','complete','failed')),
  attempt_id uuid,
  updated_at timestamptz not null default now()
);
create index if not exists chat_turns_conversation_order_idx on ipshakti.chat_turns(conversation_id, sequence);
alter table ipshakti.chat_turns add column if not exists language text not null default 'auto'
  check (language in ('auto','en','hi','hi-Latn','mr'));
alter table ipshakti.chat_turns add column if not exists input_type text not null default 'text'
  check (input_type in ('text','voice','label'));
alter table ipshakti.chat_turns add column if not exists input_context jsonb;
alter table ipshakti.conversations enable row level security;
alter table ipshakti.chat_turns enable row level security;
-- The non-exposed schema and revoked grants block direct client access. Owner
-- policies provide a second boundary if read access is granted in the future.
drop policy if exists conversations_owner on ipshakti.conversations;
create policy conversations_owner on ipshakti.conversations for all to authenticated
  using ((select auth.uid()) = user_id) with check ((select auth.uid()) = user_id);
drop policy if exists chat_turns_owner on ipshakti.chat_turns;
create policy chat_turns_owner on ipshakti.chat_turns for all to authenticated
  using (exists (select 1 from ipshakti.conversations c where c.id=conversation_id and c.user_id=(select auth.uid())))
  with check (exists (select 1 from ipshakti.conversations c where c.id=conversation_id and c.user_id=(select auth.uid())));
revoke all on ipshakti.conversations, ipshakti.chat_turns from public, anon, authenticated;
revoke all on sequence ipshakti.chat_turns_sequence_seq from public, anon, authenticated;
