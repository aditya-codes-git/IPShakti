from pathlib import Path
import json
from collections import Counter
from psycopg.conninfo import make_conninfo
from backend.config import Settings
from backend.repository import Repository,evidence_scope
from backend.knowledge import KnowledgeStore
from backend.embeddings import create_embedder
from backend.verification import source_quote

root=Path(__file__).parent
cases=json.loads((root/'cases.json').read_bytes())[:23]
rows=[json.loads(line) for line in (root/'live.jsonl').read_bytes().splitlines()]
batch=json.loads((root.parent/'sih26045-intake/intake.json').read_bytes())
ids=[d['snapshot'] for d in batch]
s=Settings(_env_file='.env.staging')
assert s.app_env=='staging'
s.database_url=make_conninfo(s.database_url,options='-c default_transaction_read_only=on')
r=Repository(s)
pred,params=evidence_scope(r)
with r.pool.connection() as c:
    def query(sql,args=None):
        return c.execute(sql,args).fetchall()
    chunks=query(f"""select c.id,c.content,c.locator,c.release,s.topic,s.id source,
        extensions.vector_dims(c.embedding) dims,length(c.fts) terms
        from ipshakti.chunks c join ipshakti.sources s on s.id=c.source_id
        where {pred}""",params)
    registry=query("""select v.id,v.state,v.dates_verified,v.chunk_id,v.table_based,d.topic,p.locator,k.state snapshot_state
        from ipshakti.knowledge_versions v join ipshakti.knowledge_snapshots k on k.id=v.snapshot_id
        join ipshakti.knowledge_documents d on d.id=k.document_id
        join ipshakti.knowledge_provisions p on p.id=v.provision_id where k.id=any(%s) order by d.topic,p.locator""",(ids,))
    events=query("""select entity_type,action,count(*) n from ipshakti.knowledge_events
        where entity_id=any(%s) group by 1,2 order by 1,2""",(ids+[x['id'] for x in registry],))
    release=query("""select (select count(*) from ipshakti.review_manifests) manifests,
        (select count(*) from ipshakti.review_channels) channels,
        (select count(*) from ipshakti.review_observations) observations,
        (select count(*) from ipshakti.chunks) indexed""")[0]
    stamp=query('select now()::text as sampled')[0]
lookup={x['id']:x for x in chunks}
checks=[]
for x in rows:
    for claim in x['citations']:
        cited=[lookup[k] for k in claim['evidence_ids']]
        checks.append(dict(case=x['case'],quote=any(bool(source_quote(claim['supporting_quote'],z['content'])) for z in cited),
                           locators=all(z['locator'] in x['sources'] for z in cited)))
result=dict(**stamp,**release,releases=r.releases(),channel=bool(s.knowledge_channel),eligible=len(chunks),
            sources=len(set(x['source'] for x in chunks)),invalid_index=sum(x['dims']!=1024 or not x['terms'] for x in chunks),
            by_release=Counter(x['release'] for x in chunks),intake_events=events,
            technical=[x for x in registry if x['state']=='technical_checked'],
            intake_chunks=sum(bool(x['chunk_id']) for x in registry),dates=sum(x['dates_verified'] for x in registry),
            citation_checks=checks,domains={})
print(result['intake_events'],result['invalid_index'],flush=True)
vectors=create_embedder(s).encode([q for _,_,q,*_ in cases])
store=KnowledgeStore(r)
for (topic,scope,q,*_),vec in zip(cases,vectors,strict=True):
    assert len(vec)==1024
    lex=r.search_lexical(q,scope,topic)
    hybrid=r.search(q,vec,scope,topic)
    private=store.search_extractions(q,topic)
    assert all(z.id in lookup and lookup[z.id]['topic']==topic for z in lex+hybrid)
    result['domains'][topic]=dict(eligible=sum(x['topic']==topic for x in chunks),
        intake=sum(x['topic']==topic for x in registry),
        technical=sum(x['topic']==topic for x in result['technical']),
        lexical=[z.locator for z in lex],hybrid=[z.locator for z in hybrid],
        review_only=[z['locator'] for z in private])
    print(topic,len(lex),len(hybrid),len(private),flush=True)
r.close()
with (root/'verification.json').open('x',encoding='utf8') as out:
    json.dump(result,out,indent=2)
    out.write('\n')
