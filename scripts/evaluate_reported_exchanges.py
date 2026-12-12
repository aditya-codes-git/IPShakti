"""Replay user-reported conversations against local code and read-only sources.

No saved chats, source changes, deployment or independent legal review.
"""
import argparse
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import re
import sys

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from scripts.evaluate_recovery_batch import run_turn

CASES={
    'cosmetic':[
        'I make a botanical cleansing foam for cosmetic use, with no health claims. Which regulatory category should I investigate?',
        'What evidence is missing?',
        'Can you establish that category using only an Ayurvedic medicine definition?',
    ],
    'food':[
        'I make roasted millet bites with sesame and jaggery. I want to sell them as food without health claims. I don’t know whether the recipe comes from an Ayurvedic book. What should I check before calling them Ayurveda Aahara?',
        'What should I check before printing the packet?',
        'Which requirements remain unresolved?',
    ],
    'definition':[
        'What is Ayurveda Aahara?',
        'What is Ayurveda Aahara?',
        'how is it different from ayurvedic medicine?',
        'explain that in simple words please',
    ],
}


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--run',action='store_true')
    parser.add_argument('--case',action='append',choices=list(CASES),default=[])
    parser.add_argument('--record-drafts',action='store_true',help='Record unverified synthetic/public-source drafts for diagnosis; never use as final answers.')
    args=parser.parse_args()
    selected={k:v for k,v in CASES.items() if not args.case or k in args.case}
    if not args.run:
        print(json.dumps(selected,ensure_ascii=True,indent=2));return
    from psycopg.conninfo import make_conninfo
    from backend.config import Settings
    from backend.repository import Repository
    from backend.embeddings import create_embedder
    from backend.generation import Generator
    from backend.service import ChatService
    settings=Settings(_env_file=ROOT/'.env.staging')
    if settings.app_env!='staging':raise SystemExit('Staging sources only.')
    settings=settings.model_copy(update={'database_url':make_conninfo(settings.database_url,
        options='-c default_transaction_read_only=on -c statement_timeout=20000 -c lock_timeout=5000',
        connect_timeout='12',keepalives='1',keepalives_idle='10',keepalives_interval='5',keepalives_count='2',tcp_user_timeout='20000')})
    repo=Repository(settings)
    engine=ChatService(settings,repo,create_embedder(settings),Generator(settings,'groq'),Generator(settings,'nvidia'))
    drafts=[]
    if args.record_drafts:
        for provider in (engine.generator,engine.fallback_generator):
            original=provider.generate
            def capture(*arguments,_original=original,_provider=provider.provider,**options):
                generated=_original(*arguments,**options)
                drafts.append({'provider':_provider,'review':'UNVERIFIED DRAFT, not an accepted answer',
                    'claims':[claim.model_dump(mode='json') for claim in generated.claims]})
                return generated
            provider.generate=capture
    output=ROOT/'planning/reported-answer-quality'
    output.mkdir(exist_ok=True,parents=True)
    report={'checked_at':datetime.now(timezone.utc).isoformat(),'code_sha256':hashlib.sha256(
        b''.join(p.read_bytes() for p in sorted((ROOT/'backend').glob('*.py')))).hexdigest(),
        'scope':'Local code, real providers and active staging evidence, read-only DB, synthetic owned history.',
        'review':'Engineering/relevance/style checks only. No independent legal review.',
        'expected_cases':len(selected),'results':[], 'complete':False}
    suffix='all' if not args.case else '-'.join(args.case)
    destination=output/f'live-{suffix}.json'
    def checkpoint():
        report['passed']=sum(r['passed'] for r in report['results'])
        report['complete']=len(report['results'])==len(selected)
        destination.write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    checkpoint()
    try:
        for case,questions in selected.items():
            print(json.dumps({'started':case}),flush=True)
            rows=[];turns=[]
            for question in questions:
                drafts.clear()
                turn,_,_=run_turn(engine,question,rows)
                if args.record_drafts:
                    turn['unverified_drafts']=list(drafts)
                turns.append(turn)
                print(json.dumps({'case':case,'turn':len(turns),'status':turn['status'],
                    'kind':turn['answer']['routing'].get('dialogue',{}).get('kind'),'seconds':turn['seconds']}),flush=True)
            checks={'no_intake_loop':all(t['status']!='clarification' for t in turns),
                'no_service_failure':all(t['status']!='unavailable' for t in turns)}
            if case=='cosmetic':
                checks.update(first_gap_honest=turns[0]['status']=='abstained',
                    missing_evidence_explained=turns[1]['answer']['routing'].get('dialogue',{}).get('kind')=='research_status',
                    sufficiency_explained=turns[2]['answer']['message'].startswith('Not from the evidence selected so far.'),
                    no_false_legal_verification=all(not t['answer']['claims'] for t in turns))
            if case=='food':
                checks.update(category_rules_answered=turns[0]['status']=='answered' and bool(turns[0]['answer']['claims']),
                    packet_answered=turns[1]['status']=='answered' and bool(turns[1]['answer']['claims']),
                    packet_focus_only=[i['id'] for i in turns[1]['answer']['retrieval'].get('issues',[])]==['food_labels'],
                    unresolved_summarized=turns[2]['answer']['routing'].get('dialogue',{}).get('kind')=='research_status',
                    recipe_uncertainty_preserved=all(t['facts']['formulation_basis']=='unknown' for t in turns))
            if case=='definition':
                text=' '.join(c['text'] for c in turns[-1]['answer']['claims'])
                checks.update(all_answered=all(t['status']=='answered' and t['answer']['claims'] for t in turns),
                    no_false_unanswered_definition=all(all(i['status']=='supported_points' for i in t['answer']['coverage']) for t in turns[:2]),
                    comparison_both_frameworks=set(turns[2]['answer']['retrieval'].get('topics',[]))=={'food','ayush'},
                    simple_comparison_both_frameworks=set(turns[-1]['answer']['retrieval'].get('topics',[]))=={'food','ayush'},
                    simple_comparison_both_issues=all(any(i['claim_indices'] and i['id']==ident for i in turns[-1]['answer']['coverage']) for ident in ('food_category','ayush')),
                    simple_answer_short=bool(text) and len(text.split())<=110,
                    no_long_exclusion_catalogue=not re.search(r'narcotic|psychotropic|bhasma|pishti',text,re.I))
            result={'case':case,'checks':checks,'passed':all(checks.values()),'turns':turns}
            report['results'].append(result);checkpoint()
            print(json.dumps({k:v for k,v in result.items() if k!='turns'}),flush=True)
    finally:repo.close()
    if not report['complete'] or not all(r['passed'] for r in report['results']):raise SystemExit(1)


if __name__=='__main__':main()
