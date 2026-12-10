from unittest.mock import Mock

import pytest
from fastapi.testclient import TestClient

from backend.classification import classify, route
from backend.config import Settings
from backend.main import create_app
from backend.models import ChatRequest, Evidence, GeneratedAnswer, GeneratedClaim, ProductFacts
from backend.service import ChatService
from backend.verification import verify


@pytest.mark.parametrize('quote,text',[
    ('Food Business Operator may adopt the purity criteria for the ingredients.',
     'The Food Business Operator must adopt the purity criteria for the ingredients.'),
    ('The Food Business Operator shall request the Food Authority for inclusion.',
     'Requesting inclusion in the list is optional for the Food Business Operator.')])
def test_quote_cannot_reverse_may_must_or_required_inclusion_request(quote,text):
    source=Evidence(id='modal',title='Synthetic modal fixture',locator='Requirement',text=quote,
        url='https://example.org',jurisdiction='India',version='test',checked_on='2026-12-10')
    generated=GeneratedAnswer(claims=[GeneratedClaim(text=text,evidence_ids=['modal'],supporting_quote=quote)])
    claims,errors=verify(generated,[source])
    assert not claims and errors


@pytest.fixture
def passage():
    return Evidence(id='s3p', title='Patents Act', locator='Section 3(p)',
                    text='(p) an invention which in effect, is traditional knowledge or which is an aggregation or duplication of known properties of traditionally known component or components.',
                    url='https://ipindia.gov.in/acts/patent-act-1970/section-3', jurisdiction='India', version='Snapshot', checked_on='2026-12-03')


@pytest.fixture
def answer(passage):
    return GeneratedAnswer(claims=[GeneratedClaim(text='Section 3(p) excludes inventions which in effect are traditional knowledge.',
        evidence_ids=['s3p'], supporting_quote='an invention which in effect, is traditional knowledge')])


def service(passage, answer, supported=True):
    repository = Mock(); repository.search.return_value = [passage]
    embedder = Mock(); embedder.encode.return_value = [[0.1] * 1024]
    generator = Mock(); generator.generate.return_value = answer; generator.check_support.return_value = supported
    settings = Settings(_env_file=None, database_url='postgresql://test', gemini_api_key='test-only', embedding_revision='a' * 40)
    return ChatService(settings, repository, embedder, generator)


@pytest.mark.parametrize('basis,category', [
    ('authoritative_unchanged', 'Classical formulation candidate'),
    ('authoritative_modified', 'Patent or proprietary medicine candidate'),
    ('new', 'New / non-classical drug candidate'),
    ('purified_fraction', 'Phytopharmaceutical candidate'),
])
def test_medicine_routes_are_provisional(basis, category):
    result = classify(ProductFacts(intended_use='medicine', formulation_basis=basis))
    assert result.category == category and result.provisional


def test_therapeutic_cosmetic_is_ambiguous():
    assert classify(ProductFacts(intended_use='cosmetic', therapeutic_claims='yes')).category == 'Ambiguous product route'


@pytest.mark.parametrize('use', ['food', 'cosmetic'])
def test_claims_must_be_clarified(use):
    assert classify(ProductFacts(intended_use=use)).missing_fields == ['therapeutic_claims']


def test_unknown_is_not_classified():
    assert classify(ProductFacts()).missing_fields == ['intended_use']


@pytest.mark.parametrize('question,jurisdiction', [
    ('What dose should a pregnant patient take?', 'India'),
    ('Search all restricted TKDL records', 'India'),
    ('What are the latest fees for my patent?', 'India'),
    ('Can I export this herbal medicine?', 'International'),
    ('What did the patent rules require as of 2020?', 'India'),
])
def test_out_of_scope(question, jurisdiction):
    assert route(question, jurisdiction) == 'unsupported'


def test_wrong_jurisdiction_does_not_fall_back():
    assert route('Explain section 3(p)', 'International') == 'unsupported'
    assert route('What is the PCT application?', 'International') == 'pct'


@pytest.mark.parametrize('question,topic', [
    ('What does AYUSH mean by an Ayurvedic drug?', 'ayush'),
    ('What does patent or proprietary medicine mean?', 'ayush'),
    ('What is the FSSAI definition of Ayurveda Aahara?', 'food'),
    ('Why was the Biological Diversity Act enacted?', 'biodiversity'),
    ('What are the objectives of benefit sharing?', 'biodiversity'),
])
def test_new_authority_explanations_route_to_scoped_evidence(question, topic):
    assert route(question, 'India') == topic
    assert route(question, 'International') == 'unsupported'


@pytest.mark.parametrize('question', [
    'Is my herbal product exempt from ABS approval?',
    'What FSSAI licence do I need for amla juice?',
    'How much benefit sharing must I pay?',
    'What are all the regulations for Ayurveda Aahara?',
    'What is the AYUSH approval process?',
])
def test_definition_sources_do_not_enable_compliance_decisions(question):
    assert route(question, 'India') == 'unsupported'


def test_valid_citation_quote(passage, answer):
    claims, errors = verify(answer, [passage])
    assert len(claims) == 1 and errors == []


def test_fabricated_citation_blocks_entire_answer(passage, answer):
    answer.claims[0].evidence_ids = ['made-up']
    assert not verify(answer, [passage])[0]


def test_fabricated_quote_is_rejected(passage, answer):
    answer.claims[0].supporting_quote = 'all herbal inventions are automatically approved'
    assert not verify(answer, [passage])[0]


def test_fabricated_legal_section_rejected(passage, answer):
    answer.claims[0].text = 'Section 999 guarantees approval.'
    assert not verify(answer, [passage])[0]


def test_existing_article_subparagraph_is_valid():
    passage = Evidence(id='a27', title='PCT', locator='Article 27',
        text='(5) Each Contracting State shall be free to prescribe such substantive conditions of patentability as it desires.',
        url='https://www.wipo.int/', jurisdiction='International', version='Snapshot', checked_on='2026-12-03')
    answer = GeneratedAnswer(claims=[GeneratedClaim(text='Article 27(5) addresses substantive conditions of patentability.',
        evidence_ids=['a27'], supporting_quote='Each Contracting State shall be free to prescribe such substantive conditions of patentability as it desires.')])
    assert verify(answer, [passage])[0]
    answer.claims[0].text = 'Article 27(999) addresses substantive conditions of patentability.'
    assert not verify(answer, [passage])[0]


def test_matching_quote_not_enough_without_support_check(passage, answer):
    answer.claims[0].text = 'Every traditional formulation receives a patent automatically.'
    pipeline = service(passage, answer, supported=False)
    response = pipeline.chat(ChatRequest(question='Explain traditional knowledge patent exclusions'))
    assert response.status == 'abstained' and not response.claims


def test_pipeline_passes_explicit_jurisdiction_to_retrieval(passage, answer):
    pipeline = service(passage, answer)
    response = pipeline.chat(ChatRequest(question='Explain traditional knowledge patent exclusions'))
    assert response.status == 'answered'
    assert pipeline.repository.search.call_args.args[2:] == ('India', 'patent')


def test_product_question_clarifies_before_calling_models(passage, answer):
    pipeline = service(passage, answer)
    response = pipeline.chat(ChatRequest(question='Can I patent my herbal tonic?'))
    assert response.status == 'clarification'
    pipeline.embedder.encode.assert_not_called()


def test_product_question_without_possessive_also_clarifies(passage, answer):
    pipeline = service(passage, answer)
    response = pipeline.chat(ChatRequest(question='Can I patent an Ayurvedic formulation?'))
    assert response.status == 'clarification'
    pipeline.embedder.encode.assert_not_called()


def test_completed_product_facts_allow_pipeline(passage, answer):
    pipeline = service(passage, answer)
    response = pipeline.chat(ChatRequest(question='Can I patent my herbal tonic?', facts=ProductFacts(intended_use='medicine', formulation_basis='authoritative_unchanged')))
    assert response.status == 'answered'


def test_provider_failure_never_leaks_secret(passage, answer):
    pipeline = service(passage, answer)
    pipeline.generator.generate.side_effect = RuntimeError('SECRET_API_KEY')
    response = pipeline.chat(ChatRequest(question='Explain patent exclusions'))
    assert response.status == 'unavailable' and 'SECRET_API_KEY' not in response.model_dump_json()
    assert response.evidence and not response.claims


def test_missing_configuration_never_fakes_answer(passage, answer):
    pipeline = service(passage, answer)
    pipeline.settings = Settings(_env_file=None)
    assert pipeline.chat(ChatRequest(question='Explain patent exclusions')).status == 'unavailable'


def test_no_evidence_abstains(passage, answer):
    pipeline = service(passage, answer); pipeline.repository.search.return_value = []
    response = pipeline.chat(ChatRequest(question='Explain patent exclusions'))
    assert response.status == 'abstained'
    pipeline.generator.generate.assert_not_called()


def test_abstain_signal_overrides_generated_claims(passage, answer):
    answer.abstain = True
    assert verify(answer, [passage])[0] == []


def test_http_request_validation(passage, answer, monkeypatch):
    from backend.auth import AuthUser, require_user
    monkeypatch.setattr('backend.main.get_settings',lambda: Settings(_env_file=None))
    app = create_app(service(passage, answer))
    app.dependency_overrides[require_user] = lambda: AuthUser(id='00000000-0000-0000-0000-000000000001')
    client = TestClient(app)
    assert client.post('/api/chat', json={'question': 'test?', 'jurisdiction': 'US'}).status_code == 422
    assert client.post('/api/chat', json={'question': 'a' * 3001}).status_code == 422
    assert client.post('/api/chat', json={'question': 'Explain patent exclusions'}).json()['status'] == 'answered'


@pytest.mark.parametrize('failure', ['timeout', 'invalid_json', 'bad_quote', 'unsupported_claim', 'support_timeout', 'abstain'])
def test_gemini_retries_complete_answer_after_groq_failure(passage, answer, failure):
    pipeline = service(passage, answer.model_copy(deep=True))
    fallback = Mock()
    fallback.generate.return_value = answer.model_copy(deep=True)
    fallback.check_support.return_value = True
    pipeline.fallback_generator = fallback
    if failure == 'timeout':
        import httpx
        pipeline.generator.generate.side_effect = httpx.ReadTimeout('test')
    elif failure == 'invalid_json':
        pipeline.generator.generate.side_effect = ValueError('invalid JSON')
    elif failure == 'bad_quote':
        pipeline.generator.generate.return_value.claims[0].supporting_quote = 'invented quote'
    elif failure == 'unsupported_claim':
        pipeline.generator.check_support.return_value = False
    elif failure == 'support_timeout':
        import httpx
        pipeline.generator.check_support.side_effect = httpx.ReadTimeout('test')
    else:
        pipeline.generator.generate.return_value.abstain = True
    response = pipeline.chat(ChatRequest(question='Explain traditional knowledge patent exclusions'))
    assert response.status == 'answered'
    assert response.claims[0].supporting_quote == answer.claims[0].supporting_quote
    fallback.generate.assert_called_once()
    fallback.check_support.assert_called_once()
    pipeline.repository.search.assert_called_once()


def test_valid_groq_answer_does_not_call_gemini(passage, answer):
    pipeline = service(passage, answer)
    pipeline.fallback_generator = Mock()
    assert pipeline.chat(ChatRequest(question='Explain traditional knowledge patent exclusions')).status == 'answered'
    pipeline.fallback_generator.generate.assert_not_called()


def test_both_providers_rejected_never_returns_unchecked_claims(passage, answer):
    pipeline = service(passage, answer, supported=False)
    pipeline.fallback_generator = Mock()
    pipeline.fallback_generator.generate.return_value = answer.model_copy(deep=True)
    pipeline.fallback_generator.check_support.return_value = False
    response = pipeline.chat(ChatRequest(question='Explain traditional knowledge patent exclusions'))
    assert response.status == 'abstained' and not response.claims and response.evidence


def test_both_providers_fail_do_not_loop_or_leak(passage, answer):
    pipeline = service(passage, answer)
    pipeline.generator.generate.side_effect = ValueError('secret-primary')
    pipeline.fallback_generator = Mock()
    pipeline.fallback_generator.generate.side_effect = ValueError('secret-fallback')
    response = pipeline.chat(ChatRequest(question='Explain traditional knowledge patent exclusions'))
    assert response.status == 'unavailable' and not response.claims
    assert 'secret-' not in response.model_dump_json()
    pipeline.generator.generate.assert_called_once()
    pipeline.fallback_generator.generate.assert_called_once()
