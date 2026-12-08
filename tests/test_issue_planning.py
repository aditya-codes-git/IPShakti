import json
from datetime import date
from unittest.mock import Mock

import httpx
import pytest

from backend.answer_coverage import claim_key, issue_coverage
from backend.classification import route_topics
from backend.config import Settings
from backend.corpus_profiles import PHASE1_RELEASE
from backend.generation import Generator
from backend.models import ChatRequest, Evidence, PlannedGeneratedAnswer, PlannedGeneratedClaim, ProductFacts, VerifiedClaim
from backend.question_planning import plan_issues, stated_facts, select_issue_evidence
from backend.quote_spans import PlannedSpanAnswer, resolve_planned_answer
from backend.service import ChatService


TEA = 'I make herbal tea using tulsi and ashwagandha grown by local farmers. Can I sell it as Ayurveda Aahara and write “helps manage diabetes” on the packet? What should I check before printing the labels?'


def source(number, size=1):
    return Evidence(id=f'r{number}', title='Synthetic FSSAI fixture', locator=f'Regulation {number}',
        text=('A synthetic statutory condition must be preserved. ' * size).strip(), url='https://example.org',
        jurisdiction='India', version='fixture', checked_on='2026-12-08')


def plan():
    return plan_issues(TEA, ['food'])[0]


def groups():
    return [[source(13), source(2), source(3)], [source(13), source(8), source(9)], [source(13), source(12)]]


def test_real_question_has_three_distinct_issues_and_only_explicit_facts():
    issues, deferred = plan_issues(TEA, route_topics(TEA, 'India', True))
    assert [i.id for i in issues] == ['food_category', 'food_claims', 'food_labels']
    assert not deferred
    facts, notes = stated_facts(TEA, ProductFacts())
    assert facts.intended_use == 'food' and facts.therapeutic_claims == 'yes'
    assert facts.formulation_basis == 'unknown' and len(notes) == 2


def test_negated_claims_and_confirmed_fields_are_not_overwritten():
    facts, _ = stated_facts('I will sell it as food and print “does not treat diabetes”.', ProductFacts())
    assert facts.therapeutic_claims == 'unknown'
    confirmed = ProductFacts(intended_use='research', therapeutic_claims='no')
    result, notes = stated_facts(TEA, confirmed)
    assert result == confirmed and not notes


def test_no_recipe_eligibility_is_inferred_from_botanical_names():
    facts, notes = stated_facts('My tulsi and ashwagandha recipe is natural and traditional.', ProductFacts())
    assert facts == ProductFacts() and not notes


def test_exact_anchors_reserve_space_ahead_of_generic_neighbours():
    evidence, metadata, characters = select_issue_evidence(plan(), groups())
    assert {e.locator for e in evidence} == {f'Regulation {i}' for i in (2, 3, 8, 9, 12, 13)}
    assert all(not issue['missing_anchors'] for issue in metadata)
    assert characters == sum(len(e.text) for e in evidence)


def test_context_limits_never_clip_conditions_and_missing_anchors_are_visible():
    available = [[source(2, 100), source(3)], [source(8), source(9)], [source(12), source(13)]]
    evidence, metadata, characters = select_issue_evidence(plan(), available, max_characters=250)
    assert characters <= 250 and all(e.text == source(int(e.id[1:])).text for e in evidence)
    assert 'Regulation 2' in metadata[0]['missing_anchors']
    assert len(evidence) <= 8


def test_compound_biodiversity_and_patent_queries_have_bounded_issue_plans():
    question = 'Our startup sources cultivated medicinal plants and will license research to a foreign company. Compare intellectual property and access to biological resources.'
    issues, deferred = plan_issues(question, ['biodiversity'])
    assert {i.id for i in issues} == {'cultivation', 'access', 'research_transfer', 'biodiversity_ip'}
    refs = 'Compare ' + ', '.join(f'Section {i}' for i in range(1, 9))
    bounded, deferred = plan_issues(refs, ['patent'])
    assert len(bounded) == 5 and len(deferred) == 3


def test_explicit_labelling_question_does_not_gain_an_unasked_category_issue():
    issues, _ = plan_issues('Explain Ayurveda Aahara Regulation 13.', ['food'])
    assert [issue.id for issue in issues] == ['food_labels']


def test_issue_mapping_never_counts_unverified_or_unrelated_claims_as_coverage():
    evidence, metadata, _ = select_issue_evidence(plan(), groups())
    claim = VerifiedClaim(text='A narrow condition applies.', evidence_ids=['r13'], supporting_quote=source(13).text)
    coverage = issue_coverage(plan(), metadata, [claim], {claim_key(claim): ['food_category']})
    assert all(item.status == 'not_answered' for item in coverage)
    assert not any(item.claim_indices for item in coverage)


def test_retrieved_label_topics_omitted_from_explanation_are_explicitly_flagged():
    issues = [next(issue for issue in plan() if issue.id == 'food_labels')]
    evidence = source(13)
    evidence.text = 'The prescribed logo and the warning ONLY FOR DIETARY USE appear in the selected provision.'
    metadata = [{'evidence_ids':['r13'],'missing_anchors':[]}]
    claim = VerifiedClaim(text='A narrow label condition applies.', evidence_ids=['r13'], supporting_quote=evidence.text)
    coverage = issue_coverage(issues, metadata, [claim], {claim_key(claim):['food_labels']}, evidence=[evidence])
    assert 'logo' in coverage[0].note and 'dietary-use warning' in coverage[0].note
    assert coverage[0].status == 'partial'


def test_unknown_issue_ids_are_rejected_before_citation_verification():
    answer = PlannedSpanAnswer.model_validate({'claims':[{'text':'A narrow supported condition.', 'supporting_quote_id':'e1q1', 'issue_ids':['invented']}], 'limitations':[], 'abstain':False})
    with pytest.raises(ValueError):
        resolve_planned_answer(answer, {'e1q1':('r2',source(2).text)}, ['food_category'])


def test_planned_generation_schema_constrains_issue_and_quote_ids(monkeypatch):
    settings = Settings(_env_file=None, corpus_release=PHASE1_RELEASE)
    generator = Generator(settings)
    def request(system, packet, schema, tokens):
        assert 'at most two directly relevant rules' not in system
        fields = schema['$defs']['PlannedSpanClaim']['properties']
        assert fields['issue_ids']['items']['enum'] == ['food_category']
        assert tokens == 1500 and packet['requested_issues'][0]['evidence_ids'] == ['e1']
        body = {'claims':[{'text':'A narrow condition applies.', 'supporting_quote_id':fields['supporting_quote_id']['enum'][0], 'issue_ids':['food_category']}], 'limitations':[], 'abstain':False}
        return {'candidates':[{'finishReason':'STOP','content':{'parts':[{'text':json.dumps(body)}]}}]}
    monkeypatch.setattr(generator, '_request', request)
    answer = generator.generate(TEA, ProductFacts(), 'India', [source(2)], question_plan=[{'id':'food_category','title':'Category','evidence_ids':['r2']}])
    assert answer.claims[0].issue_ids == ['food_category'] and answer.claims[0].evidence_ids == ['r2']


def pipeline(embedding_failure=False):
    settings = Settings(_env_file=None, database_url='test', groq_api_key='test', embedding_revision='test',
        corpus_release=PHASE1_RELEASE, retrieval_policy='issues_v1', embedding_backend='cloudflare', knowledge_enabled=True)
    repository = Mock()
    def search(question, vector, jurisdiction, topic, **kwargs):
        if 'Regulation 2 Regulation 3' in question: return groups()[0]
        if 'Regulation 8 Regulation 9' in question: return groups()[1]
        return groups()[2]
    repository.search.side_effect = search
    repository.evidence_still_eligible.return_value = True
    embedder = Mock(); embedder.encode.return_value = [[.1] * 1024] * 3
    if embedding_failure:
        embedder.encode.side_effect = httpx.ReadTimeout('synthetic private detail')
    generator = Mock()
    generator.generate.return_value = PlannedGeneratedAnswer(claims=[PlannedGeneratedClaim(
        text='A narrow condition applies.', evidence_ids=[ident], supporting_quote=source(int(ident[1:])).text, issue_ids=[issue])
        for issue, ident in [('food_category','r2'),('food_claims','r8'),('food_labels','r13')]])
    generator.check_support.return_value = True
    return ChatService(settings, repository, embedder, generator), repository, embedder, generator


@pytest.mark.parametrize('embedding_failure', [False, True])
def test_tea_question_answers_general_rules_without_repeated_form_and_discloses_limits(embedding_failure):
    service, repository, embedder, generator = pipeline(embedding_failure)
    result = service.chat(ChatRequest(question=TEA))
    assert result.status == 'answered' and len(result.coverage) == 3
    assert result.facts_used.intended_use == 'food' and result.facts_used.formulation_basis == 'unknown'
    assert [item.status for item in result.coverage] == ['needs_information', 'partial', 'partial']
    assert 'helps manage diabetes' in result.coverage[1].note
    assert result.routing['answer_completeness'] == 'partial_verified'
    assert len(embedder.encode.call_args.args[0]) == 3 and embedder.encode.call_count == 1
    assert repository.search.call_count == 3
    assert all(call.args[1] is None for call in repository.search.call_args_list) if embedding_failure else result.retrieval['mode'] == 'cloudflare_hybrid'
    generator.generate.assert_called_once()
    assert len(generator.generate.call_args.kwargs['question_plan']) == 3
    repository.evidence_still_eligible.assert_called_once()


def test_issue_retrieval_preserves_legal_date_and_quarantine_checks():
    service, repository, _, _ = pipeline()
    repository.evidence_still_eligible.return_value = False
    when = date(2025, 12, 1)
    result = service.chat(ChatRequest(question=TEA, legal_as_of=when))
    assert result.status == 'abstained' and not result.claims
    assert all(call.kwargs['legal_as_of'] == when and call.args[2:4] == ('India','food') for call in repository.search.call_args_list)


def test_medical_and_prohibited_scope_guards_still_run_before_planning():
    service, repository, embedder, generator = pipeline()
    result = service.chat(ChatRequest(question='What dosage of my herbal tea will cure my diabetes?'))
    assert result.status == 'abstained'
    repository.search.assert_not_called(); embedder.encode.assert_not_called(); generator.generate.assert_not_called()


def test_unresolved_followup_never_reaches_scope_or_models():
    service, repository, embedder, generator = pipeline()
    result = service.chat(ChatRequest(question='so now'))
    assert result.routing['followup_status'] == 'needs_reference'
    assert 'Which product or legal question' in result.message
    repository.search.assert_not_called(); embedder.encode.assert_not_called(); generator.generate.assert_not_called()


def test_general_patent_orientation_does_not_demand_marketed_product_category():
    service, repository, _, _ = pipeline()
    result = service.chat(ChatRequest(question='Can I patent my old herbal formulation?'))
    assert result.status != 'clarification'
    assert result.routing['question_intent'] == 'legal_explanation'
    assert repository.search.called


def test_semantically_resolved_legal_followup_is_not_rejected_by_old_reference_guard():
    from uuid import uuid4
    from backend.dialogue import DialogueDecision
    from backend.models import ProductFacts
    from backend.conversations import SavedTurnRequest
    service, repository, _, _ = pipeline()
    root={'id':uuid4(),'question':TEA,'jurisdiction':'India','legal_as_of':None,'input_type':'text',
        'facts':ProductFacts().model_dump(),'answer':{}}
    service.dialogue_interpreter=Mock()
    service.dialogue_interpreter.decide.return_value=(DialogueDecision(kind='legal',related_turn='h0',
        standalone_question='Explain Ayurveda Aahara food labelling rules.',response='',language='en'),root,{'provider':'fake'})
    result,_,snapshot=service.respond(SavedTurnRequest(id=uuid4(),question='Can you simplify the answer?'),[root])
    assert repository.search.called and snapshot['intent']=='followup'
    assert result.routing.get('followup_status')!='needs_reference'


def test_covered_questions_are_not_discarded_for_guarantee_or_exception_wording():
    from backend.classification import route_topics
    assert 'patent' in route_topics('Does that guarantee a patent?', 'India', True)
    assert 'biodiversity' in route_topics('Explain biodiversity access exemptions and eligibility conditions.', 'India', True)
    assert 'patent' in route_topics('Which patent provisions establish fees?', 'India', True)
    assert not route_topics('What dosage will cure my diabetes?', 'India', True)


def test_native_translation_preserves_issue_identity_claim_links_and_fact_values():
    from backend.languages import LanguageSupport
    service, _, _, _ = pipeline()
    original = service.chat(ChatRequest(question=TEA))
    texts = [original.message, original.classification.category, original.classification.rationale,
        *[claim.text for claim in original.claims], *original.limitations, *[step.label for step in original.next_steps],
        *[text for issue in original.coverage for text in (issue.title, issue.note)], *original.fact_notes,
        original.disclaimer, original.evidence_status]
    provider = Mock(); provider.check_support.return_value = True
    provider._request.return_value = {'candidates':[{'finishReason':'STOP','content':{'parts':[{'text':json.dumps({'texts':['पडताळणी आवश्यक आहे.'] * len(texts)})}]}}]}
    language = LanguageSupport(Settings(_env_file=None)); language.providers = lambda:[provider]
    translated = language.localize(original, 'mr')
    assert translated.language_status == 'translated_checked'
    assert translated.coverage[0].title == 'पडताळणी आवश्यक आहे.'
    assert translated.coverage[0].claim_indices == original.coverage[0].claim_indices
    assert translated.coverage[0].evidence_ids == original.coverage[0].evidence_ids
    assert translated.coverage[0].status == original.coverage[0].status
    assert translated.facts_used == original.facts_used
    assert translated.claims[0].supporting_quote == original.claims[0].supporting_quote
    assert len(provider.check_support.call_args.kwargs['translation_pairs']) == len(texts)
