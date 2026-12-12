"""Opt-in local, read-only live checks of product-independent research contracts.

These newly sampled scenarios are development checks, not an independent holdout
or legal-accuracy benchmark. They intentionally include missing-corpus pathways.
"""
import argparse
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import random
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))

from scripts.evaluate_recovery_batch import run_turn


def scenarios():
    rng = random.Random(2604512)
    names = ['Study-' + str(rng.randrange(100000,999999)) for _ in range(6)]
    return [
        {'id':'unfamiliar-food','name':names[0], 'use':'food', 'basis':'unknown',
         'question':f'I make {names[0]} from millet and jaggery and sell it as food with no health claims. I do not know whether my recipe comes from a book. What should I check before calling it Ayurveda Aahara?',
         'followup':'What should I check before printing the packet?'},
        {'id':'unfamiliar-cosmetic','name':names[1], 'use':'cosmetic', 'basis':'unknown',
         'question':f'My rinse {names[1]} is sold as a cosmetic, for cleansing, with no health claims. Which regulatory category applies?',
         'followup':'What evidence is missing for that category?'},
        {'id':'new-formulation','name':names[2], 'use':'medicine', 'basis':'new',
         'question':f'I make {names[2]} for medicinal use. It uses a new formulation. I make no health claims yet. Which regulatory route might apply and what remains unverified?',
         'followup':'Explain that in simple words.'},
        {'id':'purified-material','name':names[3], 'use':'medicine', 'basis':'purified_fraction',
         'question':f'Our material {names[3]} is a purified botanical fraction for medicinal use. We make no health claims yet. Which regulatory category should we investigate?',
         'followup':'Explain that in simple words.'},
        {'id':'nutraceutical','name':names[4], 'use':'food', 'basis':'new',
         'question':f'I make {names[4]} as food using a new formulation, with no health claims. Which nutraceutical category requirements should I check?',
         'followup':'Which source criteria are missing?'},
        {'id':'unfamiliar-hinglish','name':names[5], 'use':'food', 'basis':'unknown',
         'question':f'Mera product {names[5]} hai. Main ise food ke taur par bechna chahta hoon, koi health claim nahi hai. Recipe kis kitab se hai pata nahi. Ayurveda Aahara bolne se pehle kya check karun?',
         'followup':'Packet print karne se pehle kya check karun?'},
    ]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--run',action='store_true')
    parser.add_argument('--case',action='append',choices=[c['id'] for c in scenarios()],default=[])
    args = parser.parse_args()
    cases = [c for c in scenarios() if not args.case or c['id'] in args.case]
    if not args.run:
        print(json.dumps(cases,ensure_ascii=True,indent=2))
        return
    from psycopg.conninfo import make_conninfo
    from backend.config import Settings
    from backend.repository import Repository
    from backend.embeddings import create_embedder
    from backend.generation import Generator
    from backend.service import ChatService
    settings=Settings(_env_file=ROOT/'.env.staging')
    if settings.app_env!='staging':
        raise SystemExit('Only read-only staging sources are allowed.')
    settings=settings.model_copy(update={'database_url':make_conninfo(settings.database_url,
        options='-c default_transaction_read_only=on -c statement_timeout=20000 -c lock_timeout=5000',
        connect_timeout='12',keepalives='1',keepalives_idle='10',keepalives_interval='5',
        keepalives_count='2',tcp_user_timeout='20000')})
    repo=Repository(settings)
    engine=ChatService(settings,repo,create_embedder(settings),Generator(settings,'groq'),Generator(settings,'nvidia'))
    output=ROOT/'planning/category-assessment'
    output.mkdir(exist_ok=True,parents=True)
    report={'checked_at':datetime.now(timezone.utc).isoformat(), 'code_sha256':hashlib.sha256(
        b''.join(p.read_bytes() for p in sorted((ROOT/'backend').glob('*.py')))).hexdigest(),
        'scope':'Local code, real configured providers and read-only active staging evidence; synthetic conversations only.',
        'review':'Development contract checks, not independent legal review or untouched holdout results.',
        'expected_cases':len(cases),'results':[], 'complete':False, 'passed':0}
    suffix='all' if not args.case else '-'.join(args.case)
    destination=output/f'live-{suffix}.json'
    destination.write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    try:
        for case in cases:
            print(json.dumps({'started':case['id']}),flush=True)
            rows=[]
            turns=[]
            try:
                first,answer,_=run_turn(engine,case['question'],rows,language='auto')
                turns.append(first)
                if answer.status=='clarification':
                    # Preserve the actual questionnaire as a failure signal for
                    # these fully described scenarios, rather than faking replies.
                    checks={'no_unnecessary_intake':False}
                else:
                    later,answer,_=run_turn(engine,case['followup'],rows,language='auto')
                    turns.append(later)
                    checks={'no_unnecessary_intake':answer.status!='clarification',
                        'context_retained':case['name'].casefold() in later['resolved_question'].casefold(),
                        'use_retained':later['facts']['intended_use']==case['use'],
                        'basis_retained':later['facts']['formulation_basis']==case['basis'],
                        'no_provider_outage':all(t['status']!='unavailable' for t in turns)}
                if case['id']=='unfamiliar-hinglish':
                    checks['hinglish_preserved']=answer.language=='hi-Latn'
                result={'case':case['id'],'checks':checks,'passed':all(checks.values()),'turns':turns}
            except Exception as error:
                result={'case':case['id'],'passed':False,'error_type':type(error).__name__,'turns':turns}
            report['results'].append(result)
            report['passed']=sum(r['passed'] for r in report['results'])
            report['complete']=len(report['results'])==len(cases)
            destination.write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
            print(json.dumps({k:v for k,v in result.items() if k!='turns'},ensure_ascii=True),flush=True)
    finally:
        repo.close()
    if not report['complete'] or not all(r['passed'] for r in report['results']):
        raise SystemExit(1)


if __name__=='__main__':
    main()
