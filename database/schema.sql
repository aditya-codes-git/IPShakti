-- Dedicated, non-Data-API schema. Apply only to the user-selected IPShakti project.
create schema if not exists extensions;
create extension if not exists vector with schema extensions;
create schema if not exists ipshakti;
revoke all on schema ipshakti from public, anon, authenticated;

create table if not exists ipshakti.sources (
  id text primary key,
  title text not null,
  url text not null check (url like 'https://%'),
  jurisdiction text not null check (jurisdiction in ('India','International')),
  topic text not null check (topic in ('patent','pct','ayush','food','biodiversity','gi','trademark','copyright','design','trade_secret','plant_variety','cosmetics','advertising','pharmacopoeia','trips','cbd','nagoya','gratk','madrid','hague','budapest','market_access','eu_herbal','us_botanical','nutraceutical','drug_advertising')),
  version text not null,
  checked_on date not null,
  review_status text not null default 'pending',
  active boolean not null default false,
  sha256 text not null
);
-- Extend the existing private POC table without changing its access boundary.
alter table ipshakti.sources drop constraint if exists sources_topic_check;
alter table ipshakti.sources add constraint sources_topic_check
  check (topic in ('patent','pct','ayush','food','biodiversity','gi','trademark','copyright','design','trade_secret','plant_variety','cosmetics','advertising','pharmacopoeia','trips','cbd','nagoya','gratk','madrid','hague','budapest','market_access','eu_herbal','us_botanical','nutraceutical','drug_advertising'));
create table if not exists ipshakti.chunks (
  id text primary key,
  source_id text not null references ipshakti.sources(id),
  locator text not null,
  content text not null,
  release text not null,
  embedding_revision text not null,
  embedding extensions.vector(1024) not null,
  fts tsvector generated always as (to_tsvector('english', locator || ' ' || content)) stored
);
create index if not exists chunks_fts_idx on ipshakti.chunks using gin (fts);
create index if not exists chunks_scope_idx on ipshakti.chunks (release, embedding_revision, source_id);
-- Exact vector search is sufficient for the small POC corpus. Add ANN only after measurement.
alter table ipshakti.sources enable row level security;
alter table ipshakti.chunks enable row level security;
revoke all on all tables in schema ipshakti from public, anon, authenticated;
