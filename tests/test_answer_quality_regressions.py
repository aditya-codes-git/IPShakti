"""Reported answer-quality failures: status, issue attribution and modal scope."""
from unittest.mock import Mock
import json

import pytest

from backend.answer_coverage import claim_key, issue_coverage, ordered_claims
from backend.dialogue import respond
from backend.models import ChatRequest, Evidence, GeneratedAnswer, GeneratedClaim, ProductFacts, VerifiedClaim
from backend.question_planning import plan_issues, select_issue_evidence
from backend.verification import verify
from tests.test_dialogue import history, service, decision
from tests.test_chat_memory import saved


def assessment():
    row=history('I make a botanical cleansing foam for cosmetic use, with no health claims. Which regulatory category should I investigate?')
    row['facts']=ProductFacts(intended_use='cosmetic',therapeutic_claims='no').model_dump()
    row['answer'].update(status='abstained',corpus_release='release',retrieval={'topics':['ayush']},
        coverage=[{'id':'ayush_cosmetic','title':'Cosmetic category criteria','status':'coverage_gap',
            'note':'No suitable passage was selected.','claim_indices':[],'evidence_ids':[]}])
    return row


def test_missing_evidence_and_definition_sufficiency_are_answered_from_owned_status():
    root=assessment()
    engine=service(decision(),root)
    request=ChatRequest(question='What evidence is missing?')
    answer,_,_=respond(engine,request,[root])
    assert answer.status=='answered' and not answer.claims and not answer.coverage
    assert 'Cosmetic category criteria' in answer.message and 'source-evidence gap' in answer.message
    assert 'no new legal verification' in answer.evidence_status.lower()
    completed=saved(request,answer)
    answer,_,_=respond(engine,ChatRequest(question='Can you establish that category using only an Ayurvedic medicine definition?'),[completed,root])
    assert answer.message.startswith('Not from the evidence selected so far.')
    engine.chat.assert_not_called()
    engine.dialogue_interpreter.decide.assert_not_called()


def test_unresolved_requirements_are_listed_without_regenerating_rules():
    root=assessment()
    root['answer']['coverage']=[{'id':'food_category','title':'Recipe eligibility','status':'needs_information',
        'note':'The recipe, authoritative reference and applicable category have not been established.',
        'claim_indices':[],'evidence_ids':[]}]
    engine=service(decision(),root)
    answer,_,_=respond(engine,ChatRequest(question='Which requirements remain unresolved?'),[root])
    assert root['answer']['coverage'][0]['note'] in answer.message
    assert not answer.claims
    engine.chat.assert_not_called()


def test_status_does_not_cross_a_new_product_boundary():
    from backend.research_status import status_reference
    root=assessment()
    newer=history('My new product is a food.')
    assert status_reference(ChatRequest(question='What evidence is missing?'),[newer,root]) is None


def test_latest_label_check_does_not_erase_earlier_unresolved_recipe_requirements():
    from uuid import uuid4
    root=assessment()
    product=str(root['id'])
    root['answer']['context']={'product_id':product}
    root['answer']['coverage'][0].update(id='food_category',title='Recipe eligibility',
        status='needs_information',note='The recipe reference remains unknown.')
    newer=assessment()
    newer['answer']['context']={'product_id':product}
    newer['answer']['coverage'][0].update(id='food_labels',title='Pack check',status='partial',note='The actual pack was not checked.')
    engine=service(decision(),newer)
    answer,_,_=respond(engine,ChatRequest(question='Which requirements remain unresolved?'),[newer,root])
    assert 'The recipe reference remains unknown.' in answer.message
    assert 'The actual pack was not checked.' in answer.message
    engine.chat.assert_not_called()


def test_no_health_claims_does_not_invent_a_claim_clearance_issue():
    issues,_=plan_issues('I make food without health claims. What should I check before calling it Ayurveda Aahara?',
        ['food'],recipe_catalog=True)
    assert 'food_claims' not in [i.id for i in issues]


def test_definition_accepts_a_selected_definition_order_without_rule_three():
    text='(b) Definition: "Ayurveda Aahara" means a food prepared using authoritative recipes.'
    source=Evidence(id='order',title='Definition order',locator='Order paragraph (b)',text=text,
        jurisdiction='India',version='fixture',checked_on='2026-12-12',url='https://example.test/order')
    issues,_=plan_issues('What is Ayurveda Aahara?',['food'])
    evidence,metadata,_=select_issue_evidence(issues,[[source]])
    claim=VerifiedClaim(text='Ayurveda Aahara is a defined food category.',evidence_ids=['order'],supporting_quote=text)
    coverage=issue_coverage(issues,metadata,[claim],{claim_key(claim):['food_category']},evidence=evidence)
    assert coverage[0].status=='supported_points' and coverage[0].claim_indices==[0]
    assert not metadata[0]['missing_anchors']


def test_typography_normalization_does_not_drop_a_verified_claims_issue_assignment():
    source=Evidence(id='rule',title='Rule',locator='Regulation 2',text='“Ayurveda Aahara” means food prepared under the specified conditions.',
        jurisdiction='India',version='fixture',checked_on='2026-12-12',url='https://example.test/rule')
    generated=GeneratedClaim(text='A narrow definition applies.',evidence_ids=['rule'],
        supporting_quote='"AYURVEDA AAHARA" means food prepared under the specified conditions.')
    claims,errors=verify(GeneratedAnswer(claims=[generated]),[source])
    assert not errors and claim_key(generated)==claim_key(claims[0])


def test_packet_task_does_not_repeat_old_recipe_and_claim_issues():
    question=('I make a food using a recipe and want to sell it as Ayurveda Aahara with no health claims.'
        '\nCurrent request: What should I check before printing the packet?')
    issues,_=plan_issues(question,['food'],recipe_catalog=True)
    assert [i.id for i in issues]==['food_labels']


def test_retrieved_recipe_neighbour_is_not_sent_as_label_evidence():
    from tests.test_issue_planning import source
    issues,_=plan_issues('What should I check before printing the packet?',['food'])
    evidence,metadata,size=select_issue_evidence(issues,[[source(2),source(13),source(3)]])
    assert [e.id for e in evidence]==['r13'] and size==len(source(13).text)


def test_shared_ingredients_do_not_turn_a_different_recipe_into_a_product_match():
    from backend.question_planning import recipe_requested
    source=Evidence(id='recipe',title='Official recipe',locator='Recipe 20.10 · Tila Modaka (Sweet Sesame Balls) · PDF page 144',
        text='Sesame and jaggery are used in this recipe.',jurisdiction='India',version='fixture',checked_on='2026-12-12',url='https://example.test/recipe')
    assert not recipe_requested(source,'I make roasted millet bites with sesame and jaggery. What should I check?')
    assert recipe_requested(source,'Is Tila Modaka listed?')
    assert recipe_requested(source,'What does Recipe 20.10 say?')
    assert recipe_requested(source,'Show some recipes listed as Ayurveda Aahara.')


def test_grouping_verified_claims_preserves_all_claims_and_final_indices():
    from tests.test_issue_planning import source
    issues,_=plan_issues('Ayurveda Aahara category and disease claims',['food'])
    claims=[VerifiedClaim(text=f'Checked point {i}.',evidence_ids=[f'r{r}'],supporting_quote=source(r).text)
        for i,r in enumerate([2,8,3])]
    mapping={claim_key(c):[ident] for c,ident in zip(claims,['food_category','food_claims','food_category'])}
    grouped=ordered_claims(issues,claims,mapping)
    assert grouped==[claims[0],claims[2],claims[1]]
    assert len(grouped)==len(claims)


@pytest.mark.parametrize('text',[
    'Health claims or disease-related claims are prohibited; labels must not claim to treat disease.',
    'The product must fall within one of the category A recipes listed by FSSAI.',
    'The product must follow Schedule B; if it is not listed, request inclusion.',
])
def test_reported_claim_overstatements_fail_even_with_a_real_quote(text):
    quote='The Category A list is not exhaustive. An unlisted Ayurveda Aahara shall request inclusion with Schedule A literature.'
    if text.startswith('Health'):
        quote='Labelling shall not claim prevention, treatment or cure of human disease. Health claims require approval.'
    source=Evidence(id='rule',title='Synthetic rule',locator='Order paragraph 3',text=quote,
        jurisdiction='India',version='fixture',checked_on='2026-12-12',url='https://example.test/rule')
    claims,errors=verify(GeneratedAnswer(claims=[GeneratedClaim(text=text,evidence_ids=['rule'],supporting_quote=quote)]),[source])
    assert not claims and errors


@pytest.mark.parametrize('assertion,accepted',[
    ('Under the Drugs and Cosmetics Act, an Ayurvedic drug is a medicine intended to treat disease.', True),
    ('Under the Drugs and Cosmetics Act, this foam is a cosmetic.', False),
])
def test_statute_title_is_not_itself_a_cosmetic_category_assertion(assertion,accepted):
    quote='An Ayurvedic drug is a medicine intended to treat disease.'
    source=Evidence(id='rule',title='Synthetic definition',locator='Section 3(a)',text=quote,
        jurisdiction='India',version='fixture',checked_on='2026-12-12',url='https://example.test/rule')
    claims,errors=verify(GeneratedAnswer(claims=[GeneratedClaim(text=assertion,evidence_ids=['rule'],supporting_quote=quote)]),[source])
    assert bool(claims)==accepted
    assert bool(errors)!=accepted


def test_simplification_keeps_comparison_as_the_requested_task():
    question=('What is Ayurveda Aahara?\nCurrent request: How is it different from Ayurvedic medicine?'
        '\nCurrent request: Explain that in simple words please.')
    issues,_=plan_issues(question,['food','ayush'])
    assert issues[0].title=='Food category distinction'


@pytest.mark.parametrize('question', ['explain that in simple words please',
    'Could you please explain that in plain language?', 'Make that simpler, please.', 'Simplify that please.'])
def test_polite_simplification_cannot_revert_to_an_older_definition(question):
    from tests.test_chat_memory import saved
    root=history('What is Ayurveda Aahara?')
    engine=service(decision(question='How is Ayurveda Aahara different from Ayurvedic medicine?'),root)
    request=ChatRequest(question='How is it different from Ayurvedic medicine?')
    answer,_,_=respond(engine,request,[root])
    comparison=saved(request,answer)
    engine.dialogue_interpreter.decide.return_value=(decision(question='Explain Ayurveda Aahara.'),root,{})
    _,payload,_=respond(engine,ChatRequest(question=question),[comparison,root])
    assert 'different from Ayurvedic medicine' in payload.question


@pytest.mark.parametrize('kind', ['legal','clarify'])
def test_anaphoric_comparison_resolves_history_even_when_plan_is_already_legal(kind):
    root=history('What is Ayurveda Aahara?')
    plan=decision(kind,related=None,question='What product are you referring to when asking about Ayurvedic medicines?',message='')
    engine=service(plan)
    answer,payload,_=respond(engine,ChatRequest(question='how is it different from ayurvedic medicine?'),[root])
    assert answer.status=='answered'
    assert root['question'] in payload.question
    assert 'What product are you referring' not in payload.question
    from backend.classification import route_topics
    assert set(route_topics(payload.question,'India',True))=={'food','ayush'}


def test_comparison_planner_outage_does_not_drop_the_established_framework():
    from backend.classification import route_topics
    root=history('What is Ayurveda Aahara?')
    engine=service(decision())
    engine.dialogue_interpreter.decide.side_effect=ValueError('Planner unavailable')
    answer,payload,_=respond(engine,ChatRequest(question='How is it different from Ayurvedic medicine?'),[root])
    assert answer.status=='answered'
    assert set(route_topics(payload.question,'India',True))=={'food','ayush'}


def test_plain_language_request_is_explicit_in_the_generation_contract():
    from backend.generation import Generator
    from backend.config import Settings
    from backend.corpus_profiles import PHASE1_RELEASE
    generator=Generator(Settings(_env_file=None,corpus_release=PHASE1_RELEASE))
    def request(system,packet,schema,tokens):
        assert packet['presentation_request']['style']=='plain everyday language'
        assert 'Do not repeat a long statutory definition' in system
        return {'candidates':[{'finishReason':'STOP','content':{'parts':[{'text':json.dumps({'claims':[], 'limitations':[], 'abstain':True})}]}}]}
    generator._request=Mock(side_effect=request)
    from tests.test_issue_planning import source
    generator.generate('Explain that in simple words please.',ProductFacts(),'India',[source(2)])


def test_repeating_an_unasked_legal_catalogue_is_not_a_plain_explanation():
    from backend.generation import validate_plain_presentation
    from backend.generation_recovery import PresentationError
    answer=GeneratedAnswer(claims=[GeneratedClaim(text='The food excludes narcotics, psychotropic substances, bhasma and pishti.',
        evidence_ids=['rule'],supporting_quote='A source quotation containing relevant context.')])
    with pytest.raises(PresentationError):
        validate_plain_presentation(answer,'How is it different from medicine?\nCurrent request: Explain that in simple words please.')
    validate_plain_presentation(answer,'Explain the exclusions for narcotics, bhasma and pishti in simple words.')


def test_plain_explanation_redraft_uses_existing_bounded_recovery():
    from backend.generation_recovery import PresentationError
    from backend.models import PlannedGeneratedAnswer, PlannedGeneratedClaim
    from tests.test_issue_planning import pipeline, source
    from backend.models import ChatRequest
    engine,repo,embedder,generator=pipeline()
    repo.search.side_effect=lambda *args,**kwargs:[source(2)]
    embedder.encode.side_effect=lambda texts:[[.1]*1024 for _ in texts]
    generated=PlannedGeneratedAnswer(claims=[PlannedGeneratedClaim(text='A narrow supported point applies.',
        evidence_ids=['r2'],supporting_quote=source(2).text,issue_ids=['food_scope'])])
    generator.generate.side_effect=[PresentationError(['Use simple words; retain material conditions.']),generated]
    answer=engine.chat(ChatRequest(question='Explain Ayurveda Aahara in simple words.'))
    assert answer.status=='answered'
    assert generator.generate.call_count==2
    assert generator.generate.call_args.kwargs['repair_feedback']==['Use simple words; retain material conditions.']


def test_research_status_remains_readable_by_existing_english_speech_path():
    from backend.speech_jobs import spoken_text
    text='Your recipe reference remains unknown. No new legal verification was performed.'
    assert spoken_text({'status':'answered','language':'en','claims':[],'message':text,
        'routing':{'dialogue':{'kind':'research_status'}}})==text
