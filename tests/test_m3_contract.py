"""Independent navigation and evidence contract. No legal gold labels."""
import pytest
from backend.models import ChatRequest, ProductFacts
from tests.test_issue_planning import pipeline


def test_exact_search_avoids_remote_embedding():
    service,repo,embed,_=pipeline()
    service.chat(ChatRequest(question='Explain Ayurveda Aahara Regulation 13 and Regulation 4.'))
    assert repo.search.call_count==2
    embed.encode.assert_not_called()


@pytest.mark.parametrize('use,basis,expected',[
    ('medicine','authoritative_unchanged','classical'),
    ('medicine','authoritative_modified','proprietary'),
    ('medicine','new','new_drug'),
    ('medicine','purified_fraction','phytopharmaceutical'),
    ('food','new','food'),('cosmetic','unknown','cosmetic')])
def test_route_is_only_a_research_target(use,basis,expected):
    from backend.assessment import assess
    facts=ProductFacts(intended_use=use,formulation_basis=basis,therapeutic_claims='no')
    result=assess(facts,{})
    assert result['route']==expected and result['version']==2
    assert {'ip','abs','marketing'} <= set(result['checks'])
    assert all(item['status']=='coverage_gap' for item in result['checks'].values())
    assert not result['claims']


def test_contradictions_and_unknowns():
    from backend.assessment import assess
    facts=ProductFacts(intended_use='medicine',formulation_basis='authoritative_unchanged')
    for field in ('method_changed','ingredient_substitution','new_indication'):
        assert assess(facts,{field:'yes'})['route']=='unresolved'
    for use in ('food','cosmetic'):
        assert assess(ProductFacts(intended_use=use,therapeutic_claims='yes'),{})['route']=='unresolved'
    assert assess(ProductFacts(intended_use='research'),{})['route']=='research'
    assert assess(ProductFacts(),{'intended_use':'unknown'})['questions']==[]


def test_no_repeat_or_label_inference():
    from backend.assessment import assess
    values={'proposed_wording':'example','method_changed':'unknown'}
    result=assess(ProductFacts(intended_use='medicine',formulation_basis='authoritative_unchanged'),values)
    assert not result['facts'].get('confirmed_label')
    assert 'method_changed' not in result['questions']
    assert result['facts']['method_changed']=='unknown'


def test_abs_check_does_not_infer_exemption():
    from backend.assessment import assess
    result=assess(ProductFacts(intended_use='research'),dict(actor='cultivator',transfer='yes',
        recipient='foreign',ip_stage='filing',resource='plant',source='cultivated'))
    assert {'control','origin','access_date','community_knowledge','commercial_use'} <= set(result['checks']['abs']['missing'])
    assert result['checks']['abs']['status']=='coverage_gap'
