"""Unseen product labels must not control regulatory research or evidence scope."""
import random
import string
from unittest.mock import Mock

import pytest

from backend.assessment import assessment_brief, category_path
from backend.classification import route_topics
from backend.models import Evidence, ProductFacts
from backend.question_planning import plan_issues, select_issue_evidence, stated_facts
from tests.test_recovery_products import pipeline
from backend.models import ChatRequest


def unseen_labels():
    rng = random.Random(26045)
    return [''.join(rng.choices(string.ascii_uppercase, k=9)) for _ in range(12)]


@pytest.mark.parametrize('name', unseen_labels())
@pytest.mark.parametrize('use,expected', [('food','food'),('medicine','ayush'),('cosmetic','ayush')])
def test_unknown_names_use_facts_not_a_product_dictionary(name, use, expected):
    facts = ProductFacts(intended_use=use)
    question = f'Which regulatory route applies to my {name}?'
    assert route_topics(question, 'India', True, facts=facts) == [expected]
    brief = assessment_brief(question, facts)
    assert brief['user_reported_facts']['intended_use'] == use
    assert 'No approval' in brief['decision_boundary']


@pytest.mark.parametrize('use', ['medicine','cosmetic'])
def test_generic_label_word_does_not_turn_a_nonfood_product_into_food(use):
    assert route_topics('What labelling requirements should I check?', 'India', True,
        facts=ProductFacts(intended_use=use)) == ['ayush']


def test_food_comparison_and_patent_question_preserve_explicit_topics():
    facts = ProductFacts(intended_use='cosmetic')
    assert set(route_topics('Compare cosmetic and food categories.', 'India', True, facts=facts)) == {'ayush','food'}
    assert route_topics('What are patent novelty requirements?', 'India', True, facts=facts) == ['patent']
    assert route_topics('Which patent category applies to my invention?', 'India', True, facts=facts) == ['patent']


@pytest.mark.parametrize('question', ['What dosage should I take?', 'Treat my symptoms.', 'Explain current law.'])
def test_fact_routing_cannot_override_existing_scope_guards(question):
    assert not route_topics(question, 'India', True, facts=ProductFacts(intended_use='food'))
    assert not route_topics('Which category applies?', 'International', True, facts=ProductFacts(intended_use='food'))


@pytest.mark.parametrize('question,use', [
    ('I make an unfamiliar blend for medicinal use.', 'medicine'),
    ('We sell a rinse as a cosmetic.', 'cosmetic'),
    ('Our serum is for skin or hair care.', 'cosmetic'),
    ('We make a material for research only.', 'research'),
])
def test_only_explicit_intent_can_fill_a_fact(question, use):
    facts, _ = stated_facts(question, ProductFacts())
    assert facts.intended_use == use
    assert facts.formulation_basis == 'unknown'


@pytest.mark.parametrize('question', ['Can I sell it as a medicine?', 'Should I market it as a cosmetic?',
    'It is not sold as a cosmetic.', 'It is not intended for medicinal use.'])
def test_questions_and_negations_do_not_confirm_an_intended_use(question):
    facts, _ = stated_facts(question, ProductFacts())
    assert facts.intended_use == 'unknown'


def source(text, locator='Section 3(a)'):
    return Evidence(id=locator, text=text, locator=locator, title='Synthetic category fixture',
        url='https://example.test/law', jurisdiction='India', version='fixture', checked_on='2026-12-12')


def test_cosmetic_criteria_cannot_borrow_an_unrelated_drug_definition():
    facts = ProductFacts(intended_use='cosmetic', therapeutic_claims='no')
    issues, _ = plan_issues('Which category applies to my unknown serum?', ['ayush'], facts=facts)
    assert [i.id for i in issues] == ['ayush_cosmetic']
    evidence, metadata, _ = select_issue_evidence(issues, [[source('Medicines manufactured according to authoritative formulae.')]])
    assert not evidence and not metadata[0]['evidence_ids']
    assert metadata[0]['required_concepts'] == ['cosmetic']


def test_eligible_cosmetic_definition_can_be_selected_without_product_specific_rules():
    issues, _ = plan_issues('Which category applies?', ['ayush'], facts=ProductFacts(intended_use='cosmetic'))
    candidate = source('A cosmetic is intended for cleansing or beautifying.', 'Section 3(aaa)')
    evidence, metadata, _ = select_issue_evidence(issues, [[candidate]])
    assert evidence == [candidate]
    assert metadata[0]['evidence_ids'] == [candidate.id]


@pytest.mark.parametrize('basis,path', [('new','new_drug'),('purified_fraction','phytopharmaceutical')])
def test_missing_new_category_criteria_remain_visible_alongside_basic_definitions(basis,path):
    facts = ProductFacts(intended_use='medicine', formulation_basis=basis)
    issues, _ = plan_issues('Which category applies to my formulation?', ['ayush'], facts=facts)
    definition = source('Medicines manufactured according to authoritative formulae.')
    _, metadata, _ = select_issue_evidence(issues, [[definition], [definition]])
    assert category_path('Which category applies?', facts) == path
    assert metadata[0]['evidence_ids']
    assert not metadata[1]['evidence_ids']


def test_existing_corpus_cannot_produce_a_cosmetic_answer_from_drug_rules():
    engine = pipeline()
    answer = engine.chat(ChatRequest(question='Which category applies to my unnamed cosmetic serum?',
        facts=ProductFacts(intended_use='cosmetic', therapeutic_claims='no')), resolved=True, skip_fact_form=True)
    assert answer.status == 'abstained' and not answer.claims
    assert answer.coverage[0].id == 'ayush_cosmetic'
    assert answer.coverage[0].status == 'coverage_gap'


def test_unknown_food_recipe_does_not_become_verified_eligibility():
    brief = assessment_brief('Can I sell my unnamed product as Ayurveda Aahara?', ProductFacts(intended_use='food'))
    assert brief['research_path'] == 'food'
    assert 'formulation_basis' in brief['unknown_facts']
    assert 'patentability determination' in brief['decision_boundary']


def test_nutraceutical_request_does_not_substitute_ayurveda_aahara_rules():
    issues, _ = plan_issues('Which category applies to my nutraceutical formulation?', ['food'],
        facts=ProductFacts(intended_use='food'))
    assert [i.id for i in issues] == ['food_nutraceutical']
    evidence, metadata, _ = select_issue_evidence(issues, [[source('Ayurveda Aahara follows authoritative recipes.', 'Regulation 2')]])
    assert not evidence and not metadata[0]['evidence_ids']


@pytest.mark.parametrize('name', unseen_labels())
def test_known_use_does_not_require_a_recognized_product_name_or_form(name):
    from backend.clarifications import product_questions
    questions = product_questions(ChatRequest(question=f'Which category applies to my {name}?',
        facts=ProductFacts(intended_use='food', therapeutic_claims='no')))
    assert [q.id for q in questions] == ['basis']


def test_cosmetic_intake_does_not_require_a_book_recipe_without_disease_claims():
    from backend.clarifications import product_questions
    from backend.conversation_memory import missing_questions
    from backend.dialogue import PlannedQuestion
    facts = ProductFacts(intended_use='cosmetic', therapeutic_claims='no')
    assert not product_questions(ChatRequest(question='Which category applies to my unnamed product?', facts=facts))
    questions = [PlannedQuestion(id='basis', question='Is your recipe from an Ayurvedic book?',options=['Yes','No'])]
    assert missing_questions(questions, facts, []) == []


def test_first_turn_explicit_unknown_is_not_asked_again_by_the_planner():
    from backend.dialogue import respond
    from tests.test_dialogue import service
    from tests.test_chat_memory import repeated_plan
    engine = service(repeated_plan())
    answer, _, _ = respond(engine, ChatRequest(question=
        "I make an unnamed product as food with no health claims. I don't know whether the recipe is from a book. Which category applies?"), [])
    assert not answer.clarification_questions


def test_complete_decisive_facts_cannot_trigger_arbitrary_followup_intake():
    from backend.dialogue import respond, PlannedQuestion
    from tests.test_dialogue import service, decision
    plan = decision('clarify', related=None, question='', message='')
    plan.questions = [PlannedQuestion(id='ingredients', question='What botanical ingredients does it contain?',options=['Plants','Other'])]
    engine = service(plan)
    answer,_,_ = respond(engine, ChatRequest(question=
        'My unfamiliar rinse is sold as a cosmetic with no health claims. Which regulatory category applies?'), [])
    assert not answer.clarification_questions
    assert answer.routing['dialogue']['clarification_gate'] == 'decisive_facts_complete_v1'


def test_generic_cosmetic_definition_and_medicine_label_require_their_own_sources():
    issues,_ = plan_issues('What is a cosmetic?', ['ayush'])
    assert [i.id for i in issues] == ['ayush_cosmetic']
    issues,_ = plan_issues('What labelling rules apply?', ['ayush'], facts=ProductFacts(intended_use='medicine'))
    assert [i.id for i in issues] == ['ayush_labels']
    selected,_,_ = select_issue_evidence(issues, [[source('Medicines follow authoritative formulae.')]])
    assert not selected


def test_semantic_facts_need_verbatim_user_provenance_and_preserve_uncertainty():
    from backend.dialogue import DialogueFact, respond
    from tests.test_dialogue import service, decision
    plan = decision('clarify',related=None,question='',message='Which details?')
    plan.task = 'product_assessment'
    plan.fact_updates = [
        DialogueFact(field='intended_use',value='food',source_quote='food ke taur par'),
        DialogueFact(field='therapeutic_claims',value='no',source_quote='koi health claim nahi'),
        DialogueFact(field='formulation_basis',value='unknown',source_quote='Recipe ka reference pata nahi'),
    ]
    engine = service(plan)
    text = 'Mera naya item food ke taur par bechunga, koi health claim nahi. Recipe ka reference pata nahi. Kaunsi category hai?'
    answer,payload,snapshot = respond(engine,ChatRequest(question=text),[])
    assert answer.status == 'answered' and not answer.clarification_questions
    assert payload.facts == ProductFacts(intended_use='food',therapeutic_claims='no')
    assert snapshot['fact_provenance']['intended_use']['source_quote'] in text
    assert any(a['field']=='formulation_basis' for a in snapshot['memory']['answered'])


def test_semantic_facts_cannot_import_an_assistant_or_invented_quote():
    from backend.dialogue import DialogueFact
    from backend.conversation_context import resolve_context
    from tests.test_dialogue import decision
    plan = decision(related=None)
    plan.fact_updates = [DialogueFact(field='formulation_basis',value='authoritative_unchanged',
        source_quote='An invented statement from elsewhere')]
    _,snapshot,_ = resolve_context(ChatRequest(question='Which category is my product?'),[], 'fixture',plan)
    assert snapshot['facts']['formulation_basis'] == 'unknown'


def test_semantic_updates_cannot_invert_a_deterministically_read_negation():
    from backend.dialogue import DialogueFact
    from backend.conversation_context import resolve_context
    from tests.test_dialogue import decision
    plan = decision(related=None)
    plan.fact_updates = [DialogueFact(field='therapeutic_claims',value='yes',source_quote='no health claims')]
    _,snapshot,_=resolve_context(ChatRequest(question='I make food with no health claims.'),[], 'fixture',plan)
    assert snapshot['facts']['therapeutic_claims']=='no'


@pytest.mark.parametrize('question', ['Packet print karne se pehle kya check karun?',
    'Kaunsi category pehle check karun?', 'Isko use karne se pehle kya dekhun?'])
def test_romanized_grammar_keeps_short_followups_in_hinglish(question):
    from backend.languages import needs_normalization, match_hindi_script
    assert needs_normalization(question)
    assert match_hindi_script(question,'en','auto') == 'hi-Latn'
    assert match_hindi_script(question,'hi-Latn','en') == 'en'


@pytest.mark.parametrize('question', ['Which source criteria are missing?', 'What evidence is still needed?',
    'Which requirements remain unresolved?'])
def test_missing_evidence_followup_does_not_reopen_product_questions(question):
    from backend.dialogue import respond
    from tests.test_dialogue import history, service
    from tests.test_chat_memory import repeated_plan
    root=history('Which nutraceutical category requirements should I check for my formulation?')
    root['facts']=ProductFacts(intended_use='food',formulation_basis='new',therapeutic_claims='no').model_dump()
    engine=service(repeated_plan())
    answer,payload,_=respond(engine,ChatRequest(question=question),[root])
    assert answer.status=='answered' and not answer.clarification_questions
    assert root['question'] in payload.question


def test_hinglish_packaging_outage_retains_owned_facts_and_subject():
    from backend.dialogue import respond
    from tests.test_dialogue import history, service, decision
    root=history('Mera item food ke taur par bechna hai. Ayurveda Aahara kaise check karun?')
    root['facts']=ProductFacts(intended_use='food',therapeutic_claims='no').model_dump()
    engine=service(decision())
    engine.dialogue_interpreter.decide.side_effect=ValueError('Planner unavailable')
    answer,payload,_=respond(engine,ChatRequest(question='Packet print karne se pehle kya check karun?'),[root])
    assert answer.status=='answered' and payload.facts.intended_use=='food'
    assert root['question'] in payload.question
    assert engine.chat.call_args.args[0].language in ('auto','hi-Latn')


def test_hinglish_new_product_cannot_use_old_packaging_facts():
    from backend.conversation_memory import obvious_reference
    from tests.test_dialogue import history
    root=history('I make a food product. Ayurveda Aahara rules?')
    request=ChatRequest(question='Mera doosra product hai, packet print karne se pehle kya check karun?')
    assert obvious_reference(request,[root]) is None


def test_normalized_user_facts_reach_intake_when_planner_omits_fact_updates():
    from backend.dialogue import respond, PlannedQuestion
    from backend.languages import LanguageSupport
    from backend.config import Settings
    from tests.test_dialogue import service, decision
    plan=decision('clarify',related=None,question='',message='Which details?')
    plan.task='product_assessment'
    plan.questions=[PlannedQuestion(id='intended_use',question='What is its intended use?',options=['Food','Medicine'])]
    engine=service(plan)
    language=LanguageSupport(Settings(_env_file=None))
    language.normalize=Mock(return_value=("I make an unnamed item as food with no health claims. I don't know which book my recipe comes from. Which category applies?",'hi','hi-Latn'))
    engine.languages=language
    answer,payload,snapshot=respond(engine,ChatRequest(question='Mera item hai, kya check karun?'),[])
    assert not answer.clarification_questions
    assert payload.facts == ProductFacts(intended_use='food',therapeutic_claims='no')
    assert snapshot['fact_provenance']['intended_use']['source']=='normalized_user_statement'
    assert any(a['field']=='formulation_basis' for a in snapshot['memory']['answered'])


@pytest.mark.parametrize('statement,basis', [
    ('I use an unchanged book recipe.', 'authoritative_unchanged'),
    ('Our product uses a modified authoritative formulation.', 'authoritative_modified'),
    ('I use a new formulation.', 'new'),
    ('Our material is a purified botanical fraction.', 'purified_fraction'),
])
def test_explicit_basis_is_a_user_statement_not_a_proof_of_category(statement,basis):
    facts, notes = stated_facts(statement, ProductFacts())
    assert facts.formulation_basis == basis and notes
    assert facts.intended_use == 'unknown'


@pytest.mark.parametrize('statement', ["I don't know whether it is a new formulation.",
    'Is this a new formulation?', 'We do not use a purified fraction.', 'I have a new product.'])
def test_uncertain_negated_or_new_product_wording_does_not_establish_basis(statement):
    facts, _ = stated_facts(statement, ProductFacts())
    assert facts.formulation_basis == 'unknown'
