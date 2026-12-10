-- Additive private research organization. Apply explicitly to staging, never at startup.
create table if not exists ipshakti.research_workspaces (
  id uuid primary key,
  user_id uuid not null references auth.users(id) on delete cascade,
  title text not null check (length(btrim(title)) between 1 and 100),
  objective text not null default '' check (length(objective) <= 2000),
  profile jsonb not null default '{}',
  pinned_at timestamptz,
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now()
);
create index if not exists research_workspaces_owner on ipshakti.research_workspaces(user_id,updated_at desc);
create table if not exists ipshakti.workspace_conversations (
  workspace_id uuid not null references ipshakti.research_workspaces(id) on delete cascade,
  conversation_id uuid primary key references ipshakti.conversations(id) on delete cascade
);
create index if not exists workspace_conversations_workspace on ipshakti.workspace_conversations(workspace_id);
create table if not exists ipshakti.research_findings (
  id uuid primary key,
  user_id uuid not null references auth.users(id) on delete cascade,
  workspace_id uuid references ipshakti.research_workspaces(id) on delete set null,
  turn_id uuid not null references ipshakti.chat_turns(id) on delete cascade,
  claim_index integer not null check (claim_index >= 0),
  snapshot jsonb not null,
  note text not null default '' check (length(note) <= 2000),
  created_at timestamptz not null default now(),
  unique(user_id,turn_id,claim_index)
);
create index if not exists research_findings_owner on ipshakti.research_findings(user_id,created_at desc);
create table if not exists ipshakti.research_tasks (
  id uuid primary key,
  workspace_id uuid not null references ipshakti.research_workspaces(id) on delete cascade,
  title text not null check (length(btrim(title)) between 1 and 500),
  done boolean not null default false,
  created_at timestamptz not null default now()
);
alter table ipshakti.research_workspaces enable row level security;
alter table ipshakti.workspace_conversations enable row level security;
alter table ipshakti.research_findings enable row level security;
alter table ipshakti.research_tasks enable row level security;
revoke all on ipshakti.research_workspaces,ipshakti.workspace_conversations,
  ipshakti.research_findings,ipshakti.research_tasks from public,anon,authenticated;
-- These tables remain outside the Data API. Every server query verifies ownership.
-- Policies add defense in depth if an authenticated read grant is introduced later.
drop policy if exists research_workspace_owner on ipshakti.research_workspaces;
create policy research_workspace_owner on ipshakti.research_workspaces for all to authenticated
  using (user_id=(select auth.uid())) with check (user_id=(select auth.uid()));
drop policy if exists research_finding_owner on ipshakti.research_findings;
create policy research_finding_owner on ipshakti.research_findings for all to authenticated
  using (user_id=(select auth.uid())) with check (user_id=(select auth.uid()));
drop policy if exists research_membership_owner on ipshakti.workspace_conversations;
create policy research_membership_owner on ipshakti.workspace_conversations for all to authenticated
  using (exists(select 1 from ipshakti.research_workspaces w join ipshakti.conversations c on c.id=conversation_id where w.id=workspace_id and w.user_id=(select auth.uid()) and c.user_id=w.user_id))
  with check (exists(select 1 from ipshakti.research_workspaces w join ipshakti.conversations c on c.id=conversation_id where w.id=workspace_id and w.user_id=(select auth.uid()) and c.user_id=w.user_id));
drop policy if exists research_task_owner on ipshakti.research_tasks;
create policy research_task_owner on ipshakti.research_tasks for all to authenticated
  using (exists(select 1 from ipshakti.research_workspaces w where w.id=workspace_id and w.user_id=(select auth.uid())))
  with check (exists(select 1 from ipshakti.research_workspaces w where w.id=workspace_id and w.user_id=(select auth.uid())));
