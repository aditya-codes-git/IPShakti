"""Measure the separation between the private review queue and the public corpus."""
from collections import Counter
import json
from psycopg.conninfo import make_conninfo
from backend.config import Settings
from backend.knowledge import KnowledgeStore
from backend.repository import Repository
from scripts.prepare_intake import OUT, read


def audit(repo):
    store=KnowledgeStore(repo)
    inventory=repo.source_inventory()
    serving=Counter()
    for row in inventory:
        serving[row['topic']]+=row['eligible_passages']
    batch=read(OUT/'intake.json')
    with repo.pool.connection() as conn:
        records=conn.execute("""select d.topic,count(*) n,count(distinct s.id) docs,
            count(*) filter(where v.chunk_id is not null or v.dates_verified or v.reviewed_by is not null
                or v.state<>'extracted' or s.state<>'extracted') changed,
            count(*) filter(where v.table_based) tables
            from ipshakti.knowledge_documents d join ipshakti.knowledge_snapshots s on d.id=s.document_id
            join ipshakti.knowledge_versions v on s.id=v.snapshot_id
            where s.id=any(%s) group by d.topic order by d.topic""",([e['snapshot'] for e in batch],)).fetchall()
        channels=conn.execute('select count(*) n from ipshakti.review_channels').fetchone()['n']
    if sum(r['n'] for r in records)!=sum(len(e['units']) for e in batch) or any(r['changed'] for r in records):
        raise ValueError('Batch unavailable or changed after import')
    searches={}
    for topic,_,question,*_ in read(OUT/'field.json')[:23]:
        hits=store.search_extractions(question,topic)
        searches[topic]=[dict(locator=h['locator'],id=h['id'],title=h['title']) for h in hits[:5]]
        if any(h['topic']!=topic or h['state']!='extracted' for h in hits):
            raise ValueError('Out-of-scope reviewer result')
    return dict(eligible=serving,channels=channels,review_only=records,review_search=searches)


if __name__=='__main__':
    settings=Settings(_env_file='.env.staging')
    if settings.app_env!='staging':
        raise SystemExit('Staging only')
    settings.database_url=make_conninfo(settings.database_url,options='-c default_transaction_read_only=on')
    repo=Repository(settings)
    try:
        result=audit(repo)
        (OUT/'coverage.json').write_text(json.dumps(result,indent=2)+'\n',encoding='utf8')
        for topic,hits in result['review_search'].items():
            print(topic,[h['locator'] for h in hits])
    finally:
        repo.close()
