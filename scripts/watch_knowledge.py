"""Review-only source-change job. No database access unless --store is explicit."""
import argparse
import json
from pathlib import Path
import sys
from datetime import datetime,timezone

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from backend.source_watch import fetch_official,record_change
from backend.knowledge_models import digest
from backend.monitor import discover


def due(sources, now):
    return [s for s in sources if s['cadence_days']==1 or now.weekday()==0]


def notices(manifest):
    known={s['url'] for s in manifest['sources']}
    for catalog in (ROOT/'deployment').glob('review-*.json'):
        known.update(s['url'] for s in json.loads(catalog.read_text(encoding='utf8')))
    for url in manifest['discovery']:
        try:
            body,media,final=fetch_official(url)
            links=discover(final,body)
            new=sorted(set(links)-known)
            yield dict(url=url,status='new_links' if new else 'unchanged' if links else 'inspect_index',
                       new_links=new,owner='publication review lead')
        except Exception as exc:
            yield dict(url=url,status='check_failed',exception_type=type(exc).__name__,owner='publication review lead')


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--scheduled',action='store_true')
    parser.add_argument('--discover',action='store_true')
    parser.add_argument('--alert',action='store_true')
    parser.add_argument('--limit',type=int,default=3)
    parser.add_argument('--store',action='store_true',help='Record unreviewed candidates in staging; never activate.')
    parser.add_argument('--output',type=Path,default=ROOT/'planning/stage2/source-watch.json')
    args=parser.parse_args()
    if not 1<=args.limit<=20:parser.error('Use a bounded limit of 1–20 sources.')
    manifest=json.loads((ROOT/'deployment/knowledge-watch.json').read_text(encoding='utf-8'))
    repository=store=None
    if args.store:
        from backend.config import Settings
        from backend.repository import Repository
        from backend.knowledge import KnowledgeStore
        settings=Settings(_env_file=ROOT/'.env.staging')
        if settings.app_env!='staging':parser.error('Only isolated staging is allowed.')
        repository=Repository(settings);store=KnowledgeStore(repository)
    results=[]
    try:
        sources=due(manifest['sources'],datetime.now(timezone.utc)) if args.scheduled else manifest['sources'][:args.limit]
        for source in sources:
            try:
                body,media,final_url=fetch_official(source['url'],source.get('media_type')=='application/pdf')
                sha=digest(body)
                result={'url':source['url'],'observed_sha256':sha,'baseline_sha256':source.get('body_sha256'),
                    'status':'unchanged' if sha==source.get('body_sha256') else 'changed' if source.get('body_sha256') else 'no_archived_baseline',
                    'bytes':len(body),'final_url':final_url.split('?')[0]}
                if store:result['registry']=record_change(store,source['snapshot_id'],body,media)
            except Exception as error:
                result={'url':source['url'],'status':'check_failed','exception_type':type(error).__name__}
            results.append(dict(result,owner=source['owner'],cadence_days=source['cadence_days']))
        if args.discover:
            results.extend(notices(manifest))
    finally:
        if repository:repository.close()
    report={'checked_at':datetime.now(timezone.utc).isoformat(),'mode':'staging_candidates_only' if store else 'report_only',
        'results':results,'limits':'Byte changes can be formatting or site churn. Legal significance and effective dates require independent review. Nothing is automatically activated.'}
    args.output.parent.mkdir(parents=True,exist_ok=True)
    args.output.write_text(json.dumps(report,indent=2)+'\n',encoding='utf-8')
    print(json.dumps({'checked':len(results),'changed':sum(r['status']=='changed' for r in results),'failed':sum(r['status']=='check_failed' for r in results),'auto_activated':0}))


    if args.alert and any(r['status']!='unchanged' for r in results):
        raise SystemExit('::error::Inspect source-watch.json. Assigned owners must triage critical changes within one working day.')


if __name__=='__main__':main()
