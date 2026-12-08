-- Additive Stage 2 registry. Existing source/chunk IDs, vectors and chats survive.
create table if not exists ipshakti.knowledge_documents (
  id text primary key, title text not null, authority text not null,
  document_type text not null, jurisdiction text not null check(jurisdiction in ('India','International')),
  language text not null default 'en', topic text not null,
  canonical_url text not null check(canonical_url like 'https://%')
);
create table if not exists ipshakti.knowledge_snapshots (
  id text primary key, document_id text not null references ipshakti.knowledge_documents(id),
  source_id text unique references ipshakti.sources(id), official_url text not null,
  declared_hash text not null, hash_kind text not null check(hash_kind in ('raw_document','legacy_source_record')),
  body bytea, body_sha256 text, media_type text,
  acquired_at timestamptz not null default now(), notification_date date,
  origin text not null default 'public_official' check(origin='public_official'),
  state text not null check(state in ('discovered','extracted','technical_checked','quarantined')),
  metadata jsonb not null default '{}',
  check(body is null or (octet_length(body)<=20971520 and length(body_sha256)=64))
);
create table if not exists ipshakti.knowledge_provisions (
  id text primary key, document_id text not null references ipshakti.knowledge_documents(id),
  locator text not null, unique(document_id,locator)
);
create table if not exists ipshakti.knowledge_versions (
  id text primary key, provision_id text not null references ipshakti.knowledge_provisions(id),
  snapshot_id text not null references ipshakti.knowledge_snapshots(id),
  chunk_id text unique references ipshakti.chunks(id), legacy_release text,
  original_text text not null, text_sha256 text not null,
  page_start integer, page_end integer, extraction_method text not null,
  state text not null check(state in ('extracted','technical_checked','legal_reviewed','active','superseded','quarantined')),
  effective_from date, effective_until date, dates_verified boolean not null default false,
  reviewed_by uuid, reviewed_at timestamptz, table_based boolean not null default false,
  revision integer not null default 0,
  check(effective_until is null or (effective_from is not null and effective_until>effective_from)),
  check(not dates_verified or (effective_from is not null and reviewed_by is not null and reviewed_at is not null)),
  check(page_start is null or (page_start>0 and page_end>=page_start))
);
create index if not exists knowledge_versions_snapshot_idx on ipshakti.knowledge_versions(snapshot_id);
create index if not exists knowledge_versions_scope_idx on ipshakti.knowledge_versions(chunk_id,state,effective_from,effective_until);
create table if not exists ipshakti.knowledge_links (
  id text primary key, from_version text not null references ipshakti.knowledge_versions(id),
  target_provision text references ipshakti.knowledge_provisions(id), target_locator text not null,
  kind text not null check(kind in ('parent','subsection','proviso','explanation','cross_reference','continuation','amends','supersedes')),
  source_text text not null, reviewed boolean not null default false
);
create table if not exists ipshakti.knowledge_tables (
  id text primary key, snapshot_id text not null references ipshakti.knowledge_snapshots(id),
  version_id text references ipshakti.knowledge_versions(id), page integer not null check(page>0),
  payload jsonb not null, payload_sha256 text not null,
  state text not null default 'extracted' check(state in ('extracted','legal_reviewed','quarantined')),
  review_notes text, reviewed_by uuid, reviewed_at timestamptz,
  check(state<>'legal_reviewed' or (reviewed_by is not null and reviewed_at is not null and length(review_notes)>10))
);
create table if not exists ipshakti.knowledge_events (
  sequence bigint generated always as identity primary key,
  entity_type text not null, entity_id text not null, action text not null,
  actor_id uuid, details jsonb not null, created_at timestamptz not null default now()
);
create index if not exists knowledge_events_entity_idx on ipshakti.knowledge_events(entity_type,entity_id,sequence);
-- History remains backward-compatible; old turns keep null (dated snapshot mode).
alter table ipshakti.chat_turns add column if not exists legal_as_of date;

create or replace function ipshakti.protect_knowledge_content() returns trigger
language plpgsql set search_path='' as $$
begin
  if TG_TABLE_NAME='knowledge_snapshots' then
    if (new.document_id,new.source_id,new.official_url,new.declared_hash,new.hash_kind,new.body_sha256,new.media_type,new.metadata,new.origin)
      is distinct from (old.document_id,old.source_id,old.official_url,old.declared_hash,old.hash_kind,old.body_sha256,old.media_type,old.metadata,old.origin)
      or new.body is distinct from old.body then
      raise exception 'Snapshot content is immutable; create a new snapshot';
    end if;
  elsif TG_TABLE_NAME='knowledge_versions' then
    if (new.provision_id,new.snapshot_id,new.chunk_id,new.legacy_release,new.original_text,new.text_sha256,new.page_start,new.page_end,new.extraction_method,new.table_based)
      is distinct from (old.provision_id,old.snapshot_id,old.chunk_id,old.legacy_release,old.original_text,old.text_sha256,old.page_start,old.page_end,old.extraction_method,old.table_based) then
      raise exception 'Provision content is immutable; create a new version';
    end if;
  elsif TG_TABLE_NAME='knowledge_tables' then
    if (new.snapshot_id,new.version_id,new.page,new.payload,new.payload_sha256)
      is distinct from (old.snapshot_id,old.version_id,old.page,old.payload,old.payload_sha256) then
      raise exception 'Extracted table is immutable; create a new artifact';
    end if;
  end if;
  return new;
end $$;
create or replace function ipshakti.protect_knowledge_audit() returns trigger
language plpgsql set search_path='' as $$
begin raise exception 'Knowledge audit is append-only'; end $$;
drop trigger if exists knowledge_snapshot_immutable on ipshakti.knowledge_snapshots;
create trigger knowledge_snapshot_immutable before update on ipshakti.knowledge_snapshots for each row execute function ipshakti.protect_knowledge_content();
drop trigger if exists knowledge_version_immutable on ipshakti.knowledge_versions;
create trigger knowledge_version_immutable before update on ipshakti.knowledge_versions for each row execute function ipshakti.protect_knowledge_content();
drop trigger if exists knowledge_table_immutable on ipshakti.knowledge_tables;
create trigger knowledge_table_immutable before update on ipshakti.knowledge_tables for each row execute function ipshakti.protect_knowledge_content();
drop trigger if exists knowledge_audit_append_only on ipshakti.knowledge_events;
create trigger knowledge_audit_append_only before update or delete on ipshakti.knowledge_events for each row execute function ipshakti.protect_knowledge_audit();
revoke all on function ipshakti.protect_knowledge_content() from public,anon,authenticated;
revoke all on function ipshakti.protect_knowledge_audit() from public,anon,authenticated;
alter table ipshakti.knowledge_documents enable row level security;
alter table ipshakti.knowledge_snapshots enable row level security;
alter table ipshakti.knowledge_provisions enable row level security;
alter table ipshakti.knowledge_versions enable row level security;
alter table ipshakti.knowledge_links enable row level security;
alter table ipshakti.knowledge_tables enable row level security;
alter table ipshakti.knowledge_events enable row level security;
revoke all on ipshakti.knowledge_documents,ipshakti.knowledge_snapshots,ipshakti.knowledge_provisions,
  ipshakti.knowledge_versions,ipshakti.knowledge_links,ipshakti.knowledge_tables,ipshakti.knowledge_events from public,anon,authenticated;
revoke all on sequence ipshakti.knowledge_events_sequence_seq from public,anon,authenticated;
