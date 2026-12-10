"""Ten-product regression with real retrieval/providers and simulated owned turns.

No user conversations are written. Gulkand reproduces the reported prompt;
nine other entries are selected with a fixed random seed before execution.
Each case completes a saved clarification contract, not a standalone RAG call.
"""
from concurrent.futures import ThreadPoolExecutor,as_completed
import json
from pathlib import Path
import random
import re
import sys
from time import perf_counter
from uuid import uuid4

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from backend.config import Settings
from backend.embeddings import CloudflareEmbedder
from backend.generation import Generator
from backend.models import ClarificationQuestion,ProductFacts
from backend.conversations import SavedTurnRequest
from backend.repository import Repository
from backend.service import ChatService


def selected_products():
    manifest=json.loads((ROOT/'planning/aahara-2025/candidates.json').read_text(encoding='utf-8'))
    recipes=[r for r in manifest['records'] if r.get('recipe_id')]
    gulkand=next(r for r in recipes if r['recipe_id']=='05.1')
    return [gulkand,*random.Random(20261210).sample([r for r in recipes if r!=gulkand],9)]


def answer_to(question,name):
    text=question.question.casefold()
    if re.search(r'recipe|formulation|authoritative|recognized.*text',text):return 'Not sure'
    if re.search(r'claim|treat|prevent',text):return 'No'
    if re.search(r'use|purpose|type.*product|food|medicine',text):return 'Food'
    if re.search(r'form|describe|description',text):return name
    return 'Not sure'


def check(product):
    started=perf_counter();settings=Settings(_env_file=ROOT/'.env.staging');repository=Repository(settings)
    pipeline=ChatService(settings,repository,CloudflareEmbedder(settings),Generator(settings),
        fallback_generator=Generator(settings,provider='nvidia'))
    name=product['name'].split(' (')[0]
    original=(f'I make {name} and want to sell it as food. What should I check before calling it Ayurveda Aahara?'
        if product['recipe_id']!='05.1' else
        'I make Gulkand from rose petals and sugar and want to sell it as food. What should I check before calling it Ayurveda Aahara?')
    first_request=SavedTurnRequest(id=uuid4(),question=original,language='en')
    try:
        first,_,_=pipeline.respond(first_request,[])
        questions=first.clarification_questions
        simulated_form=first.status!='clarification' or not questions
        if simulated_form:
            # Exercise the exact submitted-details contract even if the natural
            # first turn already answered without needing questions.
            questions=[ClarificationQuestion(id='purpose',question=f'What is the intended use of {name}?'),
                ClarificationQuestion(id='basis',question='Is its recipe based on a recognized Ayurvedic text or a new formulation?'),
                ClarificationQuestion(id='claims',question='Do you intend to make therapeutic or health claims?')]
        parent_answer=first.model_dump(mode='json')
        parent_answer.update(status='clarification',clarification_questions=[q.model_dump() for q in questions])
        row={'id':first_request.id,'question':original,'jurisdiction':'India','legal_as_of':None,
            'input_type':'text','facts':first_request.facts.model_dump(),'answer':parent_answer}
        answers=[{'question_id':q.id,'answer':answer_to(q,name)} for q in questions]
        request=SavedTurnRequest(id=uuid4(),question='Product details supplied',language='en',
            clarification_reply={'turn_id':first_request.id,'answers':answers})
        result,payload,snapshot=pipeline.respond(request,[row])
        claim_text=' '.join(c.text for c in result.claims)
        expected='knowledge-'+product['id']
        checks={'original_question_retained':original in payload.question,
            'owned_parent_retained':snapshot.get('clarification',{}).get('turn_id')==str(first_request.id),
            'food_intent_retained':payload.facts.intended_use=='food',
            'no_unrelated_medicine_definition':not re.search(r'patent\s+or\s+proprietary|parenteral',claim_text,re.I),
            'named_recipe_cited':any(e.id==expected for e in result.evidence),
            'answer_generated':result.status=='answered' and bool(result.claims),
            'no_question_loop':result.status!='clarification'}
        return {'recipe_id':product['recipe_id'],'product':product['name'],'original_question':original,
            'first_status':first.status,'simulated_regression_form':simulated_form,'answers':answers,
            'status':result.status,'checks':checks,'passed':all(checks.values()),
            'resolved_question':payload.question,'resolved_facts':payload.facts.model_dump(),
            'claims':[c.model_dump(mode='json') for c in result.claims],
            'source_locators':[e.locator for e in result.evidence],'routing':result.routing,
            'seconds':round(perf_counter()-started,2)}
    except Exception as error:
        return {'recipe_id':product['recipe_id'],'product':product['name'],'passed':False,
            'error_type':type(error).__name__,'seconds':round(perf_counter()-started,2)}
    finally:repository.close()


def main():
    destination=ROOT/'planning/product-context';destination.mkdir(exist_ok=True)
    chosen=selected_products();results=[]
    with ThreadPoolExecutor(max_workers=2) as pool:
        futures=[pool.submit(check,product) for product in chosen]
        for future in as_completed(futures):
            result=future.result();results.append(result)
            print(json.dumps({key:result.get(key) for key in ('recipe_id','product','passed','status','checks','error_type','seconds')}),flush=True)
            report={'seed':20261210,'environment':'staging','real_retrieval_and_generation':True,
                'saved_turns':'simulated owned rows; no user data written','results':results,
                'passed':sum(r['passed'] for r in results),'total':10}
            (destination/'ten-products.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    if len(results)!=10 or not all(r['passed'] for r in results):raise SystemExit(1)


if __name__=='__main__':main()
