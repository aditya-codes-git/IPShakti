"""Backfill the version registry from the frozen release, only into staging.

No re-embedding, legal approval, source activation or changes to existing corpus
rows. Cached original bytes are hash-checked against their acquisition records.
"""
import argparse
import hashlib
import json
from pathlib import Path
import re
import sys

import psycopg
from psycopg.types.json import Jsonb

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from backend.config import Settings
from backend.knowledge_models import canonical_locator,digest,identity,official_url,references


def prepare():
    corpus=json.loads((ROOT/'deployment/phase1-corpus.json').read_text(encoding='utf-8'))
    raw=json.loads((ROOT/'data/processed/phase1/corpus.json').read_text(encoding='utf-8'))
    originals={}
    for source in raw['sources']:
        path=(ROOT/source.get('path','missing')).resolve()
        # Only known cached acquisition artifacts, never arbitrary account uploads.
        allowed=any(path.is_relative_to((ROOT/d).resolve()) for d in ('data/bootstrap','data/phase1/raw'))
        if allowed and path.is_file() and path.stat().st_size<=20*1024*1024:
            if digest(path.read_bytes())==source.get('sha256'):
                originals[source['url']]=path
    docs,snapshots,provisions,versions,links=[],[],{},[],[]
    source_map={}
    for source in corpus['sources']:
        official_url(source['url'])
        doc=identity(source['authority'],source['url'],source['jurisdiction'])
        snap=identity(source['id'],source['sha256'])
        path=originals.get(source['url'])
        body=path.read_bytes() if path else None
        body_hash=digest(body) if body else None
        kind='raw_document' if body_hash==source['sha256'] else 'legacy_source_record'
        title=source['title']
        lower=title.lower()
        doc_type=next((label for word,label in [('guideline','guidance'),('regulation','regulations'),('rules','rules'),('treaty','treaty'),('faq','faq'),('act','act')] if word in lower),'other')
        docs.append((doc,title,source['authority'],doc_type,source['jurisdiction'],'en',source['topic'],source['url']))
        snapshots.append((snap,doc,source['id'],source['url'],source['sha256'],kind,body,body_hash,
            'application/pdf' if body and body.startswith(b'%PDF-') else 'text/html' if body else None,
            Jsonb({'legacy_version':source['version'],'acquisition_checked_on':source['checked_on'],
                'review':'technical screening only; effective dates unknown; independent review pending',
                'raw_bytes_verified_against_acquisition_record':bool(body)})))
        source_map[source['id']]=(doc,snap)
    for chunk in corpus['chunks']:
        doc,snap=source_map[chunk['source_id']]
        locator=canonical_locator(chunk)
        provision=identity(doc,locator.casefold())
        version=identity(snap,provision,chunk['id'],digest(chunk['text']))
        provisions[provision]=(provision,doc,locator)
        pages=re.search(r'PDF pages?\s+(\d+)(?:[–-](\d+))?',chunk['locator'])
        start=chunk.get('page_start') or (int(pages[1]) if pages else None)
        end=chunk.get('page_end') or (int(pages[2] or pages[1]) if pages else None)
        versions.append((version,provision,snap,chunk['id'],corpus['release'],chunk['text'],digest(chunk['text']),start,end))
        for target in references(chunk['text']):
            links.append((identity(version,'cross_reference',target),version,None,target,'cross_reference',target))
        parent=re.match(r'(Section|Article|Rule|Regulation)\s+([\dA-Z.]+)\(',locator,re.I)
        if parent:
            target=parent[1]+' '+parent[2]
            links.append((identity(version,'parent',target),version,None,target,'parent',locator))
        for marker,label in [('provided that','proviso'),('explanation','explanation')]:
            if marker in chunk['text'].casefold():
                links.append((identity(version,label),version,provision,locator,label,marker))
    # Resolve only within the same document; cross-document names remain proposed.
    locators={(p[1],p[2].casefold()):p[0] for p in provisions.values()}
    doc_for_version={v[0]:next(p[1] for p in provisions.values() if p[0]==v[1]) for v in versions}
    links=[(l[0],l[1],l[2] or locators.get((doc_for_version[l[1]],l[3].casefold())),*l[3:]) for l in links]
    return corpus,docs,snapshots,list(provisions.values()),versions,links


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--apply',action='store_true')
    args=parser.parse_args()
    corpus,docs,snapshots,provisions,versions,links=prepare()
    report={'release':corpus['release'],'documents':len({d[0] for d in docs}),'snapshots':len(snapshots),
        'archived_originals':sum(s[6] is not None for s in snapshots),'versions':len(versions),
        'proposed_links':len(links),'legally_reviewed_versions':0,'status':'prepared_not_applied'}
    if args.apply:
        settings=Settings(_env_file=ROOT/'.env.staging')
        if settings.app_env!='staging' or settings.corpus_release!=corpus['release']:
            raise ValueError('Matching isolated staging release required.')
        with psycopg.connect(settings.database_url,sslmode='require',connect_timeout=15) as conn:
            before=conn.execute("select count(*),md5(string_agg(id||md5(content||embedding::text),'' order by id)) from ipshakti.chunks").fetchone()
            if conn.execute('select pg_database_size(current_database())').fetchone()[0]+sum(len(s[6] or b'') for s in snapshots)>450_000_000:
                raise ValueError('Conservative database storage margin exceeded.')
            rows={r[0]:(r[1],r[2]) for r in conn.execute('select id,content,embedding_revision from ipshakti.chunks where release=%s',(corpus['release'],))}
            if len(rows)!=len(corpus['chunks']) or any(rows.get(c['id'])!=(c['text'],corpus['embedding_revision']) for c in corpus['chunks']):
                raise ValueError('Serving corpus does not match the immutable import manifest.')
            with conn.cursor() as cur:
                cur.executemany('''insert into ipshakti.knowledge_documents(id,title,authority,document_type,jurisdiction,language,topic,canonical_url)
                  values (%s,%s,%s,%s,%s,%s,%s,%s) on conflict do nothing''',docs)
                cur.executemany('''insert into ipshakti.knowledge_snapshots(id,document_id,source_id,official_url,declared_hash,hash_kind,body,body_sha256,media_type,metadata,state)
                  values (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,'technical_checked') on conflict do nothing''',snapshots)
                cur.executemany('insert into ipshakti.knowledge_provisions(id,document_id,locator) values (%s,%s,%s) on conflict do nothing',provisions)
                cur.executemany('''insert into ipshakti.knowledge_versions(id,provision_id,snapshot_id,chunk_id,legacy_release,original_text,text_sha256,page_start,page_end,extraction_method,state)
                  values (%s,%s,%s,%s,%s,%s,%s,%s,%s,'frozen technical extraction; not legally reviewed','technical_checked') on conflict do nothing''',versions)
                cur.executemany('''insert into ipshakti.knowledge_links(id,from_version,target_provision,target_locator,kind,source_text)
                  values (%s,%s,%s,%s,%s,%s) on conflict do nothing''',links)
            # Content, vectors and ownership data are untouched. Retrying import is safe.
            after=conn.execute("select count(*),md5(string_agg(id||md5(content||embedding::text),'' order by id)) from ipshakti.chunks").fetchone()
            if before!=after:
                raise ValueError('Legacy corpus preservation failed; transaction rolls back.')
            for snap in snapshots:
                existing=conn.execute('select body_sha256,declared_hash from ipshakti.knowledge_snapshots where id=%s',(snap[0],)).fetchone()
                if existing!=(snap[7],snap[4]):
                    raise ValueError('Existing immutable snapshot differs; no overwrite allowed.')
            exists=conn.execute("select 1 from ipshakti.knowledge_events where entity_type='release' and entity_id=%s and action='baseline_import'",(corpus['release'],)).fetchone()
            if not exists:
                conn.execute('''insert into ipshakti.knowledge_events(entity_type,entity_id,action,details)
                  values ('release',%s,'baseline_import',%s)''',(corpus['release'],Jsonb(report)))
        report.update(status='staging_backfilled',legacy_corpus_preserved=True)
    output=ROOT/'planning/stage2'
    output.mkdir(exist_ok=True)
    (output/'source-register-import.json').write_text(json.dumps(report,indent=2)+'\n',encoding='utf-8')
    print(json.dumps(report))


if __name__=='__main__':
    try:
        main()
    except Exception as error:
        print('Registry import stopped safely:',type(error).__name__)
        raise SystemExit(1) from None
