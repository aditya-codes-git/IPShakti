"""Explicit reviewer-authorized publication. Never runs during deploy or discovery."""
import argparse
import json
from pathlib import Path
import re
import sys
from uuid import UUID

from psycopg.types.json import Jsonb

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from backend.knowledge import KnowledgeStore,role_ids
from backend.knowledge_models import identity,digest


def publication_batches(prefix, version_ids):
    """A reviewed manifest can span immutable indexing batches. Never select a batch."""
    ids=sorted(set(version_ids))
    if (not re.fullmatch(r'knowledge-[a-z0-9-]{5,75}',prefix) or not ids
            or len(ids)!=len(version_ids) or any(not re.fullmatch('[a-f0-9]{64}',v) for v in ids)):
        raise ValueError('Unique version hashes and a bounded release prefix required.')
    key=identity(prefix,*ids)[:16]
    return [(f'{prefix}-{key}-{start//150+1:04d}',ids[start:start+150])
            for start in range(0,len(ids),150)]


def publish(store,settings,release,version_ids,actor,embedder,tokenizer,cache=None):
    from backend.embeddings import CF_MODEL,CF_REVISION
    if (settings.embedding_backend,settings.embedding_model,settings.embedding_revision)!=('cloudflare',CF_MODEL,CF_REVISION):
        raise ValueError('The normalized Cloudflare BGE-M3 profile is required for publication.')
    if settings.app_env!='staging' or actor not in role_ids(settings.knowledge_legal_reviewer_user_ids):
        raise ValueError('A separately authorized staging legal reviewer is required.')
    if not re.fullmatch(r'knowledge-[a-z0-9-]{5,100}',release) or not 1<=len(set(version_ids))<=150:
        raise ValueError('Use an explicit knowledge release and 1–150 reviewed version IDs.')
    version_ids=sorted(set(version_ids))
    repository=store.repository
    with repository.pool.connection() as conn:
        sealed=conn.execute("select details from ipshakti.knowledge_events where entity_type='publication' and entity_id=%s and action='sealed'",(release,)).fetchone()
        if sealed:
            if sealed['details']['versions']!=version_ids:raise ValueError('Published release is immutable; choose a new release ID.')
            return {'release':release,'status':'already_published','passages':len(version_ids)}
        rows=conn.execute('''select v.*,s.body_sha256,s.official_url,s.state as snapshot_state,s.body is not null as original_available,
          coalesce(s.metadata->'proposed_edition'->>'title',d.title) as title,d.jurisdiction,d.topic from ipshakti.knowledge_versions v
          join ipshakti.knowledge_snapshots s on s.id=v.snapshot_id join ipshakti.knowledge_documents d on d.id=s.document_id
          where v.id=any(%s) order by v.id''',(version_ids,)).fetchall()
        tables=conn.execute('select version_id,state,payload from ipshakti.knowledge_tables where version_id=any(%s)',(version_ids,)).fetchall()
    if len(rows)!=len(version_ids):raise ValueError('Some selected versions are missing.')
    for row in rows:
        own=[t for t in tables if t['version_id']==row['id']]
        if (row['state'] not in ('active','superseded') or not row['dates_verified'] or row['chunk_id'] is not None
            or row['snapshot_state']!='technical_checked' or not row['original_available']
            or (row['table_based'] and not own) or any(t['state']!='legal_reviewed' for t in own)
            or sum(len(json.dumps(t['payload'])) for t in own)>12000 or digest(row['original_text'])!=row['text_sha256']):
            raise ValueError('Only active/historical reviewed, unindexed, fully supported versions can be published.')
        if len(tokenizer.encode(row['title']+'\n'+row['original_text']).ids)>950:
            raise ValueError('Provision exceeds the pinned embedding budget. Extract a complete smaller subsection, never truncate.')
    vectors=embed_reviewed(rows,embedder,cache)
    from scripts.index_phase1 import valid_vector
    if len(vectors)!=len(rows) or not all(valid_vector(v) for v in vectors):raise ValueError('Invalid Cloudflare vector profile.')
    with repository.pool.connection() as conn:
        conn.execute("select pg_advisory_xact_lock(hashtext('ipshakti knowledge publication'))")
        if conn.execute("select 1 from ipshakti.knowledge_events where entity_type='publication' and entity_id=%s and action='sealed'",(release,)).fetchone():
            raise ValueError('Release was published concurrently; retry to inspect the immutable manifest.')
        if conn.execute('select pg_database_size(current_database()) as size').fetchone()['size']+len(rows)*30000>450_000_000:
            raise ValueError('Conservative storage margin exceeded.')
        for row,vector in zip(rows,vectors,strict=True):
            current=conn.execute('select state,revision,chunk_id from ipshakti.knowledge_versions where id=%s for update',(row['id'],)).fetchone()
            snapshot=conn.execute('select state from ipshakti.knowledge_snapshots where id=%s for update',(row['snapshot_id'],)).fetchone()
            current_tables=conn.execute('select state,payload from ipshakti.knowledge_tables where version_id=%s for update',(row['id'],)).fetchall()
            if (current['revision']!=row['revision'] or current['state']!=row['state'] or current['chunk_id'] is not None
                or snapshot['state']!='technical_checked' or any(t['state']!='legal_reviewed' for t in current_tables)
                or sum(len(json.dumps(t['payload'])) for t in current_tables)>12000):
                raise ValueError('Review changed during embedding; transaction rolls back.')
            source='knowledge-'+row['snapshot_id']
            conn.execute('''insert into ipshakti.sources(id,title,url,jurisdiction,topic,version,checked_on,review_status,active,sha256)
              values (%s,%s,%s,%s,%s,%s,current_date,'technical_checked',true,%s) on conflict do nothing''',
              (source,row['title'],row['official_url'],row['jurisdiction'],row['topic'],'Reviewed immutable snapshot '+row['body_sha256'],row['body_sha256']))
            chunk='knowledge-'+row['id']
            locator=conn.execute('select locator from ipshakti.knowledge_provisions where id=%s',(row['provision_id'],)).fetchone()['locator']
            conn.execute('''insert into ipshakti.chunks(id,source_id,locator,content,release,embedding_revision,embedding)
              values (%s,%s,%s,%s,%s,%s,%s::extensions.vector)''',(chunk,source,locator,row['original_text'],release,settings.embedding_revision,json.dumps(vector)))
            conn.execute('update ipshakti.knowledge_versions set chunk_id=%s,revision=revision+1 where id=%s',(chunk,row['id']))
            store.event(conn,'version',row['id'],'published',actor,{'release':release,'chunk_id':chunk})
        manifest={'versions':version_ids,'model':settings.embedding_model,'revision':settings.embedding_revision,'dimensions':1024}
        store.event(conn,'publication',release,'sealed',actor,{**manifest,'sha256':identity(manifest)})
    return {'release':release,'status':'published_not_selected','passages':len(rows),
        'activation':'Seal and verify a dependency-complete reviewed manifest before channel selection.'}


def embed_reviewed(rows,embedder,cache=None):
    """Bound provider batches and resume public reviewed text without reusing profiles."""
    from backend.embeddings import CF_MODEL,CF_REVISION
    from scripts.index_phase1 import valid_vector
    vectors={};missing=[]
    if cache is not None:cache.mkdir(parents=True,exist_ok=True)
    for i,row in enumerate(rows):
        text=row['title']+'\n'+row['original_text']
        key=identity(CF_MODEL,CF_REVISION,text)
        path=cache/(key+'.json') if cache is not None else None
        if path is not None and path.exists():
            vector=json.loads(path.read_text(encoding='utf-8'))
            if not valid_vector(vector):raise ValueError('Invalid cached embedding; inspect the cache before retrying.')
            vectors[i]=vector
        else:missing.append((i,text,path))
    for start in range(0,len(missing),4):
        batch=missing[start:start+4]
        result=embedder.encode([item[1] for item in batch])
        if len(result)!=len(batch) or not all(valid_vector(v) for v in result):
            raise ValueError('Invalid Cloudflare vector profile; publication stopped.')
        for (i,_,path),vector in zip(batch,result,strict=True):
            if path is not None:path.write_text(json.dumps(vector),encoding='utf-8')
            vectors[i]=vector
    return [vectors[i] for i in range(len(rows))]


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--release',required=True)
    selection=parser.add_mutually_exclusive_group(required=True)
    selection.add_argument('--version',action='append')
    selection.add_argument('--reviewed-ids',type=Path,
        help='JSON array of reviewed IDs. Index in resumable batches without selecting a channel.')
    selection.add_argument('--manifest',type=Path,help='Prepared aahara-candidates-v1 manifest; every version still needs review.')
    parser.add_argument('--reviewer-id',type=UUID,required=True)
    args=parser.parse_args()
    versions=args.version
    if args.reviewed_ids:
        versions=json.loads(args.reviewed_ids.read_bytes())
        if not isinstance(versions,list) or not all(isinstance(v,str) for v in versions):
            parser.error('Expected a JSON array of reviewed version IDs')
    if args.manifest:
        from scripts.prepare_aahara import PDF_SHA
        manifest=json.loads(args.manifest.read_text(encoding='utf-8'))
        if manifest.get('format')!='aahara-candidates-v1' or manifest.get('sha256')!=PDF_SHA:
            raise ValueError('Use the verified prepared Aahara manifest.')
        versions=[record['id'] for record in manifest['records']]
    from backend.config import Settings
    from backend.repository import Repository
    from backend.embeddings import CloudflareEmbedder,CF_MODEL,CF_REVISION
    from tokenizers import Tokenizer
    settings=Settings(_env_file=ROOT/'.env.staging')
    if (settings.embedding_model,settings.embedding_revision)!=(CF_MODEL,CF_REVISION):raise ValueError('Cloudflare BGE-M3 profile required.')
    tokenizer=Tokenizer.from_file(str(ROOT/'data/models/bge-m3/5617a9f61b028005a4858fdac845db406aefb181/tokenizer.json'))
    repo=Repository(settings)
    try:
        batches=publication_batches(args.release,versions) if args.reviewed_ids else [(args.release,versions)]
        for name,ids in batches:
            print(json.dumps(publish(KnowledgeStore(repo),settings,name,ids,args.reviewer_id,
                CloudflareEmbedder(settings),tokenizer,cache=ROOT/'data/processed/knowledge-embedding-cache')),flush=True)
    finally:repo.close()


if __name__=='__main__':
    try:main()
    except Exception as error:
        print('Publication stopped safely:',type(error).__name__)
        raise SystemExit(1) from None
