"""Register extraction candidates in isolated staging. No review or serving mutation."""
import argparse
import json
from psycopg.types.json import Jsonb
from backend.config import Settings
from backend.repository import Repository
from backend.knowledge_models import digest, identity
from scripts.prepare_intake import OUT, ARCHIVE, prepare, manifest, read

ROOT=OUT.parents[1]


def register(conn,batch):
    conn.execute("set local lock_timeout='5s'")
    conn.execute("select pg_advisory_xact_lock(hashtext('ipshakti source snapshot storage'))")
    size=conn.execute("select pg_database_size(current_database()) as size").fetchone()['size']
    if size+sum((ARCHIVE/e['hash']).stat().st_size for e in batch)*3>450_000_000:
        raise ValueError('Insufficient storage margin')
    ids=[]
    for e in batch:
        doc,snap,sha,s=e['document'],e['snapshot'],e['hash'],e['source']
        original=(ARCHIVE/sha).read_bytes()
        if digest(original)!=sha:
            raise ValueError('Changed archive')
        ids.extend(u['id'] for u in e['units'])
        existing=conn.execute("""select state,body_sha256 from ipshakti.knowledge_snapshots
            where id=%s for update""",(snap,)).fetchone()
        if existing:
            if existing['state']=='quarantined' or existing['body_sha256']!=sha:
                raise ValueError('Existing snapshot unavailable')
            continue
        conn.execute("""insert into ipshakti.knowledge_documents
            (id,title,authority,document_type,jurisdiction,language,topic,canonical_url)
            values (%s,%s,%s,%s,%s,%s,%s,%s) on conflict do nothing""",
            (doc,s['title'],s['authority'],s['document_type'],s['jurisdiction'],s['language'],s['topic'],s['url']))
        meta=dict(proposed_edition=s,capture=e['capture'],archive_key=e['key'],
                  review_required=True,rights_verified=False)
        conn.execute("""insert into ipshakti.knowledge_snapshots
            (id,document_id,official_url,declared_hash,hash_kind,body,body_sha256,media_type,state,metadata)
            values (%s,%s,%s,%s,'raw_document',%s,%s,%s,'extracted',%s)""",
            (snap,doc,s['url'],sha,original,sha,e['media'],Jsonb(meta)))
        conn.execute("""insert into ipshakti.knowledge_events(entity_type,entity_id,action,details)
            values ('snapshot',%s,'extracted',%s)""",(snap,Jsonb(meta)))
        with conn.cursor() as cur:
            cur.executemany("""insert into ipshakti.knowledge_provisions(id,document_id,locator)
                values (%s,%s,%s) on conflict do nothing""",
                [(u['provision'],doc,u['locator']) for u in e['units']])
            cur.executemany("""insert into ipshakti.knowledge_versions
                (id,provision_id,snapshot_id,original_text,text_sha256,page_start,page_end,
                 extraction_method,state,table_based)
                values (%s,%s,%s,%s,%s,%s,%s,%s,'extracted',%s)""",
                [(u['id'],u['provision'],snap,u['body'],u['sha'],u['first'],u['last'],
                  'intake-v1 '+e['key']+' heading boundaries',u['tables']) for u in e['units']])
            cur.executemany("""insert into ipshakti.knowledge_links
                (id,from_version,target_locator,kind,source_text)
                values (%s,%s,%s,'cross_reference',%s)""",
                [(identity(u['id'],ref),u['id'],ref,ref) for u in e['units'] for ref in u['links']])
            cur.executemany("""insert into ipshakti.knowledge_events(entity_type,entity_id,action,details)
                values ('version',%s,'extracted',%s)""",
                [(u['id'],Jsonb(dict(snapshot=snap,start=u['start'],stop=u['stop'],
                    next_heading=u['next_heading'],review_required=True))) for u in e['units']])
    # Hash each large original once, not once per provision.
    checked=conn.execute("""select count(*) n from ipshakti.knowledge_snapshots
        where id=any(%s) and encode(sha256(body),'hex')=body_sha256""",
        ([e['snapshot'] for e in batch],)).fetchone()['n']
    if checked!=len(batch):
        raise ValueError('Original integrity check failed')
    result=conn.execute("""select d.topic,count(*) n from ipshakti.knowledge_versions v
        join ipshakti.knowledge_snapshots s on s.id=v.snapshot_id
        join ipshakti.knowledge_documents d on d.id=s.document_id
        where v.id=any(%s) and v.state='extracted' and v.chunk_id is null
          and not v.dates_verified and v.reviewed_by is null and v.legacy_release is null
          and encode(sha256(convert_to(v.original_text,'UTF8')),'hex')=v.text_sha256
          and d.topic=s.metadata->'proposed_edition'->>'topic'
        group by d.topic order by d.topic""",(ids,)).fetchall()
    if sum(r['n'] for r in result)!=len(ids):
        raise ValueError('Incomplete or changed staging batch')
    return {r['topic']:r['n'] for r in result}


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--commit-extracted',action='store_true')
    args=parser.parse_args()
    settings=Settings(_env_file=ROOT/'.env.staging')
    if (settings.app_env!='staging' or settings.staging_project_ref!='raduqtmoskgtedxikbgp'
            or not settings.knowledge_enabled):
        raise SystemExit('Staging knowledge registry required')
    batch=list(prepare())
    if manifest(batch)!=read(OUT/'intake.json'):
        raise ValueError('Re-extraction differs from reviewed manifest')
    repo=Repository(settings)
    try:
        with repo.pool.connection() as conn,conn.transaction(force_rollback=not args.commit_extracted):
            counts=register(conn,batch)
        print(json.dumps(dict(extracted=counts,committed=args.commit_extracted)))
    finally:
        repo.close()
