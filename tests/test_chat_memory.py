"""Conversation continuity regressions. Provider mocks test contracts, not legal accuracy."""
from uuid import uuid4
from unittest.mock import Mock
import json
import pytest

from backend.config import Settings
from backend.dialogue import respond, DialogueInterpreter, PlannedQuestion
from backend.models import ChatRequest, ProductFacts
from backend.conversation_memory import planner_state, explanatory_followup
from backend.conversation_context import resolve_context
from tests.test_dialogue import history, service, decision, envelope
from tests.test_product_clarification_context import products, pending_product, product_reply


def saved(request, answer):
    return {**history(request.question), 'facts': request.facts.model_dump(),
        'id': getattr(request, 'id', None) or uuid4(), 'answer': answer.model_dump(mode='json')}


def repeated_plan():
    plan = decision('clarify', question='', message='')
    plan.questions = [PlannedQuestion(id='basis', question='Is the recipe based on an Ayurvedic book?',
        options=['Book recipe', 'New recipe'])]
    return plan


@pytest.mark.parametrize('question', [
    'what is the significance of it?', 'Why does it matter?', 'What is its purpose?',
    'Iska matlab simple words mein samjhao', 'Iski importance kya hai?',
])
def test_explanations_use_owned_subject_without_a_confirmation_form(question):
    root = history('What is Ayurveda Aahara?')
    plan = decision('clarify', question='', message='')
    plan.questions = [PlannedQuestion(id='confirm', question='Are you asking about Ayurveda Aahara?', options=['Yes', 'No'])]
    pipeline = service(plan, root)
    answer, payload, snapshot = respond(pipeline, ChatRequest(question=question), [root])
    assert answer.status == 'answered' and not answer.clarification_questions
    assert 'Ayurveda Aahara' in payload.question and question in payload.question
    assert snapshot['memory']['subject'] == root['question']
    assert 'regulatory term is distinct' not in payload.question
    pipeline.chat.assert_called_once()


def test_same_subject_can_survive_planner_outage_but_ambiguity_cannot():
    root = history('What is Ayurveda Aahara?')
    pipeline = service(decision()); pipeline.dialogue_interpreter.decide.side_effect = ValueError('Invalid plan')
    answer, payload, _ = respond(pipeline, ChatRequest(question='what is the significance of it?'), [root])
    assert answer.status == 'answered' and 'Ayurveda Aahara' in payload.question
    assert answer.routing['dialogue_fallback'] == 'owned_subject_verified_retrieval'
    ambiguous = history('Compare Ayurveda Aahara versus Ayurvedic medicines.')
    pipeline.chat.reset_mock()
    answer, _, _ = respond(pipeline, ChatRequest(question='what is the significance of it?'), [ambiguous])
    assert answer.status == 'unavailable'
    pipeline.chat.assert_not_called()


@pytest.mark.parametrize('product', products(), ids=lambda p: p['name'])
def test_ten_products_do_not_repeat_answered_unknown_or_lose_food_context(product):
    parent = pending_product(product)
    pipeline = service(decision(), parent)
    reply = product_reply(parent)
    answer, _, _ = respond(pipeline, reply, [parent])
    completed = saved(reply, answer)
    assert completed['answer']['context']['memory']['answered']
    pipeline.dialogue_interpreter.decide.return_value = (repeated_plan(), parent, {'provider':'fake'})
    # A reload may submit default facts. The server must restore its owned facts.
    answer, payload, snapshot = respond(pipeline, ChatRequest(question='What should I check before printing the packet?'), [completed, parent])
    assert answer.status == 'answered' and not answer.clarification_questions
    assert payload.facts.intended_use == 'food' and payload.facts.therapeutic_claims == 'no'
    assert payload.facts.formulation_basis == 'unknown'
    assert parent['question'] in payload.question
    assert 'patent or proprietary' not in payload.question.lower()
    assert next(item for item in snapshot['memory']['answered'] if item['field']=='formulation_basis')['answer'] == 'Not sure'


def test_generic_explanation_cannot_erase_known_product_facts():
    root = history('I make Gulkand and sell it as food with no health claims.')
    root['facts'] = ProductFacts(intended_use='food', therapeutic_claims='no').model_dump()
    pipeline = service(decision(question='Explain the applicable food labelling rules.'), root)
    pipeline.chat.return_value.facts_used = ProductFacts()
    answer, payload, snapshot = respond(pipeline, ChatRequest(question='What about the label?'), [root])
    assert payload.facts.intended_use == answer.facts_used.intended_use == snapshot['memory']['facts']['intended_use'] == 'food'


def test_old_reference_uses_latest_correction_for_same_product_only():
    root = history('I make Gulkand. What food claims can I make?')
    root['facts'] = ProductFacts(intended_use='food', therapeutic_claims='yes').model_dump()
    request = ChatRequest(question='Actually I do not make disease claims.')
    pipeline = service(decision(), root)
    corrected, _, _ = respond(pipeline, request, [root])
    later = saved(request, corrected)
    pipeline.dialogue_interpreter.decide.return_value = (decision(question='What food label rules apply?'), root, {})
    _, payload, _ = respond(pipeline, ChatRequest(question='What about the label?'), [later, root])
    assert payload.facts.therapeutic_claims == 'no'
    pipeline.dialogue_interpreter.decide.return_value = (decision(question='Which route applies to this new product?'), root, {})
    answer, payload, snapshot = respond(pipeline, ChatRequest(question='My new product is a skin cream. Which category is it?'), [later, root])
    assert payload.facts.intended_use == 'unknown'
    assert not snapshot['memory']['answered'] and snapshot['product_id'] != str(root['id'])


def test_memory_survives_more_than_the_raw_history_window_without_saving_assistant_claims():
    root = history('What is Ayurveda Aahara?')
    rows = [root]
    for index in range(22):
        request = ChatRequest(question='what is the significance of it?')
        pipeline = service(decision(question='Explain Ayurveda Aahara purpose and scope.'), rows[0])
        pipeline.chat.return_value.message = 'FAKE LAW: every product is approved.'
        answer, payload, snapshot = respond(pipeline, request, rows[:16])
        rows.insert(0, saved(request, answer))
        assert snapshot['memory']['subject'] == root['question']
        assert 'FAKE LAW' not in json.dumps(snapshot['memory'])
        assert len(json.dumps(snapshot['memory'])) < 6500
        assert 'Ayurveda Aahara' in payload.question
    assert root not in rows[:16]


def test_planner_receives_compact_memory_and_can_reference_an_older_subject():
    interpreter = DialogueInterpreter(Settings(_env_file=None, nvidia_api_key='fake'))
    provider = Mock(); provider._request.return_value = envelope(decision(related='m0', question='Explain Ayurveda Aahara.'))
    interpreter.providers = {'nvidia':provider}
    rows = [history('Explain patent novelty.') for _ in range(6)] + [history('What is Ayurveda Aahara?')]
    _, reference, _ = interpreter.decide(ChatRequest(question='Go back to Ayurveda Aahara.'), rows)
    packet = provider._request.call_args.args[1]
    assert reference['id'] == rows[6]['id']
    assert packet['older_subjects'][0]['key'] == 'm0'
    assert 'facts' in packet['conversation_state']
    assert len(json.dumps(packet['conversation_state'])) < 5000


@pytest.mark.parametrize('boundary', [{'jurisdiction':'International'}, {'legal_as_of':'2024-01-01'}, {'input_type':'label'}])
def test_memory_never_crosses_date_jurisdiction_or_label_boundaries(boundary):
    root = {**history('What is Ayurveda Aahara?'), **boundary}
    root['answer']['context'] = {'memory':{'version':1,'subject':'PRIVATE OLD TOPIC'}, 'facts':{'intended_use':'food'}}
    assert planner_state(ChatRequest(question='Why does it matter?'), [root]) == {}


def test_legacy_significance_confirmation_recovers_original_named_subject():
    root = history('What is Ayurveda Aahara?')
    parent = history('what is the significance of it?')
    parent['answer'].update(status='clarification', clarification_questions=[{
        'id':'confirm', 'question':'Are you asking about the significance of Ayurveda Aahara?', 'options':['Yes','No']}])
    request = ChatRequest(question='Product details supplied', clarification_reply={
        'turn_id':parent['id'], 'answers':[{'question_id':'confirm','answer':'Yes'}]})
    pipeline = service(decision())
    answer, payload, snapshot = respond(pipeline, request, [parent, root])
    assert 'Ayurveda Aahara' in pipeline.chat.call_args.kwargs['subject_question']
    assert 'significance' in payload.question
    assert answer.status == 'answered' and 'Ayurveda Aahara' in snapshot['memory']['subject']


def test_malformed_reference_does_not_import_foreign_memory():
    foreign = history('SECRET PRODUCT'); foreign['answer']['context'] = {'memory':{'version':1,'subject':'SECRET PRODUCT'}}
    pipeline = service(decision(), foreign)
    answer, _, snapshot = respond(pipeline, ChatRequest(question='what is the significance of it?'), [])
    assert answer.status == 'clarification' and 'SECRET PRODUCT' not in json.dumps(snapshot)


def test_relevance_is_checked_alongside_evidence_support_without_an_extra_model_call():
    from backend.generation import Generator
    from backend.models import Evidence, VerifiedClaim
    generator = Generator(Settings(_env_file=None))
    body = {'supported_claim_indices':[], 'unsupported_claim_indices':[0]}
    generator._request = Mock(return_value={'candidates':[{'finishReason':'STOP','content':{'parts':[{'text':json.dumps(body)}]}}]})
    source = Evidence(id='drug',title='Drug definition',locator='Definition',text='A medicine is a drug.',
        jurisdiction='India',url='https://example.test/source.pdf',version='fixture',checked_on='2026-12-12')
    claim = VerifiedClaim(text='A medicine is a drug.',evidence_ids=['drug'],supporting_quote=source.text)
    assert not generator.check_support([claim],[source],question='What are food label requirements?')
    packet = generator._request.call_args.args[1]
    assert packet['current_question'] == 'What are food label requirements?'
    assert 'tangential legal definition' in generator._request.call_args.args[0]
    generator._request.assert_called_once()


def test_purpose_retrieval_does_not_repeat_only_the_old_definition_issue():
    from backend.question_planning import plan_issues
    issues, _ = plan_issues('What is Ayurveda Aahara?\nCurrent request: What is the significance of it?', ['food'])
    assert [issue.id for issue in issues] == ['food_scope']
    assert not explanatory_followup('Explain whether this product qualifies.')


def test_scope_followup_does_not_pass_unasked_labelling_neighbours_to_generator():
    from backend.question_planning import plan_issues, select_issue_evidence
    from tests.test_issue_planning import source
    issues, _ = plan_issues('Explain Ayurveda Aahara significance.', ['food'])
    selected, metadata, _ = select_issue_evidence(issues, [[source(13), source(2), source(5)]])
    assert [item.locator for item in selected] == ['Regulation 2']
    assert metadata[0]['evidence_ids'] == ['r2']


def test_new_explicit_topic_is_not_overridden_by_automatic_reference_fallback():
    root = history('What is Ayurveda Aahara?')
    from backend.conversation_memory import obvious_reference
    assert obvious_reference(ChatRequest(question='Explain the significance of this patent.'), [root]) is None


def test_explicit_user_food_and_no_claims_statements_are_retained_after_reload():
    root = history('I make Gulkand and sell it as food with no health claims.')
    pipeline = service(decision(question='Explain food labelling requirements.'), root)
    _, payload, snapshot = respond(pipeline, ChatRequest(question='What about the label?'), [root])
    assert payload.facts.intended_use == 'food' and payload.facts.therapeutic_claims == 'no'
    assert snapshot['fact_provenance']['therapeutic_claims']['source'] == 'explicit_question'


def test_suppressing_an_answered_unknown_does_not_suppress_a_new_decisive_question():
    parent = history('I make Gulkand and sell it as food. Which category does it fall under?')
    parent['answer'].update(status='clarification', clarification_questions=[{
        'id':'basis','question':'Is the recipe based on a recognised Ayurvedic book?', 'options':['Yes','No']}])
    reply = ChatRequest(question='Product details supplied',clarification_reply={
        'turn_id':parent['id'],'answers':[{'question_id':'basis','answer':'Not sure'}]})
    pipeline = service(decision(), parent)
    answer, _, _ = respond(pipeline, reply, [parent])
    completed = saved(reply, answer)
    plan = repeated_plan()
    plan.questions.append(PlannedQuestion(id='claims',question='Will the label make disease claims?',options=['Yes','No']))
    pipeline.dialogue_interpreter.decide.return_value = (plan, completed, {})
    answer, _, _ = respond(pipeline, ChatRequest(question='Can I sell it as Ayurveda Aahara?'), [completed,parent])
    assert answer.status == 'clarification'
    assert [question.id for question in answer.clarification_questions] == ['claims']


def test_natural_unknown_is_remembered_without_treating_hypotheticals_as_user_facts():
    root = history('I make Gulkand and want to sell it as food.')
    request = ChatRequest(question="I don't know whether the recipe is from a book.")
    pipeline = service(decision(question='Explain the recipe requirements for Ayurveda Aahara.'), root)
    answer, _, snapshot = respond(pipeline, request, [root])
    assert snapshot['memory']['answered'][0]['field'] == 'formulation_basis'
    later = saved(request, answer)
    pipeline.dialogue_interpreter.decide.return_value = (repeated_plan(), later, {})
    answer, _, _ = respond(pipeline, ChatRequest(question='Which category is it?'), [later,root])
    assert all(question.id != 'basis' for question in answer.clarification_questions)


def test_existing_saved_clarification_answers_work_without_a_memory_migration():
    parent = pending_product(products()[0])
    request = product_reply(parent)
    pipeline = service(decision(), parent)
    answer, _, _ = respond(pipeline, request, [parent])
    completed = saved(request, answer)
    completed['answer']['context'].pop('memory')
    pipeline.dialogue_interpreter.decide.return_value = (repeated_plan(), parent, {})
    answer, _, _ = respond(pipeline, ChatRequest(question='What should I check before printing the packet?'), [completed,parent])
    assert answer.status == 'answered' and not answer.clarification_questions


def test_scope_retains_retrieved_passages_when_exact_anchor_is_not_in_top_six():
    from backend.question_planning import plan_issues, select_issue_evidence
    from tests.test_issue_planning import source
    issues, _ = plan_issues('Explain Ayurveda Aahara significance.', ['food'])
    assert 'Regulation 2' in issues[0].focus
    selected, metadata, _ = select_issue_evidence(issues, [[source(3),source(1)]])
    assert selected and metadata[0]['evidence_ids']
    assert metadata[0]['missing_anchors']==['Regulation 2']


def test_reported_comparison_skips_questionnaire_and_simplification_keeps_comparison():
    root=history('What is Ayurveda Aahara?')
    plan=repeated_plan()
    pipeline=service(plan,root)
    request=ChatRequest(question='How is it different from Ayurvedic medicine?')
    answer,payload,snapshot=respond(pipeline,request,[root])
    assert answer.status=='answered' and not answer.clarification_questions
    assert 'Ayurvedic medicine' in payload.question and 'Ayurveda Aahara' in payload.question
    comparison=saved(request,answer)
    pipeline.dialogue_interpreter.decide.return_value=(decision('clarify',question='',message='Which term?'),root,{})
    answer,payload,_=respond(pipeline,ChatRequest(question='Explain that in simple words.'),[comparison,root])
    assert answer.status=='answered'
    assert 'Ayurvedic medicine' in payload.question


@pytest.mark.parametrize('text',[
    '1. "What is Ayurveda Aahara?"', '1. “What is Ayurveda Aahara?”',
    '1) What is Ayurveda Aahara?', '“What is Ayurveda Aahara?”',
    '**What is Ayurveda Aahara?**', '- What is Ayurveda Aahara?',
    '> What is Ayurveda Aahara?', '  １. “What is Ayurveda Aahara?”  ',
    '`What is Ayurveda Aahara?`', '1. **“What is Ayurveda Aahara?”**',
])
def test_pasted_definition_never_enters_product_intake_and_preserves_original(text):
    pipeline=service(repeated_plan())
    answer,payload,snapshot=respond(pipeline,ChatRequest(question=text),[])
    assert answer.status=='answered' and not answer.clarification_questions
    assert 'Current user message (verbatim): '+text in payload.question
    assert pipeline.chat.call_args.args[0].question.startswith('What is Ayurveda Aahara?')
    assert answer.routing['dialogue']['policy']=='explicit_definition_v1'
    pipeline.dialogue_interpreter.decide.assert_not_called()


def test_wrappers_do_not_remove_numbers_quotes_negations_or_missing_product_information():
    from backend.followups import semantic_text
    original='1. “Can I sell my product with the claim \'does not treat diabetes\' under Regulation 13?”'
    cleaned=semantic_text(original)
    assert "'does not treat diabetes'" in cleaned and 'Regulation 13' in cleaned
    pipeline=service(repeated_plan())
    answer,_,_=respond(pipeline,ChatRequest(question=original),[])
    assert answer.status=='clarification'
    pipeline.dialogue_interpreter.decide.assert_called_once()
