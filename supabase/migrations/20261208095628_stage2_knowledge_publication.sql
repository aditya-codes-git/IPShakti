-- Forward expansion: one-time attachment of reviewed immutable content to an index.
-- Reassignment, body edits and table edits remain forbidden.
create or replace function ipshakti.protect_knowledge_content() returns trigger
language plpgsql set search_path='' as $$
begin
  if TG_TABLE_NAME='knowledge_snapshots' then
    if (new.document_id,new.source_id,new.official_url,new.declared_hash,new.hash_kind,new.body_sha256,new.media_type,new.metadata,new.origin,new.notification_date)
      is distinct from (old.document_id,old.source_id,old.official_url,old.declared_hash,old.hash_kind,old.body_sha256,old.media_type,old.metadata,old.origin,old.notification_date)
      or new.body is distinct from old.body then
      raise exception 'Snapshot content is immutable; create a new snapshot';
    end if;
  elsif TG_TABLE_NAME='knowledge_versions' then
    if (new.provision_id,new.snapshot_id,new.legacy_release,new.original_text,new.text_sha256,new.page_start,new.page_end,new.extraction_method,new.table_based)
      is distinct from (old.provision_id,old.snapshot_id,old.legacy_release,old.original_text,old.text_sha256,old.page_start,old.page_end,old.extraction_method,old.table_based)
      or (old.chunk_id is not null and new.chunk_id is distinct from old.chunk_id) then
      raise exception 'Provision content is immutable; create a new version';
    end if;
    if new.chunk_id is distinct from old.chunk_id and not exists (
      select 1 from ipshakti.chunks c join ipshakti.sources s on s.id=c.source_id
        join ipshakti.knowledge_snapshots ks on ks.id=new.snapshot_id
      where c.id=new.chunk_id and c.content=new.original_text and s.url=ks.official_url
        and s.sha256=ks.body_sha256 and c.release like 'knowledge-%') then
      raise exception 'Index attachment must match the immutable reviewed source';
    end if;
  elsif TG_TABLE_NAME='knowledge_tables' then
    if (new.snapshot_id,new.page,new.payload,new.payload_sha256)
      is distinct from (old.snapshot_id,old.page,old.payload,old.payload_sha256)
      or (old.version_id is not null and new.version_id is distinct from old.version_id) then
      raise exception 'Extracted table is immutable; create a new artifact';
    end if;
    if new.version_id is distinct from old.version_id and not exists (
      select 1 from ipshakti.knowledge_versions v where v.id=new.version_id and v.snapshot_id=new.snapshot_id) then
      raise exception 'Table and provision must belong to the same snapshot';
    end if;
  end if;
  return new;
end $$;
revoke all on function ipshakti.protect_knowledge_content() from public,anon,authenticated;
