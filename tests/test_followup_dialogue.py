from backend.answering.context import recent_dialogue
from backend.answering.proof import standalone_conclusion
import pytest


def test_recent_dialogue_preserves_order_and_claims_without_promoting_facts():
    rows = [{'question': 'Second user question', 'answer': {'status': 'abstained', 'claims': []}},
            {'question': 'First user question', 'answer': {'status': 'answered',
             'claims': [{'text': 'Earlier assistant proposition'}],
             'facts_used': {'intended_use': 'medicine'}}}]
    dialogue = recent_dialogue(rows)
    assert [turn['user_question'] for turn in dialogue] == ['First user question', 'Second user question']
    assert dialogue[0]['assistant_claims'] == ['Earlier assistant proposition']
    assert dialogue[1]['assistant_claims'] == []
    assert all('facts_used' not in turn for turn in dialogue)


def test_recent_dialogue_is_bounded():
    rows = [{'question': 'x'*5000, 'answer': {'claims': [{'text': 'y'*5000}]*20}}]*20
    dialogue = recent_dialogue(rows)
    assert len(dialogue) == 4
    assert all(len(t['user_question']) == 1500 for t in dialogue)
    assert all(len(t['assistant_claims']) == 6 for t in dialogue)
    assert all(len(c) == 750 for t in dialogue for c in t['assistant_claims'])


@pytest.mark.parametrize('text', ['Yes, the application may be withdrawn before publication.',
                                 'No, this registration does not replace the other licence.',
                                 'हो, नोंदणीची मुदत वाढवता येते.'])
def test_introductory_comma_does_not_discard_a_substantive_claim_before_audit(text):
    assert standalone_conclusion(text)


@pytest.mark.parametrize('text', ['Yes', 'No,', 'नाही.', 'Yes. It can.', 'No: that applies.', 'Is that allowed?'])
def test_bare_polarity_and_detached_fragments_remain_rejected(text):
    assert not standalone_conclusion(text)


@pytest.mark.parametrize('supported', [True, False])
def test_substantive_followup_reaches_audit_and_cannot_bypass_it(supported):
    from types import SimpleNamespace
    from backend.answering.pipeline import AnswerPipeline
    from backend.models import ChatRequest, Evidence

    text = 'An application may be withdrawn before publication by written notice to the registrar.'
    source = Evidence(id='test-rule', title='Synthetic rule', locator='Rule 1', text=text,
                      url='https://example.org/rule', jurisdiction='India', version='test', checked_on='test')
    phases = []
    class Inference:
        def call(self, phase, instruction, data, schema, deadline, calls):
            phases.append(phase)
            if phase == 'plan':
                value = {'language': 'en', 'kind': 'legal', 'product_route': 'not_requested',
                         'use_quote': None, 'clarification': None, 'issues': [{
                             'anchor': data['question'], 'title': 'Withdrawal',
                             'query': 'application withdrawal', 'topics': ['test']}]}
            elif phase == 'draft':
                value = {'claims': [{'issue': 0, 'text': 'Yes, the application may be withdrawn before publication.',
                                     'rule': text, 'application': 'The timing permits withdrawal.',
                                     'references': [{'source': 0, 'span': 0}]}]}
            else:
                value = {'language_correct': True, 'conflicts': [], 'findings': [{
                    'claim': 0, 'rule': 'proved' if supported else 'contradicted',
                    'application': 'follows' if supported else 'irrelevant',
                    'proof': [{'source': 0, 'span': 0}] if supported else []}]}
            return schema.model_validate(value)
    index = SimpleNamespace(topics=lambda _: ['test'], rank=lambda *args: [[source]], connected=lambda _: ())
    result = AnswerPipeline(index, Inference(), proof_contract=True).answer(
        ChatRequest(question='Can that application be withdrawn?'), ['I filed an application.'], {})
    assert phases == ['plan', 'draft', 'audit']
    assert bool(result.claims) is supported
    assert result.status == ('answered' if supported else 'abstained')
