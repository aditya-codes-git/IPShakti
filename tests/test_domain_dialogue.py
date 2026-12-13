from unittest.mock import patch
import pytest

from backend.models import ChatRequest
from backend.domain_scope import DIRECTORY, INTERNATIONAL
from tests.test_milestone_acceptance import app, row


def intent(domain, search='How is the question resolved?', **kwargs):
    return dict(search=search,domains=[domain],action='research',reference='none',
                language='en',fact_updates=[],clarification='',**kwargs)


@pytest.mark.parametrize('domain',DIRECTORY)
def test_unreleased_domains_cannot_substitute_nearby_law(domain):
    scope='International' if domain in INTERNATIONAL else 'India'
    engine=app()
    with patch('backend.dialogue.read_object',return_value=intent(domain)):
        answer,_,_=engine.respond(ChatRequest(question='Could our cooperative use that protection?',jurisdiction=scope),[])
    assert answer.status=='abstained' and not answer.claims and not answer.evidence
    assert answer.next_steps and all(step.url.startswith('https://') for step in answer.next_steps)
    engine.repository.search.assert_not_called()


@pytest.mark.parametrize('domain',['copyright','nagoya'])
def test_newly_reviewed_topic_uses_normal_retrieval_and_manifest(domain):
    scope='International' if domain in INTERNATIONAL else 'India'
    passage=row('Test provision',scope)
    passage.provenance={'manifest':'one'}
    engine=app([passage])
    engine.settings.knowledge_channel='checked'
    engine.settings.knowledge_enabled=True
    engine.repository.eligible_topics.return_value={domain}
    engine.repository.evidence_still_eligible.return_value=True
    with patch('backend.dialogue.read_object',return_value=intent(domain)):
        answer,_,_=engine.respond(ChatRequest(question='Which conditions govern this arrangement?',jurisdiction=scope),[])
    assert answer.status=='answered' and answer.claims
    assert engine.repository.search.call_args.args[3]==domain
    assert answer.retrieval['manifest']=='one'
    assert engine.repository.evidence_still_eligible.call_args.kwargs['manifest']=='one'


def test_unrelated_recipe_excluded_from_general_food_search():
    engine=app([row('Recipe 17 · A sweet made from nuts · PDF page 5')])
    engine.settings.knowledge_enabled=True
    engine.settings.knowledge_extra_release='knowledge-aahara-fixture'
    answer=engine.chat(ChatRequest(question='How are nuts used in food?'))
    assert not answer.claims
    engine.generator.generate.assert_not_called()


def test_false_quote_cannot_set_use():
    from backend.dialogue import TurnIntent
    data=intent('food')
    data.update(action='classify_product',fact_updates=[dict(field='intended_use',value='food',
                                                            source_quote='I eat this')])
    parsed=TurnIntent.model_validate(data).decision('My new product contains an unfamiliar plant.')
    assert not parsed.fact_updates and parsed.kind=='clarify'


@pytest.mark.parametrize('assertion', [
    'The deposit will be recognized in every state.',
    'This process lacks novelty.',
    'The rule requires an application for inclusion.',
])
def test_genuine_quote_cannot_support_unrelated_legal_test(assertion):
    from backend.verification import verify
    from backend.models import GeneratedAnswer, GeneratedClaim
    source = row('Section 5',text='An application may be made in the prescribed form.')
    claim = GeneratedClaim(text=assertion,evidence_ids=[source.id],supporting_quote=source.text)
    claims, errors = verify(GeneratedAnswer(claims=[claim]),[source])
    assert errors and not claims


def test_explicit_instrument_overrides_inferred_domain():
    engine=app()
    with patch('backend.dialogue.read_object',return_value=intent('food')):
        answer,_,_=engine.respond(ChatRequest(question='Does the Drugs and Magic Remedies Act cover this poster?'),[])
    assert answer.status=='abstained' and answer.routing['domains']==['drug_advertising']
    engine.repository.search.assert_not_called()


def test_review_change_during_generation_discards_excerpts():
    from tests.test_conversational_guidance import oil
    from backend.product_guidance import FSSAI
    import json
    from pathlib import Path
    from backend.models import Evidence
    data=json.loads(Path('deployment/phase1-corpus.json').read_text(encoding='utf8'))
    source=next(s for s in data['sources'] if s['url']==FSSAI)
    docs=[Evidence(**{**source,**c}) for c in data['chunks']
          if c['source_id']==source['id'] and c['locator'].startswith('Regulation 2 ')]
    assert docs
    engine=app()
    engine.settings.knowledge_enabled=True
    engine.repository.search_lexical.return_value=docs
    engine.repository.evidence_still_eligible.side_effect=[True,False]
    result=oil(engine,[])
    assert result.status=='abstained' and not result.claims and not result.evidence


def test_related_rule_does_not_answer_missing_subject():
    engine=app([row('Article 6','International','An application may describe a regional right in writing.')])
    with patch('backend.dialogue.read_object',return_value=intent('pct','Does a deposit qualify?')):
        answer,_,_=engine.respond(ChatRequest(question='Does a deposit qualify?',jurisdiction='International'),[])
    assert answer.status=='abstained' and not answer.claims


def test_planner_expansion_is_not_a_user_requested_condition():
    engine=app([row('Section 8',text='A synthetic condition applies only to this type of application.')])
    with patch('backend.dialogue.read_object',return_value=intent('patent','What about novelty for this application?')):
        answer,_,_=engine.respond(ChatRequest(question='Which condition applies to this application?'),[])
    assert answer.status=='answered' and answer.claims
