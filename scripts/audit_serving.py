"""Read-only staging audit across every eligible source and chunk."""
import json
import re
from collections import Counter
from psycopg.conninfo import make_conninfo
from backend.config import Settings
from backend.repository import Repository, evidence_scope
from backend.domain_scope import DIRECTORY, INDEXED
from scripts.review_library import OUTPUT


def assess(repo):
    inventory = repo.source_inventory()
    predicate, params = evidence_scope(repo)
    with repo.pool.connection() as conn:
        rows = conn.execute(f"""select c.id,c.source_id,c.content,c.locator,s.topic,s.jurisdiction,
            c.fts is not null as lexical, c.embedding is not null as vector
            from ipshakti.chunks c join ipshakti.sources s on s.id=c.source_id
            where {predicate} order by c.source_id,c.id""",params).fetchall()
    copies = Counter(' '.join(r['content'].lower().split()) for r in rows)
    flags={}
    for row in rows:
        body=row['content']
        issues=dict(short=len(body)<120,long=len(body)>3000,
            duplicate=copies[' '.join(body.lower().split())]>1,
            encoding=bool(re.search(r'[\ufffd\x00]|[ÃÂâ][^\x00-\x7f]',body)),
            dependencies=bool(re.search(r'\b(?:schedule|table|form|prescribed|provided that|subject to)\b',body,re.I)),
            missing_locator=not row['locator'],no_lexical=not row['lexical'],no_vector=not row['vector'])
        flags[row['id']]=[k for k,v in issues.items() if v]
    for item in inventory:
        group=[r for r in rows if r['source_id']==item['id']]
        item['flags']=Counter(f for r in group for f in flags[r['id']])
        if group:
            sample=group[len(group)//2]
            query=sample['locator'].split(' ·')[0]
            hits=repo.search_lexical(query,sample['jurisdiction'],sample['topic'])
            item['probe']=dict(query=query,expected_id=sample['id'],rank=next(
                (i for i,h in enumerate(hits,1) if h.id==sample['id']),None))
    return dict(releases=repo.releases(),topics={t:sum(r['topic']==t for r in rows)
                for t in sorted(INDEXED|set(DIRECTORY))},sources=inventory,
                flags=Counter(f for group in flags.values() for f in group),
                flagged_ids={k:v for k,v in flags.items() if v})


if __name__=='__main__':
    settings=Settings(_env_file='.env.staging')
    if settings.app_env!='staging':
        raise SystemExit('Staging only')
    settings.database_url=make_conninfo(settings.database_url,options='-c default_transaction_read_only=on -c statement_timeout=20000')
    repo=Repository(settings)
    try:
        report=assess(repo)
        print(report['topics'],report['flags'])
        (OUTPUT/'serving-audit.json').write_text(json.dumps(report,indent=2,default=str)+'\n',encoding='utf8')
    finally:
        repo.close()
