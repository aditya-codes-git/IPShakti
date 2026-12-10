"""Regression: completing product questions must continue the owned user request."""
import json
from pathlib import Path
import random
from unittest.mock import Mock

import httpx
import pytest

from backend.dialogue import respond
from backend.models import ChatRequest,ClarificationQuestion,ProductFacts
from tests.test_dialogue import history,service,decision


def products():
    manifest=json.loads((Path(__file__).resolve().parents[1]/'planning/aahara-2025/candidates.json').read_text(encoding='utf-8'))
    recipes=[r for r in manifest['records'] if r.get('recipe_id')]
    gulkand=next(r for r in recipes if r['recipe_id']=='05.1')
    return [gulkand,*random.Random(20261210).sample([r for r in recipes if r!=gulkand],9)]


def pending_product(product):
    name=product['name'].split(' (')[0]
    text=(f'I make {name} and want to sell it as food. What should I check before calling it Ayurveda Aahara?'
        if product['recipe_id']!='05.1' else
        'I make Gulkand from rose petals and sugar and want to sell it as food. What should I check before calling it Ayurveda Aahara?')
    row=history(text)
    questions=[ClarificationQuestion(id='q1',question=f'What is the intended use of your {name}?',options=['Food','Medicine']),
        ClarificationQuestion(id='q2',question='Is the recipe based on a recognized Ayurvedic text or a new formulation?',options=['Recognized text','New formulation']),
        ClarificationQuestion(id='q3',question='Do you intend to make any therapeutic or health claims?',options=['Yes','No'])]
    row['answer'].update(status='clarification',language='en',facts_used=ProductFacts().model_dump(),
        clarification_questions=[q.model_dump() for q in questions],claims=[],message='A few details will help.')
    return row


def product_reply(row,answers=('Food','Not sure','No')):
    return ChatRequest(question='Product details supplied',clarification_reply={'turn_id':row['id'],
        'answers':[{'question_id':f'q{i+1}','answer':answer} for i,answer in enumerate(answers)]})


@pytest.mark.parametrize('product',products(),ids=lambda p:p['name'])
def test_original_product_and_intent_survive_even_a_medicine_definition_rewrite(product):
    row=pending_product(product)
    pipeline=service(decision('legal','h0','Define patent or proprietary Ayurvedic medicine.',''),row)
    result,payload,snapshot=respond(pipeline,product_reply(row),[row])
    assert row['question'] in payload.question
    assert 'Not sure' in payload.question
    assert payload.facts==ProductFacts(intended_use='food',formulation_basis='unknown',therapeutic_claims='no')
    assert snapshot['clarification']['turn_id']==str(row['id'])
    assert pipeline.chat.call_args.kwargs['subject_question']==row['question']
    assert 'patent or proprietary' not in payload.question.lower()
    assert result.status=='answered'


def test_clarification_does_not_need_another_planner_call_or_its_fallback():
    row=pending_product(products()[0]);pipeline=service(decision(),row)
    pipeline.dialogue_interpreter.decide.side_effect=httpx.ReadTimeout('planner unavailable')
    _,payload,_=respond(pipeline,product_reply(row),[row])
    assert row['question'] in payload.question
    pipeline.dialogue_interpreter.decide.assert_not_called()


def test_submitted_uncertainty_remains_unknown_and_never_implies_a_book_recipe():
    row=pending_product(products()[0]);pipeline=service(decision(),row)
    _,payload,_=respond(pipeline,product_reply(row,('Food','Not sure','Not sure')),[row])
    assert payload.facts.formulation_basis=='unknown' and payload.facts.therapeutic_claims=='unknown'


def test_oversized_original_plus_details_fails_closed_instead_of_using_only_the_form():
    row=pending_product(products()[0]);row['question']='Gulkand food question '+('x'*2700)
    pipeline=service(decision(),row)
    request=product_reply(row,('Food','Not sure '+('x'*200),'No'))
    answer,_,_=respond(pipeline,request,[row])
    assert answer.status=='abstained' and answer.routing['failure_stage']=='clarification_context_length'
    pipeline.chat.assert_not_called()


def test_original_food_subject_does_not_pick_up_a_medicine_question_label():
    from backend.classification import route_topics
    row=pending_product(products()[0])
    row['answer']['clarification_questions'][1]['question']='Is this based on an Ayurvedic medicine recipe in an authoritative text?'
    pipeline=service(decision(),row)
    _,payload,_=respond(pipeline,product_reply(row),[row])
    subject=pipeline.chat.call_args.kwargs['subject_question']
    assert 'Ayurvedic medicine' in payload.question
    assert route_topics(subject,'India',True)==['food']


def test_specific_recipe_claim_cannot_cite_only_the_order_announcing_the_list():
    from backend.models import Evidence,GeneratedAnswer,GeneratedClaim
    from backend.verification import verify
    text='The Authority provides Category A Ayurveda Aahara entries in the enclosed list.'
    order=Evidence(id='order',title='FSSAI',locator='Order paragraph 2',text=text,
        url='https://www.fssai.gov.in/example.pdf',jurisdiction='India',version='test',checked_on='2026-12-10')
    claim=GeneratedClaim(text='The list includes Recipe 10.1 Kwathika with defined ingredients.',evidence_ids=['order'],supporting_quote=text)
    claims,errors=verify(GeneratedAnswer(claims=[claim]),[order])
    assert not claims and errors


def test_new_named_product_does_not_inherit_a_bad_planners_old_medicine_reference():
    row=pending_product(products()[0]);old=history('What does patent or proprietary medicine mean?')
    plan=decision('clarify','h0','','')
    from backend.dialogue import PlannedQuestion
    plan.questions=[PlannedQuestion(**question) for question in row['answer']['clarification_questions']]
    pipeline=service(plan,old)
    first,_,_=respond(pipeline,ChatRequest(question=row['question']),[old])
    assert first.context['subject_question']==row['question']
