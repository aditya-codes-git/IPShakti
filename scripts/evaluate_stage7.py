"""Run selected synthetic acceptance cases against local code and real staging providers.

Defaults to listing cases. Explicit --run permits provider use. Never writes chats,
changes sources, targets production, or declares unreviewed legal expectations approved.
"""
import argparse
import hashlib
from datetime import datetime, timezone
import json
from pathlib import Path
import subprocess
import sys
from time import perf_counter
from uuid import uuid4

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from backend.config import Settings
from backend.embeddings import create_embedder
from backend.generation import Generator
from backend.models import ChatRequest
from backend.repository import Repository
from backend.service import ChatService
from backend.telemetry import trace_request
from evaluation.stage7 import inspect_answer


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--run',action='store_true')
    parser.add_argument('--case',action='append',default=[])
    args=parser.parse_args()
    dataset=json.loads((ROOT/'evaluation/stage7-cases.json').read_text(encoding='utf-8'))
    available={case['id']:case for case in dataset['cases']}
    if not args.run:
        print(json.dumps({'cases':list(available),'review_status':'unreviewed','provider_calls':0}));return
    if not args.case or len(args.case)>4 or len(set(args.case))!=len(args.case) or set(args.case)-available.keys():
        parser.error('Select one to four unique known --case IDs; no implicit bulk provider use.')
    settings=Settings(_env_file=ROOT/'.env.staging')
    if settings.app_env!='staging':raise SystemExit('Isolated staging settings required.')
    repo=Repository(settings)
    repo.pool  # Match deployed startup: warm a connection while interpretation runs.
    service=ChatService(settings,repo,create_embedder(settings),Generator(settings,'groq'),Generator(settings,'nvidia'),fallback_only_capacity=True)
    results=[]
    try:
        for ident in args.case:
            case=available[ident];rows=[];turns=[]
            for item in case['turns']:
                request=ChatRequest(question=item['question'],language=item.get('requested_language','auto'),
                    jurisdiction=case.get('jurisdiction','India'),facts=item.get('facts',{}))
                start=perf_counter()
                try:
                    with trace_request() as trace:
                        answer,_,_=service.respond(request,rows)
                    checks=inspect_answer(answer,item['expect'])
                    body=answer.model_dump(mode='json')
                    turns.append({'checks':checks,'passed':all(checks.values()),'elapsed_ms':round((perf_counter()-start)*1000),
                        'response':body,'usage':trace.report()['providers']})
                    rows.insert(0,{'id':uuid4(),'question':request.question,'answer':body,
                        'facts':request.facts.model_dump(),'jurisdiction':request.jurisdiction,'legal_as_of':request.legal_as_of,'input_type':'text'})
                except Exception as error:
                    turns.append({'passed':False,'exception_type':type(error).__name__})
                    break
            result={'id':ident,'passed':all(t['passed'] for t in turns) and len(turns)==len(case['turns']),'turns':turns}
            results.append(result)
            print(json.dumps({'case':ident,'passed':result['passed'],'checks':[t.get('checks') for t in turns]}),flush=True)
        fingerprint=hashlib.sha256()
        for path in sorted([* (ROOT/'backend').glob('*.py'),* (ROOT/'evaluation').glob('*.py'),ROOT/'evaluation/stage7-cases.json']):
            fingerprint.update(path.relative_to(ROOT).as_posix().encode());fingerprint.update(path.read_bytes())
        report={'checked_at':datetime.now(timezone.utc).isoformat(),
            'commit':subprocess.check_output(['git','rev-parse','HEAD'],cwd=ROOT,text=True).strip(),
            'source_fingerprint':fingerprint.hexdigest(),'corpus_release':settings.corpus_release,
            'embedding_revision':settings.embedding_revision,
            'scope':'Local updated pipeline with real staging database/providers and synthetic in-memory history; not deployed signed-in HTTP or legal/native approval.',
            'review_status':'unreviewed','results':results,'passed':all(r['passed'] for r in results)}
        directory=ROOT/'planning/stage7/runs';directory.mkdir(parents=True,exist_ok=True)
        filename=datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S%fZ')+'.json'
        (directory/filename).write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
        if not report['passed']:raise SystemExit(1)
    finally:repo.close()


if __name__=='__main__':main()
