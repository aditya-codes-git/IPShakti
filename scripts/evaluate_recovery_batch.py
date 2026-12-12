"""Opt-in live regression against local code and read-only staging sources.

Synthetic conversations remain in memory. Nothing is deployed or written to the
database. Engineering/relevance checks do not establish independent legal accuracy.
"""
import argparse
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import random
import re
import sys
from time import perf_counter
from uuid import uuid4

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

SEED = 20261212
POOL = {
    'food': [
        ('Amla drink', 'amla fruit and water', 'food'),
        ('Herbal tea', 'ginger and tulsi', 'food'),
        ('Cumin drink', 'cumin and water', 'food'),
        ('Rice porridge', 'rice and water', 'food'),
    ],
    'cosmetic': [
        ('Aloe skin gel', 'aloe vera gel', 'cosmetic'),
        ('Herbal hair oil', 'coconut oil and hibiscus', 'cosmetic'),
        ('Rose face cream', 'rose extract in a cream base', 'cosmetic'),
    ],
    'book_recipe': [
        ('Triphala powder', 'amla, haritaki and bibhitaki', 'medicine'),
        ('Traditional digestive powder', 'ginger and other herbs', 'medicine'),
    ],
    'changed_recipe': [
        ('Modified herbal tonic', 'herbs in a changed book recipe', 'medicine'),
        ('Modified digestive tablets', 'a changed traditional herbal blend', 'medicine'),
    ],
    'new_recipe': [
        ('New herbal capsules', 'a new blend of botanical extracts', 'medicine'),
        ('New herbal syrup', 'a new herbal formulation', 'medicine'),
        ('New herbal powder', 'a new botanical mixture', 'medicine'),
    ],
    'fraction': [
        ('Purified botanical fraction', 'a purified botanical fraction', 'medicine'),
        ('Standardised botanical fraction', 'a standardised purified plant fraction', 'medicine'),
    ],
}


def selected_cases():
    rng = random.Random(SEED)
    cases = [{'id':'gulkand', 'name':'Gulkand', 'ingredients':'rose petals and sugar',
              'use':'food', 'basis':'Not sure', 'stratum':'food'}]
    counts = {'food':2, 'cosmetic':2, 'book_recipe':1, 'changed_recipe':1, 'new_recipe':2, 'fraction':1}
    bases = {'food':'Not sure', 'cosmetic':'New recipe', 'book_recipe':'Unchanged book recipe',
             'changed_recipe':'Changed book recipe', 'new_recipe':'New recipe', 'fraction':'Purified fraction'}
    for group, count in counts.items():
        for name, ingredients, use in rng.sample(POOL[group], count):
            cases.append({'id':re.sub(r'[^a-z0-9]+', '-', name.lower()).strip('-'), 'name':name,
                'ingredients':ingredients, 'use':use, 'basis':bases[group], 'stratum':group})
    return cases


def question_for(case):
    if case['use'] == 'food':
        return (f"I make {case['name']} from {case['ingredients']} and want to sell it as food. "
                'What should I check before calling it Ayurveda Aahara?')
    purpose = 'skin or hair care' if case['use'] == 'cosmetic' else 'medicinal use'
    return (f"I make an Ayurvedic product called {case['name']} containing {case['ingredients']} "
            f'for {purpose}. Which regulatory category might apply, and what still needs checking?')


def unrelated_medicine_definition(text):
    # Oral/parenteral warnings are legitimate food-label provisions. Reject an
    # unrelated drug definition, not any appearance of a medical word.
    return bool(re.search(r'^\s*["“]?(?:patent\s+or\s+proprietary\s+(?:Ayurvedic\s+)?medicine|'
        r'an?\s+Ayurvedic.{0,25}drug)\b.{0,20}(?:means|is defined)', text, re.I))


def answer_question(question, case):
    from backend.conversation_memory import question_field
    field = question_field(question)
    if field == 'formulation_basis':
        return case['basis']
    if field == 'therapeutic_claims':
        return 'No' if case['use'] != 'medicine' else 'Yes'
    if field == 'intended_use':
        return {'food':'Food', 'cosmetic':'Skin or hair care', 'medicine':'Medicine'}[case['use']]
    if field == 'product_form':
        return case['name']
    return 'Not sure'


def run_turn(pipeline, question, rows, *, reply=None, language='en'):
    from backend.conversations import SavedTurnRequest
    from backend.telemetry import trace_request
    request = SavedTurnRequest(id=uuid4(), question=question, language=language, clarification_reply=reply)
    started = perf_counter()
    with trace_request() as trace:
        answer, payload, snapshot = pipeline.respond(request, rows)
    rows.insert(0, {'id':request.id, 'question':request.question, 'facts':request.facts.model_dump(),
        'jurisdiction':request.jurisdiction, 'legal_as_of':request.legal_as_of,
        'input_type':'text', 'answer':answer.model_dump(mode='json')})
    return {'question':question, 'status':answer.status, 'resolved_question':payload.question,
        'facts':payload.facts.model_dump(), 'answer':answer.model_dump(mode='json'),
        'seconds':round(perf_counter()-started, 2), 'provider_usage':trace.providers}, answer, snapshot


def run_case(pipeline, case):
    original = question_for(case)
    rows, turns = [], []
    turn, answer, _ = run_turn(pipeline, original, rows)
    turns.append(turn)
    if answer.status == 'clarification':
        parent = rows[0]
        replies = [{'question_id':q.id, 'answer':answer_question(q, case)} for q in answer.clarification_questions]
        turn, answer, _ = run_turn(pipeline, 'Product details supplied', rows,
            reply={'turn_id':parent['id'], 'answers':replies})
        turns.append(turn)
    # Exercise a real follow-up using server-restored facts and no client facts.
    followup = ('What should I check before printing the packet?' if case['use']=='food'
                else 'Explain that in simple words.')
    turn, answer, snapshot = run_turn(pipeline, followup, rows)
    turns.append(turn)
    final_text = ' '.join(c.text for c in answer.claims)
    substantive = [t for t in turns if t['status'] != 'clarification']
    checks = {
        'parent_task_retained':all(case['name'].casefold() in t['resolved_question'].casefold() for t in substantive),
        'no_question_loop':all(t['status'] != 'clarification' for t in turns[1:]),
        'no_provider_or_database_failure':all(t['status'] != 'unavailable' for t in turns),
        'uncertainty_not_upgraded':case['basis'] != 'Not sure' or turn['facts']['formulation_basis']=='unknown',
        'no_unrelated_medicine_definition':case['use']!='food' or not any(
            unrelated_medicine_definition(claim['text']) for t in substantive for claim in t['answer']['claims']),
        'citations_present_for_answered_claims':all(
            bool(t['answer']['claims']) and all(c['evidence_ids'] for c in t['answer']['claims'])
            for t in substantive if t['status']=='answered'),
    }
    if case['use']=='food':
        checks['food_intent_retained'] = turn['facts']['intended_use']=='food'
    # An honest evidence gap may pass continuity checks, but is not an answered task.
    return {'case':case['id'], 'product':case['name'], 'stratum':case['stratum'], 'checks':checks,
        'passed':all(checks.values()), 'answered_task':answer.status=='answered' and bool(answer.claims),
        'final_status':answer.status, 'remembered_answers':snapshot['memory']['answered'], 'turns':turns}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--run', action='store_true', help='Opt in to real provider calls and read-only staging retrieval.')
    parser.add_argument('--case', action='append', default=[])
    parser.add_argument('--chain', action='store_true', help='Also run the exact four-turn reported general-question chain.')
    parser.add_argument('--workers', type=int, choices=(1, 2), default=2,
        help='Bounded product concurrency; turns within each conversation stay sequential.')
    args = parser.parse_args()
    cases = selected_cases()
    if args.case:
        unknown = set(args.case)-{c['id'] for c in cases}
        if unknown:
            parser.error('Unknown case: '+', '.join(sorted(unknown)))
        cases = [c for c in cases if c['id'] in args.case]
    if not args.run:
        print(json.dumps({'seed':SEED, 'cases':cases}, ensure_ascii=False, indent=2))
        return
    from psycopg.conninfo import make_conninfo
    from backend.config import Settings
    from backend.embeddings import create_embedder
    from backend.generation import Generator
    from backend.repository import Repository
    from backend.service import ChatService
    settings = Settings(_env_file=ROOT/'.env.staging')
    if settings.app_env != 'staging':
        raise SystemExit('This evaluator requires staging configuration; production is forbidden.')
    settings = settings.model_copy(update={'database_url':make_conninfo(settings.database_url,
        options='-c default_transaction_read_only=on', connect_timeout='12')})
    destination = ROOT/'planning/recovery-batch'
    destination.mkdir(exist_ok=True)
    manifest = {'seed':SEED, 'pool':POOL, 'selected':selected_cases(),
        'basis':'Synthetic user descriptions, not independently verified legal classifications.'}
    (destination/'sample.json').write_text(json.dumps(manifest, ensure_ascii=False, indent=2)+'\n', encoding='utf-8')
    paths = sorted((ROOT/'backend').glob('*.py'))
    fingerprint = hashlib.sha256(b''.join(p.name.encode()+p.read_bytes() for p in paths)).hexdigest()
    report = {'checked_at':datetime.now(timezone.utc).isoformat(), 'seed':SEED, 'code_sha256':fingerprint,
        'environment':'local code, real configured providers and read-only staging sources',
        'writes':'No database writes, saved user conversations or deployment; synthetic turns only.',
        'review':'Engineering/relevance checks only; no independent legal or native-language review.',
        'config':{key:getattr(settings,key) for key in ('corpus_release','retrieval_policy','knowledge_extra_release','embedding_backend')},
        'expected_cases':len(cases), 'results':[], 'chain':[]}
    def checkpoint():
        report['passed']=sum(r['passed'] for r in report['results'])
        report['answered_tasks']=sum(r['answered_task'] for r in report['results'])
        report['complete']=len(report['results'])==len(cases) and (not args.chain or len(report['chain'])==4)
        suffix = 'all' if not args.case else '-'.join(args.case)
        (destination/f'live-{suffix}.json').write_text(json.dumps(report, ensure_ascii=False, indent=2)+'\n', encoding='utf-8')
    repository = Repository(settings)
    pipeline = ChatService(settings, repository, create_embedder(settings), Generator(settings, 'groq'),
        Generator(settings, 'nvidia'), fallback_only_capacity=True)
    try:
        checkpoint()
        def evaluate(case):
            try:
                return run_case(pipeline, case)
            except Exception as error:
                return {'case':case['id'], 'passed':False, 'answered_task':False, 'error_type':type(error).__name__}
        with ThreadPoolExecutor(max_workers=args.workers) as pool:
            futures = [pool.submit(evaluate, case) for case in cases]
            for future in as_completed(futures):
                result = future.result()
                report['results'].append(result)
                checkpoint()
                print(json.dumps({k:v for k,v in result.items() if k not in ('turns','remembered_answers')}, ensure_ascii=False), flush=True)
        if args.chain:
            rows = []
            for question in ['What is Ayurveda Aahara?', 'What is the significance of it?',
                             'How is it different from Ayurvedic medicine?', 'Explain that in simple words.']:
                turn, answer, _ = run_turn(pipeline, question, rows)
                turn['passed'] = answer.status=='answered' and bool(answer.claims) and not answer.clarification_questions
                report['chain'].append(turn)
                checkpoint()
                print(json.dumps({'chain_question':question, 'passed':turn['passed'], 'status':answer.status}), flush=True)
    finally:
        repository.close()
    if not report['complete'] or not all(r['passed'] for r in report['results']) or any(not t['passed'] for t in report['chain']):
        raise SystemExit(1)


if __name__ == '__main__':
    main()
