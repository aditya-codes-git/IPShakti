"""First-batch contracts: retain user intent without weakening source verification."""
from uuid import uuid4

import pytest
from fastapi import HTTPException

from backend.clarifications import resolve_reply
from backend.dialogue import PlannedQuestion, respond
from backend.models import ChatRequest, ProductFacts
from tests.test_chat_memory import repeated_plan, saved
from tests.test_dialogue import decision, history, service
from tests.test_product_clarification_context import pending_product, product_reply, products


def test_first_turn_does_not_ask_facts_already_explicit_in_question():
    plan = decision('clarify', related=None, question='', message='')
    plan.questions = [
        PlannedQuestion(id='purpose', question='What will you sell it as?', options=['Food', 'Medicine']),
        PlannedQuestion(id='claims', question='Will you make therapeutic claims?', options=['Yes', 'No']),
        PlannedQuestion(id='basis', question='Is its recipe from an Ayurvedic book?', options=['Yes', 'No']),
    ]
    pipeline = service(plan)
    answer, payload, _ = respond(pipeline, ChatRequest(question=
        'I make Gulkand and want to sell it as food with no health claims. Which category applies?'), [])
    assert payload.facts.intended_use == 'food'
    assert payload.facts.therapeutic_claims == 'no'
    assert [question.id for question in answer.clarification_questions] == ['basis']


def test_first_turn_outage_uses_explicit_facts_before_constructing_questions():
    pipeline = service(repeated_plan())
    pipeline.dialogue_interpreter.decide.side_effect = ValueError('Planner unavailable')
    answer, payload, _ = respond(pipeline, ChatRequest(question=
        'I make a herbal drink and sell it as food with no health claims. Which category applies?'), [])
    assert [q.id for q in answer.clarification_questions] == ['basis']
    assert payload.facts.intended_use == 'food' and payload.facts.therapeutic_claims == 'no'


def test_planner_outage_does_not_reask_answered_recipe_or_lose_parent_task():
    parent = pending_product(products()[0])
    pipeline = service(decision(), parent)
    reply = product_reply(parent)
    answer, _, _ = respond(pipeline, reply, [parent])
    completed = saved(reply, answer)
    pipeline.dialogue_interpreter.decide.side_effect = ValueError('Planner unavailable')
    answer, payload, snapshot = respond(pipeline, ChatRequest(question=
        'Which category does it fall under?'), [completed, parent])
    assert answer.status == 'answered'
    assert not answer.clarification_questions
    assert payload.facts == ProductFacts(intended_use='food', therapeutic_claims='no')
    assert parent['question'] in payload.question
    assert snapshot['memory']['answered']


def test_valid_plan_without_reference_cannot_reopen_completed_product_intake():
    parent = pending_product(products()[0])
    pipeline = service(decision(), parent)
    reply = product_reply(parent)
    answer, _, _ = respond(pipeline, reply, [parent])
    completed = saved(reply, answer)
    pipeline.dialogue_interpreter.decide.return_value = (repeated_plan(), None, {})
    answer, payload, _ = respond(pipeline, ChatRequest(question='Which category is it?'), [completed,parent])
    assert answer.status == 'answered' and not answer.clarification_questions
    assert payload.facts.intended_use == 'food'
    assert parent['question'] in payload.question


@pytest.mark.parametrize('kind', ['legal', 'clarify'])
def test_live_packet_followup_keeps_product_when_planner_omits_reference(kind):
    parent = pending_product(products()[0])
    pipeline = service(decision(), parent)
    reply = product_reply(parent)
    answer, _, _ = respond(pipeline, reply, [parent])
    completed = saved(reply, answer)
    plan = repeated_plan() if kind == 'clarify' else decision(question=
        'What is the regulatory definition of printing a packet for an Ayurveda Aahara product in India?')
    pipeline.dialogue_interpreter.decide.return_value = (plan, None, {})
    answer, payload, _ = respond(pipeline, ChatRequest(question='What should I check before printing the packet?'), [completed,parent])
    assert answer.status == 'answered' and not answer.clarification_questions
    assert payload.facts.intended_use == 'food'
    assert parent['question'] in payload.question
    assert 'regulatory definition of printing' not in payload.question


def test_answered_form_question_is_not_repeated_under_a_new_id_or_wording():
    from backend.conversation_memory import missing_questions
    answered = [{'field':'product_form', 'question':'What form does your product take?', 'answer':'Powder'}]
    questions = [PlannedQuestion(id='description', question='What form is the product in?', options=['Powder', 'Oil'])]
    assert missing_questions(questions, ProductFacts(), answered) == []


def test_reply_uses_owned_context_facts_when_answer_facts_are_empty():
    parent = pending_product(products()[0])
    parent['answer']['context'] = {'facts': ProductFacts(intended_use='food', therapeutic_claims='no').model_dump()}
    parent['answer']['clarification_questions'] = [
        {'id':'basis', 'question':'Is its recipe from an Ayurvedic book?', 'options':['Yes','No']}]
    reply = ChatRequest(question='Product details supplied', clarification_reply={
        'turn_id':parent['id'], 'answers':[{'question_id':'basis','answer':'Not sure'}]})
    resolved, _ = resolve_reply(reply, [parent])
    assert resolved.facts == ProductFacts(intended_use='food', therapeutic_claims='no')


def test_consumed_clarification_cannot_be_resubmitted_as_a_new_turn():
    parent = pending_product(products()[0])
    pipeline = service(decision(), parent)
    reply = product_reply(parent)
    answer, _, _ = respond(pipeline, reply, [parent])
    completed = saved(reply, answer)
    with pytest.raises(HTTPException) as exc:
        resolve_reply(product_reply(parent), [completed, parent])
    assert exc.value.status_code == 409


def test_same_saved_turn_can_retry_its_own_clarification_submission():
    from backend.conversations import SavedTurnRequest
    parent = pending_product(products()[0])
    pipeline = service(decision(), parent)
    reply = SavedTurnRequest(id=uuid4(), **product_reply(parent).model_dump())
    answer, _, _ = respond(pipeline, reply, [parent])
    completed = saved(reply, answer)
    resolved, _ = resolve_reply(reply, [completed, parent])
    assert resolved.facts.intended_use == 'food'


def test_new_product_does_not_reuse_outage_fallback_facts():
    root = history('I make Gulkand and sell it as food with no health claims.')
    pipeline = service(repeated_plan(), root)
    pipeline.dialogue_interpreter.decide.side_effect = ValueError('Planner unavailable')
    answer, payload, snapshot = respond(pipeline, ChatRequest(question=
        'My new product is a skin cream. Which category is it?'), [root])
    assert answer.status == 'clarification'
    assert payload.facts.intended_use == 'unknown'
    assert snapshot['memory']['answered'] == []


def test_retry_with_same_turn_id_cannot_replace_completed_clarification_answers():
    from backend.conversations import SavedTurnRequest
    parent = pending_product(products()[0])
    pipeline = service(decision(), parent)
    reply = SavedTurnRequest(id=uuid4(), **product_reply(parent).model_dump())
    answer, _, _ = respond(pipeline, reply, [parent])
    completed = saved(reply, answer)
    changed = reply.model_copy(update={'clarification_reply':product_reply(parent, ('Medicine','Not sure','Yes')).clarification_reply})
    with pytest.raises(HTTPException) as exc:
        resolve_reply(changed, [completed, parent])
    assert exc.value.status_code == 409


def test_explicit_unknown_correction_clears_old_confirmed_recipe_basis():
    root = history('I make Gulkand and sell it as food with no health claims.')
    root['facts'] = ProductFacts(intended_use='food', therapeutic_claims='no', formulation_basis='authoritative_unchanged').model_dump()
    pipeline = service(decision(question='Explain the recipe requirements for Ayurveda Aahara.'), root)
    request = ChatRequest(question="Actually I don't know whether my recipe is from an Ayurvedic book.")
    answer, payload, snapshot = respond(pipeline, request, [root])
    assert payload.facts.formulation_basis == 'unknown'
    assert snapshot['fact_provenance']['formulation_basis']['source'] == 'explicit_user_uncertainty'
    assert snapshot['corrections'][-1]['before'] == 'authoritative_unchanged'
    later = saved(request, answer)
    pipeline.dialogue_interpreter.decide.return_value = (repeated_plan(), later, {})
    answer, payload, _ = respond(pipeline, ChatRequest(question='Which category is it?'), [later,root])
    assert all(q.id != 'basis' for q in answer.clarification_questions)
    assert payload.facts.formulation_basis == 'unknown'


@pytest.mark.parametrize('question', [
    'Why is an unknown recipe a problem?',
    "Suppose I don't know whether the recipe is from a book. What are the general rules?",
])
def test_general_uncertainty_discussion_does_not_change_product_facts(question):
    root = history('I make Gulkand and sell it as food.')
    root['facts'] = ProductFacts(intended_use='food', formulation_basis='new').model_dump()
    pipeline = service(decision(question='Explain the recipe requirements for Ayurveda Aahara.'), root)
    _, payload, snapshot = respond(pipeline, ChatRequest(question=question), [root])
    assert payload.facts.formulation_basis == 'new'
    assert not snapshot['memory']['answered']


@pytest.mark.parametrize('text', [
    'An Ayurvedic product intended for skin care may be classified as a cosmetic if its ingredients are not in authoritative books.',
    'The product may qualify as an Ayurvedic drug regardless of intended use for skin or hair care.',
    'The product is a phytopharmaceutical.',
])
def test_live_category_overreach_cannot_borrow_a_drug_definition(text):
    from backend.models import Evidence, GeneratedAnswer, GeneratedClaim
    from backend.verification import verify
    quote = 'A drug intended for treatment is manufactured in accordance with the formulae in authoritative books.'
    source = Evidence(id='drug', title='Synthetic drug definition', locator='Section 3(a)', text=quote,
        url='https://example.test/definition', jurisdiction='India', version='fixture', checked_on='2026-12-12')
    claims, errors = verify(GeneratedAnswer(claims=[GeneratedClaim(text=text, evidence_ids=['drug'], supporting_quote=quote)]), [source])
    assert not claims and errors
