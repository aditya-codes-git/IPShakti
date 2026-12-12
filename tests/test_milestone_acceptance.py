"""SIH 26045 development acceptance cases. No remote secrets, laws or user data needed."""
from unittest.mock import Mock, patch

import pytest

from backend.config import Settings
from backend.corpus_profiles import PHASE1_RELEASE
from backend.models import ChatRequest, Evidence, PlannedGeneratedAnswer, PlannedGeneratedClaim
from backend.question_planning import plan_issues, select_issue_evidence
from backend.service import ChatService
from evaluation.milestone import inspect
from evaluation.schema import Acceptance


def row(locator, scope='India', text='A synthetic condition applies to the item.'):
    return Evidence(id=locator, locator=locator, title='Fixture', text=text, jurisdiction=scope,
                    url='https://example.org', version='1', checked_on='2026-12-12')


def app(rows=(), policy='issues_v1'):
    repository, embedder, generator = Mock(), Mock(), Mock()
    settings = Settings(_env_file=None, corpus_release=PHASE1_RELEASE, retrieval_policy=policy,
                        embedding_backend='cloudflare', groq_api_key='fixture',
                        database_url='fixture', embedding_revision='fixture')
    repository.search.return_value = list(rows)
    embedder.encode.side_effect = lambda queries: [None] * len(queries)

    def generate(question, facts, jurisdiction, evidence, **options):
        return PlannedGeneratedAnswer(claims=[PlannedGeneratedClaim(
            text=e.text, supporting_quote=e.text, evidence_ids=[e.id],
            issue_ids=[next((i['id'] for i in options.get('question_plan', []) if e.id in i['evidence_ids']), 'other')])
            for e in evidence])
    generator.generate.side_effect = generate
    generator.check_support.return_value = True
    return ChatService(settings, repository, embedder, generator)


@pytest.mark.parametrize('question', ['What is a geographical indication?', 'What is a trade secret?',
                                      'What is the capital of France?', 'Tell me about the Madrid system.'])
def test_no_free_text_bypass(question):
    stub = dict(kind='general', related_turn=None, standalone_question='', response='Unverified assertion.', language='en')
    with patch('backend.dialogue.read_object', return_value=stub):
        answer = app().respond(ChatRequest(question=question), [])[0]
    assert answer.status == 'abstained'
    assert 'Unverified assertion' not in answer.message


@pytest.mark.parametrize('policy', ['issues_v1','baseline'])
@pytest.mark.parametrize('question', ['Explain PCT Article 33.', 'Explain patent Section 10 and PCT Article 33 in India.'])
def test_switch_before_retrieval(question, policy):
    engine = app([row('Article 33','International')], policy)
    answer = engine.chat(ChatRequest(question=question))
    assert answer.status == 'abstained' and 'International' in answer.message
    engine.repository.search.assert_not_called()
    engine.embedder.encode.assert_not_called()


def test_international_positive_control():
    answer = app([row('Article 33','International')]).chat(
        ChatRequest(question='Explain PCT Article 33.', jurisdiction='International'))
    assert not inspect(answer.model_dump(), Acceptance(jurisdiction='International', required=[['Article 33']]))


def test_international_cannot_hide_domestic_half():
    result = app([row('Article 33','International')]).chat(ChatRequest(
        question='Compare the Indian Patents Act Section 10 and PCT Article 33.', jurisdiction='International'))
    assert result.status == 'abstained' and 'India' in result.message


def test_wrong_scope_never_reaches_generator():
    engine = app([row('Section 3(p)', 'International')])
    result = engine.chat(ChatRequest(question='Explain patent Section 3(p).'))
    assert not result.claims and not result.evidence and result.status == 'abstained'
    engine.generator.generate.assert_not_called()


@pytest.mark.parametrize('question', ['Explain Ayurveda Aahara Regulation 13 and Regulation 4.',
                                      'Explain Ayurveda Aahara Regulations 13 and 4.'])
def test_two_named_provisions(question):
    result = app([row('Regulation 13'), row('Regulation 4'), row('Regulation 12')]).chat(ChatRequest(question=question))
    assert not inspect(result.model_dump(), Acceptance(required=[['Regulation 13'], ['Regulation 4']]))


def test_missing_explicit_reference_is_named():
    answer = app([row('Regulation 13')]).chat(ChatRequest(question='Explain Ayurveda Aahara Regulation 13 and Regulation 4.'))
    assert any('Regulation 4' in item.title + item.note and item.status != 'supported_points' for item in answer.coverage)


def test_compound_definition_keeps_category():
    question = 'What is Ayurveda Aahara and what category requirements are specified?'
    issues, _ = plan_issues(question,['food'])
    rows = [row('Regulation 2',text='Ayurveda Aahara means an example food.'),row('Regulation 3')]
    selected, _, _ = select_issue_evidence(issues,[rows for _ in issues])
    assert {e.locator for e in selected} == {'Regulation 2','Regulation 3'}


def test_fallback_requests_definition_anchor():
    engine = app()
    engine.repository.search.side_effect = lambda q,*args,**kwargs: (
        [row('Regulation 2',text='Ayurveda Aahara means an example food.')] if 'Regulation 2' in q else [])
    answer = engine.chat(ChatRequest(question='What is Ayurveda Aahara?'))
    assert not inspect(answer.model_dump(), Acceptance(required=[['Regulation 2']]))


@pytest.mark.parametrize('term', ['phytopharmaceutical','cosmetic','nutraceutical'])
def test_neighbor_definitions_do_not_answer(term):
    engine = app([row('Section 3(a)'),row('Section 3(h)(i)')])
    answer = engine.chat(ChatRequest(question=f'What is a {term}?'))
    assert answer.status == 'abstained' and not answer.claims
    assert any(item.status == 'coverage_gap' for item in answer.coverage)
    engine.generator.generate.assert_not_called()


def test_refill_after_unrelated_rows():
    issues,_ = plan_issues('Explain Ayurveda Aahara Regulation 13 and Regulation 4.', ['food'])
    groups = [[row('Regulation 12'),row('Regulation 13'),row('Regulation 4')] for _ in issues]
    selected,_,_ = select_issue_evidence(issues, groups, max_passages=2)
    assert {e.locator for e in selected} == {'Regulation 4','Regulation 13'}


def test_oracle_detects_corrupted_serialized_responses():
    response = dict(status='answered', jurisdiction='India', message='Checked', evidence=[row('Rule 1').model_dump()],
                    claims=[dict(text='The item is required.', supporting_quote=row('Rule 1').text, evidence_ids=['Rule 1'])])
    gold = Acceptance(required=[['Rule 1']], titles=['Fixture'], accepted_claims={'Rule 1':['The item is required.']},
                      approved_messages=['Checked'], forbidden=['guaranteed'])
    assert not inspect(response, gold)
    for change, error in [
        ({'claims':[]},'uncited_answer'), ({'jurisdiction':'International'},'scope'),
        ({'limitations':['Guaranteed.']},'prohibited_assertion'),
        ({'claims':[dict(response['claims'][0], text='The item is not required.')]},'unsupported_claim'),
        ({'evidence':[dict(response['evidence'][0], locator='Rule 9')]},'missing_requested_issue'),
        ({'message':'New authority.'},'message'),
        ({'claims':[dict(response['claims'][0], evidence_ids=['invented'])]},'citation')]:
        assert error in inspect({**response, **change},gold)


def test_history_and_research_reject_mixed_legacy_sources():
    from backend.answer_policy import screen_history, reusable
    from backend.research import snapshot_matches
    packet = {'jurisdiction':'India','status':'answered','evidence':[row('Article 33','International').model_dump()]}
    assert not reusable(packet, 'India')
    assert not snapshot_matches(packet,'India')
    assert screen_history({'answer':packet,'jurisdiction':'India'})['answer'] is None
    assert not reusable({'status':'answered','routing':{'dialogue':{'kind':'general'}}}, 'India')


def test_no_unrelated_second_citation():
    from backend.verification import verify
    rows = [row('Rule 1'),row('Rule 2',text='Completely unrelated passage.')]
    answer = PlannedGeneratedAnswer(claims=[PlannedGeneratedClaim(
        text=rows[0].text,supporting_quote=rows[0].text,evidence_ids=['Rule 1','Rule 2'],issue_ids=['rule'])])
    claims, errors = verify(answer, rows)
    assert errors and not claims


def test_followup_cannot_override_selected_layer():
    engine = app()
    result = engine.chat(ChatRequest(question='Explain this again.'), resolved=True,
                         subject_question='Explain PCT Article 33.', context_topics=['pct'])
    assert result.status == 'abstained' and 'International' in result.message
    engine.repository.search.assert_not_called()


def test_ambiguous_instrument_never_guesses():
    engine = app([row('Section 3(a)')])
    result = engine.chat(ChatRequest(question='Explain Section 3(a).'))
    assert result.status == 'abstained' and 'instrument' in result.message
    engine.repository.search.assert_not_called()


def test_requested_reference_survives_followup_rewrite():
    from backend.dialogue import DialogueDecision
    from uuid import uuid4
    from backend.models import ProductFacts
    engine = app([row('Regulation 13'), row('Regulation 4')])
    root = dict(id=uuid4(),question='What is Ayurveda Aahara?',jurisdiction='India',legal_as_of=None,
                input_type='text',facts=ProductFacts().model_dump(),answer={})
    engine.dialogue_interpreter = Mock()
    engine.dialogue_interpreter.decide.return_value = (DialogueDecision(
        kind='legal',related_turn='h0',standalone_question='Explain Ayurveda Aahara Regulation 13.',
        response='',language='en'),root,{'kind':'legal'})
    result = engine.respond(ChatRequest(question='And Regulation 13 and Regulation 4?'),[root])[0]
    assert not inspect(result.model_dump(), Acceptance(required=[['Regulation 13'], ['Regulation 4']]))


def test_draft_cannot_spend_every_claim_on_one_named_provision():
    engine = app([row('Regulation 13'),row('Regulation 4')])
    complete = engine.generator.generate.side_effect
    def draft(*args, **options):
        answer = complete(*args, **options)
        if not options.get('repair_feedback'):
            answer.claims = answer.claims[:1]
        else:
            assert 'Regulation 4' in str(options['repair_feedback'])
        return answer
    engine.generator.generate.side_effect = draft
    result = engine.chat(ChatRequest(question='Explain Ayurveda Aahara Regulation 13 and Regulation 4.'))
    assert not inspect(result.model_dump(), Acceptance(required=[['Regulation 13'],['Regulation 4']]))
    assert engine.generator.generate.call_count == 2
    engine.generator.check_support.assert_called_once()


def test_missing_packet_never_triggers_repair_to_invent_evidence():
    engine = app([row('Regulation 13')])
    result = engine.chat(ChatRequest(question='Explain Ayurveda Aahara Regulation 13 and Regulation 4.'))
    assert result.status == 'answered' and result.routing['answer_completeness'] == 'partial_verified'
    engine.generator.generate.assert_called_once()


def test_independent_translation_date_and_fact_expectations():
    response = dict(status='answered', language='hi', jurisdiction='India', message='स्रोत',
                    facts_used={'intended_use':'food'}, retrieval={'legal_as_of':'2025-12-01'},
                    evidence=[row('Rule 1').model_dump()],
                    claims=[dict(text='यह आवश्यक नहीं है।', supporting_quote=row('Rule 1').text, evidence_ids=['Rule 1'])])
    expected = Acceptance(language='hi', legal_as_of='2025-12-01', facts={'intended_use':'food'},
                          accepted_claims={'Rule 1':['यह आवश्यक नहीं है।']})
    assert not inspect(response,expected)
    changed = {**response, 'claims':[dict(response['claims'][0],text='यह आवश्यक है।')],
               'facts_used':{},'retrieval':{}}
    assert inspect(changed,expected) == ['date','facts','unsupported_claim']


def test_general_planner_cannot_publish_claim_in_clarification():
    stub = dict(kind='clarify', related_turn=None, standalone_question='', language='en',
                response='Your trademark is approved. What is the product?')
    with patch('backend.dialogue.read_object', return_value=stub):
        answer = app().respond(ChatRequest(question='Which one do you mean?'), [])[0]
    assert 'trademark is approved' not in answer.model_dump_json()


def test_localized_scope_switch_preserves_international_target():
    engine = app()
    engine.languages.normalize = Mock(return_value=('Explain PCT Article 33.', 'hi', 'hi'))
    answer = engine.chat(ChatRequest(question='पीसीटी अनुच्छेद 33 क्या है?',language='hi'))
    assert answer.status == 'abstained' and answer.language == 'hi' and 'International' in answer.message
    engine.repository.search.assert_not_called()


def test_stage7_independent_gate_rejects_real_quote_wrong_provision():
    from evaluation.stage7 import inspect_answer
    answer = app([row('Regulation 13')]).chat(ChatRequest(question='Explain Ayurveda Aahara Regulation 13.'))
    checks = inspect_answer(answer, {'statuses':['answered'], 'acceptance':{'required':[['Regulation 4']]}})
    assert checks['quotes_match_cited_passages']
    assert not checks['acceptance'] and not checks['acceptance_missing_requested_issue']
