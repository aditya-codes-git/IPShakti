-- Reviewer-only full-text lookup. Never creates serving chunks.
create index if not exists knowledge_pending_search
on ipshakti.knowledge_versions using gin (to_tsvector('english',original_text))
where state='extracted' and chunk_id is null;
