-- Private counters only. No prompts, API keys, or generated answers.
create table if not exists ipshakti.provider_usage (
  scope text primary key,
  state jsonb not null default '{}'::jsonb
);
alter table ipshakti.provider_usage enable row level security;
revoke all on ipshakti.provider_usage from public, anon, authenticated;
