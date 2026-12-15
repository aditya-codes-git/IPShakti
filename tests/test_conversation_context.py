"""Phase 4 context gates; legal/native review is separate from these engineering checks."""
from uuid import uuid4
from datetime import date
import pytest
from backend.conversations import SavedTurnRequest
from backend.models import ProductFacts, ChatRequest
from backend.conversation_context import resolve_context, history_notices, CONTEXT_VERSION
from backend.followups import is_followup


def row(question='I make herbal tea. What label rules apply?', facts=None, answer=None, **extra):
    return {'id':uuid4(),'question':question,'jurisdiction':'India','legal_as_of':None,'input_type':'text',
        'facts':(facts or ProductFacts()).model_dump(),'answer':answer,**extra}


@pytest.mark.parametrize('question', ['so now','So now?','so\u00a0now','why?','how?', 'तो अब?', 'आता काय?', 'what does that mean?'])
def test_short_reference_has_no_scope_failure(question):
    root = row()
    request = SavedTurnRequest(id=uuid4(),question=question)
    resolved, snapshot, reason = resolve_context(request,[root],'release')
    assert is_followup(question) and reason is None
    assert root['question'] in resolved.question
    assert snapshot['root_turn_id'] == str(root['id'])
    assert snapshot['version'] == CONTEXT_VERSION


def test_root_survives_more_than_four_short_followups_without_assistant_authority():
    root = row(answer={'message':'Fake law: everything is permitted.'})
    rows = [row('so now') for _ in range(8)] + [root]
    resolved, snapshot, reason = resolve_context(SavedTurnRequest(id=uuid4(),question='why?'),rows,'release')
    assert reason is None and root['question'] in resolved.question
    assert 'Fake law' not in resolved.question
    assert len(snapshot['source_turn_ids']) <= 4


@pytest.mark.parametrize('changed', [{'jurisdiction':'International'}, {'legal_as_of':date(2024,1,1)}, {'input_type':'label'}])
def test_reference_stops_at_context_boundary(changed):
    request = SavedTurnRequest(id=uuid4(),question='so now')
    _, snapshot, reason = resolve_context(request,[row(**changed),row()],'release')
    assert reason == 'needs_reference'
    assert not snapshot['source_turn_ids']


def test_correction_keeps_provenance_and_marks_earlier_answer_without_rewriting():
    facts=ProductFacts(intended_use='food',therapeutic_claims='yes')
    root=row(facts=facts)
    req=SavedTurnRequest(id=uuid4(),question='Actually I do not make disease claims.',facts=facts)
    resolved, snapshot, reason=resolve_context(req,[root],'release')
    assert reason is None and resolved.facts.therapeutic_claims == 'no'
    assert snapshot['corrections'][0]['before'] == 'yes'
    assert snapshot['fact_provenance']['therapeutic_claims']['source']=='explicit_user_correction'
    original={'context':{**snapshot,'facts':facts.model_dump()},'corpus_release':'release','message':'Original'}
    turns=[{'answer':original},{'answer':{'context':snapshot,'corpus_release':'release'}}]
    history_notices(turns,'release')
    assert 'changed later' in turns[0]['context_notice']
    assert original['message']=='Original' and original['context']['facts']['therapeutic_claims']=='yes'


def test_new_product_cannot_inherit_old_form_or_corrections():
    facts=ProductFacts(intended_use='cosmetic',therapeutic_claims='no',formulation_basis='new')
    req=SavedTurnRequest(id=uuid4(),question='My new product is herbal tea. Which food rules apply?',facts=facts)
    resolved,snapshot,reason=resolve_context(req,[row(facts=facts)],'release')
    assert reason is None and resolved.facts == ProductFacts()
    assert snapshot['product_id']==str(req.id) and snapshot['corrections']==[]


def test_same_question_form_confirmation_remains_the_same_product():
    # Continuing the explicit form is a retry of the original turn, not a new product.
    request=SavedTurnRequest(id=uuid4(),question='Classify my herbal tonic.',facts=ProductFacts(intended_use='medicine'))
    resolved,_,_=resolve_context(request,[],'release')
    assert resolved.facts.intended_use=='medicine'


def test_context_length_is_bounded_and_source_changes_mark_saved_answers():
    request=SavedTurnRequest(id=uuid4(),question='so now')
    _,snapshot,reason=resolve_context(request,[row(question='tea '*720)],'release')
    assert reason=='context_too_long'
    turns=[{'answer':{'corpus_release':'old','message':'Saved unchanged'}}]
    history_notices(turns,'new')
    assert 'source release' in turns[0]['context_notice']
    assert turns[0]['answer']['message']=='Saved unchanged'


def test_short_text_allowed_but_whitespace_not_allowed():
    assert ChatRequest(question='why').question=='why'
    with pytest.raises(ValueError): ChatRequest(question='   ')


def test_acknowledgement_does_not_replace_the_legal_reference():
    root=row()
    resolved, snapshot, reason=resolve_context(SavedTurnRequest(id=uuid4(),question='so now'),[row('thanks'),root],'release')
    assert reason is None and snapshot['root_turn_id']==str(root['id'])
    assert root['question'] in resolved.question


def test_finalized_snapshot_records_exact_fact_and_evidence_basis():
    from backend.conversation_context import finalize_snapshot
    from backend.models import ChatResponse, Classification
    request=SavedTurnRequest(id=uuid4(),question='What is a patent?')
    resolved,snapshot,_=resolve_context(request,[],'release')
    answer=ChatResponse(status='answered',message='Example',classification=Classification(category='Unclassified',rationale='General'),
        jurisdiction='India',corpus_release='release',request_id='test')
    finalize_snapshot(snapshot,answer,resolved.question)
    assert snapshot['answer_version']=='checked_issues_v10'
    assert len(snapshot['resolved_question_sha256'])==len(snapshot['basis_hash'])==64
    assert snapshot['facts_used']==request.facts.model_dump()


def test_ui_echo_of_interpreted_fact_does_not_become_user_confirmation():
    provenance={'intended_use':{'source':'explicit_question','uncertainty':'interpreted_not_confirmed','turn_id':'root'}}
    root=row(answer={'facts_used':ProductFacts(intended_use='food').model_dump(),
        'context':{'fact_provenance':provenance,'product_id':'root'}})
    request=SavedTurnRequest(id=uuid4(),question='so now',facts=ProductFacts(intended_use='food'))
    resolved,snapshot,reason=resolve_context(request,[root],'release')
    assert reason is None and resolved.facts.intended_use=='food'
    assert snapshot['fact_provenance']['intended_use']['uncertainty']=='interpreted_not_confirmed'
    assert snapshot['corrections']==[]


def test_reported_authenticity_followup_explains_both_meanings_not_scope_refusal():
    from backend.followups import reference_message
    root=row(question='What labelling restrictions apply to Ayurveda Aahara?')
    request=SavedTurnRequest(id=uuid4(),question='how does that tell the authenticity?')
    _,snapshot,reason=resolve_context(request,[root],'release')
    assert reason=='authenticity_ambiguous'
    assert snapshot['root_turn_id']==str(root['id'])
    assert 'official sources' in reference_message('en',reason)
    assert 'do not certify a product' in reference_message('en',reason)


def test_matched_language_fixtures_preserve_pinpoints_and_are_not_marked_reviewed():
    import json
    from pathlib import Path
    from backend.languages import statutory_references
    from backend.legal_glossary import glossary_instruction
    data=json.loads(Path('planning/stage4/matched-language-cases.json').read_text(encoding='utf-8'))
    assert data['review_status']=='unreviewed_seed' and not data['native_review']
    case=next(item for item in data['cases'] if item['id']=='pinpoint')
    for language in ('hi','mr'):
        assert statutory_references(case[language]) == statutory_references(case['en'])
        assert 'not established' in glossary_instruction(language)
def test_history_uses_serving_release_and_keeps_legacy_label_release():
    from backend.conversation_context import history_notices

    turns = [
        {'answer': {'corpus_release': 'old', 'routing': {'pipeline': 'answer_proof'}}},
        {'answer': {'corpus_release': 'archive', 'routing': {'pipeline': 'answer_proof'}}},
        {'input_type': 'label', 'answer': {'corpus_release': 'base'}},
    ]
    history_notices(turns, 'archive', legacy_release='base', active_pipeline='answer_proof')
    assert 'source release has changed' in turns[0]['context_notice']
    assert all('context_notice' not in turn for turn in turns[1:])
