-- Additive companion to knowledge.sql and knowledge_publication.sql.
-- No channel or permission is granted by applying this migration.
create table if not exists ipshakti.review_manifests (
  digest text primary key check(length(digest)=64),
  payload jsonb not null check(jsonb_array_length(payload->'members')>0),
  sealed_by uuid not null, recorded_at timestamptz not null default clock_timestamp()
);
create table if not exists ipshakti.review_channels (
  name text primary key, digest text not null references ipshakti.review_manifests,
  changed_by uuid not null, changed_at timestamptz not null default clock_timestamp()
);
create table if not exists ipshakti.review_observations (
  sequence bigint generated always as identity primary key,
  snapshot_id text not null references ipshakti.knowledge_snapshots,
  observed_sha256 text, observed_at timestamptz not null default clock_timestamp(),
  outcome text not null check(outcome in ('unchanged','changed','fetch_failed','missing_baseline','resolved')),
  actor uuid, notes text, check(outcome <> 'resolved' or (actor is not null and length(notes)>10))
);
create index if not exists review_observed_idx on ipshakti.review_observations(snapshot_id,sequence desc);
drop trigger if exists immutable_review_manifests on ipshakti.review_manifests;
create trigger immutable_review_manifests before update or delete on ipshakti.review_manifests
  for each row execute function ipshakti.protect_knowledge_audit();
drop trigger if exists immutable_review_observations on ipshakti.review_observations;
create trigger immutable_review_observations before update or delete on ipshakti.review_observations
  for each row execute function ipshakti.protect_knowledge_audit();

-- Fingerprint the actual served content, authority, index and review state.
-- Review dates use legal time. Manifest sealing and observation use recorded time.
create or replace view ipshakti.review_units with (security_invoker=true) as
select v.id, v.chunk_id, v.snapshot_id, v.provision_id, v.effective_from,v.effective_until,v.state,
       v.reviewed_by, v.original_text, v.text_sha256, v.dates_verified, k.body_sha256,
       k.official_url, d.id as instrument, d.authority,d.language,d.document_type,
       s.jurisdiction, s.topic, c.locator, c.release, c.embedding_revision,
       encode(sha256(convert_to(jsonb_build_array(v.id,v.revision,v.state,v.effective_from,v.effective_until,
         v.reviewed_by,v.text_sha256,k.id,k.body_sha256,d.id,d.language,d.authority,d.document_type,
         s.id,s.title,s.url,s.version,s.jurisdiction,s.topic,c.id,c.locator,c.release,c.embedding_revision,
         c.embedding::text,t.fingerprint,
         (select jsonb_agg(to_jsonb(l) order by l.id) from ipshakti.knowledge_links l
          where l.from_version=v.id))::text,'UTF8')),'hex') as fingerprint
from ipshakti.knowledge_versions v
join ipshakti.knowledge_snapshots k on k.id=v.snapshot_id
join ipshakti.knowledge_documents d on d.id=k.document_id
join ipshakti.knowledge_provisions p on p.id=v.provision_id and p.document_id=d.id
join ipshakti.chunks c on c.id=v.chunk_id and c.content=v.original_text and c.locator=p.locator
join ipshakti.sources s on s.id=c.source_id and s.url=k.official_url and s.sha256=k.body_sha256
  and s.topic=d.topic and s.jurisdiction=d.jurisdiction
left join lateral (
  select bool_and(a.state='legal_reviewed' and a.snapshot_id=k.id and a.reviewed_by is not null) ok,
         sum(length(a.payload::text)) size,
         jsonb_agg(jsonb_build_array(a.id,a.payload_sha256,a.reviewed_by,a.payload) order by a.id) fingerprint
  from ipshakti.knowledge_tables a where a.version_id=v.id
) t on true
where v.state in ('active','superseded') and v.dates_verified and v.effective_from is not null
  and v.reviewed_at is not null and v.reviewed_by is not null and k.state='technical_checked'
  and k.origin='public_official' and k.body is not null and k.hash_kind='raw_document'
  and k.declared_hash=k.body_sha256 and s.active and s.review_status='technical_checked'
  and coalesce(t.ok,not v.table_based) and coalesce(t.size,0)<=12000;

create or replace view ipshakti.review_edges with (security_invoker=true) as
select m.digest, e.* from ipshakti.review_manifests m
cross join lateral jsonb_to_recordset(m.payload->'links') as e(
  source text, target text, kind text, evidence text, start_offset int, end_offset int,
  effective_from date, effective_until date, mandatory boolean);

-- A stale member or unresolved change suspends the entire selected package.
-- Reverting a pointer cannot reverse quarantine, revocation or a later correction.
create or replace function ipshakti.reviewed_ids(channel_name text, revision_name text, legal_day date)
returns table(chunk_id text,manifest text) language sql stable security invoker set search_path='' as $$
with selected as (
  select m.* from ipshakti.review_channels h join ipshakti.review_manifests m on m.digest=h.digest
  where h.name=channel_name and m.payload->>'revision'=revision_name
), members as materialized (
  select m.digest,u.chunk_id,u.effective_from,u.effective_until,u.state,
      coalesce(u.fingerprint=a.fingerprint and obs.observed_sha256=u.body_sha256
          and obs.outcome in ('unchanged','resolved')
          and obs.observed_at >= now()-a.cadence_days*interval '1 day'
          and not exists (
            select 1 from ipshakti.review_observations bad where bad.snapshot_id=u.snapshot_id
            and bad.outcome in ('changed','missing_baseline')
            and not exists (select 1 from ipshakti.review_observations ok where ok.snapshot_id=u.snapshot_id
              and ok.sequence>bad.sequence and ok.outcome='resolved' and ok.observed_sha256=u.body_sha256)
          ),false) as valid
  from selected m
  cross join lateral jsonb_to_recordset(m.payload->'members') a(id text,fingerprint text,cadence_days int)
  left join ipshakti.review_units u on u.id=a.id
  left join lateral (select * from ipshakti.review_observations o where o.snapshot_id=u.snapshot_id
                     order by o.sequence desc limit 1) obs on true
)
select x.chunk_id,x.digest from members x where not exists(select 1 from members where not valid)
  and (legal_day is not null or x.state='active')
  and daterange(x.effective_from,x.effective_until,'[)') @> coalesce(legal_day,current_date)
$$;

alter table ipshakti.review_manifests enable row level security;
alter table ipshakti.review_channels enable row level security;
alter table ipshakti.review_observations enable row level security;
revoke all on ipshakti.review_units,ipshakti.review_edges,ipshakti.review_manifests,
  ipshakti.review_channels,ipshakti.review_observations from public,anon,authenticated;
revoke all on function ipshakti.reviewed_ids(text,text,date) from public,anon,authenticated;
