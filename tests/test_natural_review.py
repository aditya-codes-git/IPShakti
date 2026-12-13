"""Conversation-level acceptance checks. No provider or database needed."""
from unittest.mock import Mock

import pytest

from backend.intake import guided
from backend.models import ChatRequest
from tests.test_m3_flow import turn, pipeline


@pytest.fixture
def engine():
    service, _, _, _ = pipeline()
    service.dialogue_interpreter = Mock()
    service.dialogue_interpreter.decide.side_effect = AssertionError('unexpected model call')
    service.languages.normalize = Mock(side_effect=AssertionError('unexpected translation'))
    return service


@pytest.mark.parametrize('phrase', [
    'Can you help me classify my herbal capsules?',
    'Which category does my herbal oil belong to?',
    'Help me figure out how to classify our Ayurvedic cream.',
])
def test_ordinary_review(engine, phrase):
    rows = []
    first = turn(engine, rows, phrase)
    assert [q.id for q in first.clarification_questions] == ['review_intended_use']
    second = turn(engine, rows, "It's a food.")
    assert [q.id for q in second.clarification_questions] == ['review_therapeutic_claims']
    end = turn(engine, rows, 'No, we make no disease claims.')
    assert end.context['assessment_v2']['route'] == 'food'
    assert end.status == 'abstained' and not end.claims and not end.clarification_questions
    assert 'Check ABS' not in end.message
    change = turn(engine, rows, "Actually, it's a cosmetic.")
    assert change.facts_used.intended_use == 'cosmetic'
    assert change.clarification_questions[0].id == 'review_therapeutic_claims'


def test_supplied_use_and_unknown(engine):
    rows = []
    answer = turn(engine, rows, 'We sell it as a medicine. Can you help me classify our herbal oil?')
    assert [q.id for q in answer.clarification_questions] == ['review_formulation_basis']
    end = turn(engine, rows, "I'm not sure.")
    assert end.status == 'abstained' and end.context['assessment_v2']['route'] == 'unresolved'


@pytest.mark.parametrize('phrase,key', [
    ('What about sharing benefits with growers?', 'actor'),
    ('What about protecting it?', 'asset'),
    ('What about the wording on my label?', 'proposed_wording'),
])
def test_followup(engine, phrase, key):
    rows = []
    turn(engine, rows, 'Assess my product')
    turn(engine, rows, 'reply', {'intended_use':'Food'})
    answer = turn(engine, rows, phrase)
    assert answer.facts_used.intended_use == 'food'
    assert [q.id for q in answer.clarification_questions] == ['review_' + key]


@pytest.mark.parametrize('language,food,no', [('hi','खाद्य पदार्थ','नहीं'), ('mr','अन्न','नाही'), ('hi-Latn','Khana','Nahi')])
def test_local_choices_and_typed_reply(engine, language, food, no):
    answer, payload, _ = engine.respond(ChatRequest(question='Can you help me classify my herbal capsules?', language=language), [])
    from uuid import uuid4
    rows = [dict(id=uuid4(),question=payload.question,jurisdiction='India',legal_as_of=None,
                 input_type='text',facts=payload.facts.model_dump(),answer=answer.model_dump(mode='json'))]
    assert answer.language == language and food in answer.clarification_questions[0].options
    second = turn(engine, rows, 'reply', {'intended_use':food})
    assert second.language == language and no in second.clarification_questions[0].options
    end = turn(engine, rows, no)
    assert end.language == language and end.status == 'abstained'
    assert end.context['assessment_v2']['route'] == 'food'
    assert 'cannot verify' not in end.message


@pytest.mark.parametrize('phrase', [
    'What is a patent?', 'Can I patent my herbal capsules under Section 3(p)?',
    'Can you help me classify my cream and register a trademark?',
    'No, can I export it?', 'Which category does my herbal oil belong to under Rule 158B?',
    'What about protecting it?', 'Yes',
])
def test_preserve_standard_pipeline(phrase):
    assert guided(ChatRequest(question=phrase), [], None, 'test') is None


def test_fresh_product_discards_retained_form(engine):
    rows = []
    turn(engine, rows, 'Can you help me classify my herbal capsules?')
    old = turn(engine, rows, 'Food')
    answer, _, _ = engine.respond(ChatRequest(question='How do I classify my skin cream?',
                                              facts=old.facts_used), rows)
    assert answer.facts_used.intended_use == 'unknown'
    assert answer.clarification_questions[0].id == 'review_intended_use'


def test_normalized_entry_and_no_retranslation(engine):
    engine.languages.normalize.side_effect = None
    engine.languages.normalize.return_value = ('How do I classify my herbal oil?', 'hi', 'hi')
    rows = []
    first = turn(engine, rows, 'मेरे हर्बल तेल का वर्गीकरण कैसे करूँ?')
    assert first.language == 'hi'
    second = turn(engine, rows, 'दवा')
    assert second.clarification_questions[0].id == 'review_formulation_basis'
    end = turn(engine, rows, 'पता नहीं')
    assert end.status == 'abstained' and not end.claims
    engine.languages.normalize.assert_called_once()


def test_semantic_entry(engine):
    from backend.dialogue import DialogueDecision
    engine.dialogue_interpreter.decide.side_effect = None
    engine.dialogue_interpreter.decide.return_value = (DialogueDecision(
        kind='clarify', task='product_assessment', related_turn=None, language='en',
        standalone_question='', response='', questions=[dict(id='intended_use',
        question='How will it be used?', options=['Food','Medicine'])]), None, {})
    rows = []
    turn(engine, rows, 'Where does my handmade neem balm fit?')
    turn(engine, rows, 'Cosmetic')
    end = turn(engine, rows, 'No')
    assert end.context['assessment_v2']['route'] == 'cosmetic'
    assert not end.next_steps and not end.claims
    engine.dialogue_interpreter.decide.assert_called_once()


def test_pending_field_cannot_consume_a_question_or_cross_scope(engine):
    rows = []
    turn(engine, rows, 'How do I classify my herbal oil?')
    turn(engine, rows, 'Food')
    for question in ['No, can I export it?', 'No?', 'No, actually yes', 'What about Section 3(p)?']:
        assert guided(ChatRequest(question=question), rows, None, 'test') is None
    assert guided(ChatRequest(question='No', jurisdiction='International'), rows, None, 'test') is None
    assert guided(ChatRequest(question='No', legal_as_of='2024-01-01'), rows, None, 'test') is None
    end = turn(engine, rows, 'No')
    assert [step.label.split()[0] for step in end.next_steps] == ['FSSAI']
    turn(engine, rows, 'What about protecting it?')
    brand = turn(engine, rows, 'Brand')
    assert not brand.next_steps and not brand.claims
    turn(engine, rows, 'What about the wording on my label?')
    wording = turn(engine, rows, '"For everyday use"')
    assert wording.context['assessment_v2']['facts']['proposed_wording'] == 'For everyday use'
