import json
from unittest.mock import Mock

import httpx
import pytest

from backend.config import Settings
from backend.languages import LanguageSupport, needs_normalization
from backend.model_routing import question_difficulty
from backend.models import ChatRequest, ChatResponse, Classification, Evidence, GeneratedAnswer, GeneratedClaim, VerifiedClaim
from backend.service import ChatService


@pytest.mark.parametrize('question,topics,personal,expected', [
    ('What does Section 3(p) say about traditional knowledge?', ['patent'], False, 'nvidia'),
    ('What is the PCT?', ['pct'], False, 'nvidia'),
    ('Explain the biodiversity objectives.', ['biodiversity'], False, 'nvidia'),
    ('Compare patent protection and food label disease claims.', ['patent','food'], False, 'groq'),
    ('Does a patent automatically permit a disease claim?', ['food'], False, 'groq'),
    ('Can I patent my modified formulation?', ['patent'], True, 'groq'),
    ('Compare Section 3(p) and Section 3(e)', ['patent'], False, 'groq'),
    ('If my product is food, what restrictions apply?', ['food'], False, 'groq'),
])
def test_difficulty_rules(question, topics, personal, expected):
    assert question_difficulty(question, topics, personal)['preferred_provider'] == expected


def pipeline():
    evidence = Evidence(id='s3p', title='Patents Act', locator='Section 3(p)', text='Traditional knowledge is excluded from patent protection.',
                        url='https://example.org', jurisdiction='India', version='test', checked_on='2026-12-03')
    answer = GeneratedAnswer(claims=[GeneratedClaim(text='Section 3(p) excludes traditional knowledge.', evidence_ids=['s3p'], supporting_quote=evidence.text)])
    providers = [Mock(provider='groq'), Mock(provider='nvidia')]
    for provider in providers:
        provider.generate.return_value = answer
        provider.check_support.return_value = True
    repository = Mock(); repository.search.return_value = [evidence]
    embedder = Mock(); embedder.encode.return_value = [[.1] * 1024]
    service = ChatService(Settings(_env_file=None, database_url='test', groq_api_key='test', nvidia_api_key='test', embedding_revision='test'),
                          repository, embedder, *providers, fallback_only_capacity=True)
    return service, providers


@pytest.mark.parametrize('question,selected', [('Explain Section 3(p) patent exclusions', 1), ('Compare patent exclusions and traditional knowledge', 0)])
def test_both_providers_can_be_primary(question, selected):
    service, providers = pipeline()
    result = service.chat(ChatRequest(question=question))
    assert result.status == 'answered'
    providers[selected].generate.assert_called_once()
    providers[1-selected].generate.assert_not_called()
    assert result.routing['used_provider'] == ('groq' if selected == 0 else 'nvidia')
    assert not result.routing['capacity_fallback']


@pytest.mark.parametrize('question,selected', [('Explain traditional knowledge patent exclusions', 1), ('Compare patent exclusions and traditional knowledge', 0)])
def test_capacity_fallback_in_both_directions(question, selected):
    service, providers = pipeline()
    request = httpx.Request('POST', 'https://example.org')
    providers[selected].generate.side_effect = httpx.HTTPStatusError('private detail', request=request, response=httpx.Response(429, request=request))
    result = service.chat(ChatRequest(question=question))
    assert result.status == 'answered' and result.routing['capacity_fallback']
    providers[1-selected].generate.assert_called_once()


def test_outbound_nvidia_auth_error_recovers_via_groq():
    service, providers = pipeline()
    request = httpx.Request('POST', 'https://example.org')
    providers[1].generate.side_effect = httpx.HTTPStatusError('secret', request=request, response=httpx.Response(401, request=request))
    result = service.chat(ChatRequest(question='Explain traditional knowledge patent exclusions'))
    assert result.status == 'answered'
    providers[0].generate.assert_called_once()
    assert 'secret' not in result.model_dump_json()


def test_simple_question_escalates_to_groq_when_nemotron_output_fails_validation():
    service, providers = pipeline()
    providers[1].generate.side_effect = ValueError('Invalid structured output')
    result = service.chat(ChatRequest(question='Explain traditional knowledge patent exclusions'))
    assert result.status == 'answered'
    assert result.routing['preferred_provider'] == 'nvidia'
    assert result.routing['used_provider'] == 'groq' and result.routing['quality_escalation']
    assert not result.routing['capacity_fallback']
    providers[0].generate.assert_called_once()


def envelope(value):
    return {'candidates':[{'finishReason':'STOP','content':{'parts':[{'text':json.dumps(value, ensure_ascii=False)}]}}]}


def test_english_does_not_call_language_model():
    language = LanguageSupport(Settings(_env_file=None))
    language.providers = Mock(side_effect=AssertionError('No extra routing/translation inference for English'))
    assert language.normalize('What does Section 3(p) say?', 'auto') == ('What does Section 3(p) say?', 'en', 'en')


@pytest.mark.parametrize('question', ['पारंपरिक ज्ञानाचे पेटंट मिळू शकते का?', 'परंपरागत ज्ञान के पेटेंट नियम क्या हैं?', 'mere tonic ka patent kya hai?', 'Explain PCT in Marathi'])
def test_native_and_mixed_questions_trigger_normalization(question):
    assert needs_normalization(question)


def test_normalization_preserves_language_and_explicit_override():
    language = LanguageSupport(Settings(_env_file=None))
    provider = Mock(); provider._request.return_value = envelope({'language':'mr','response_language':'mr','english_question':'What does Section 3(p) say about traditional knowledge?'})
    language.providers = lambda: [provider]
    assert language.normalize('पारंपरिक ज्ञानासाठी Section 3(p) काय सांगते?', 'auto')[1:] == ('mr','mr')
    assert language.normalize('पारंपरिक ज्ञानासाठी Section 3(p) काय सांगते?', 'en')[2] == 'en'


def test_original_script_embedded_english_query_used_for_scope_and_keywords():
    service, providers = pipeline()
    original = 'परंपरागत ज्ञान के पेटेंट नियम क्या हैं?'
    service.languages.normalize = Mock(return_value=('Explain traditional knowledge patent exclusions', 'hi', 'hi'))
    service.languages.localize = Mock(side_effect=lambda answer, language: answer)
    result = service.chat(ChatRequest(question=original))
    assert result.status == 'answered'
    service.embedder.encode.assert_called_once_with([original])
    assert service.repository.search.call_args.args[0] == 'Explain traditional knowledge patent exclusions'
    providers[1].generate.assert_called_once()


def english_response():
    service, _ = pipeline()
    return service.chat(ChatRequest(question='Explain traditional knowledge patent exclusions'))


def translated_payload(answer):
    texts = ['स्रोतांवर आधारित मार्गदर्शन.', 'अद्याप वर्गीकरण नाही', 'सामान्य स्पष्टीकरण.', 'Section 3(p) पारंपरिक ज्ञानाला पेटंटमधून वगळते.']
    texts += ['कायदेशीर पडताळणी आवश्यक आहे.'] * len(answer.limitations)
    texts += ['अधिकृत संकेतस्थळ'] * len(answer.next_steps)
    texts += ['ही कायदेशीर सल्लामसलत नाही.', 'निवडक स्रोत']
    return {'texts': texts}


def test_translation_preserves_quotes_sources_and_routing():
    original = english_response()
    language = LanguageSupport(Settings(_env_file=None))
    provider = Mock(); provider._request.return_value = envelope(translated_payload(original)); provider.check_support.return_value = True
    language.providers = lambda: [provider]
    translated = language.localize(original, 'mr')
    assert translated.language == 'mr' and translated.language_status == 'translated_checked'
    assert translated.claims[0].supporting_quote == original.claims[0].supporting_quote
    assert translated.claims[0].evidence_ids == original.claims[0].evidence_ids
    assert translated.evidence == original.evidence and translated.routing == original.routing
    assert provider.check_support.call_args.kwargs['expected_language'] == 'Marathi'
    assert len(provider.check_support.call_args.kwargs['translation_pairs']) == len(translated_payload(original)['texts'])


@pytest.mark.parametrize('failure', ['unsupported', 'number_changed', 'pinpoint_changed', 'wrong_script', 'wrong_count'])
def test_unchecked_translation_never_shown(failure):
    original = english_response()
    payload = translated_payload(original)
    if failure == 'number_changed': payload['texts'][3] = payload['texts'][3].replace('3(p)', '9(p)')
    if failure == 'pinpoint_changed': payload['texts'][3] = payload['texts'][3].replace('3(p)', '3(e)')
    if failure == 'wrong_script': payload['texts'][3] = 'Section 3(p) excludes traditional knowledge.'
    if failure == 'wrong_count': payload['texts'].pop()
    provider = Mock(); provider._request.return_value = envelope(payload); provider.check_support.return_value = failure != 'unsupported'
    language = LanguageSupport(Settings(_env_file=None)); language.providers = lambda: [provider]
    result = language.localize(original, 'mr')
    assert result.language == 'en' and result.language_status == 'translation_unavailable'
    assert result.claims == original.claims


def test_normalization_outage_fails_closed_without_english_only_routing():
    service, providers = pipeline()
    service.languages.normalize = Mock(side_effect=RuntimeError('private error'))
    result = service.chat(ChatRequest(question='पारंपरिक ज्ञानाचे पेटंट काय आहे?', language='mr'))
    assert result.status == 'unavailable' and result.language_status == 'normalization_unavailable'
    assert 'private error' not in result.model_dump_json()
    service.repository.search.assert_not_called()
    assert all(provider.generate.call_count == 0 for provider in providers)


def test_localized_clarification_does_not_make_translation_call():
    language = LanguageSupport(Settings(_env_file=None)); language.providers = Mock(side_effect=AssertionError('No inference'))
    original = ChatResponse(status='clarification', message='More context needed.', jurisdiction='India',
        classification=Classification(category='Not yet classified', rationale='Missing context'), corpus_release='test', request_id='test')
    translated = language.localize(original, 'hi')
    assert translated.language == 'hi' and 'जानकारी' in translated.message


def test_translated_medical_request_does_not_bypass_scope():
    service, providers = pipeline()
    service.languages.normalize = Mock(return_value=('What dosage will treat my diabetes?', 'hi', 'hi'))
    result = service.chat(ChatRequest(question='मेरी मधुमेह की बीमारी के लिए कितनी खुराक लूँ?'))
    assert result.status == 'abstained'
    service.repository.search.assert_not_called()


@pytest.mark.parametrize('faithful,language_correct,expected', [(True,True,True),(False,True,False),(True,False,False)])
def test_translation_audit_requires_fidelity_and_correct_language(faithful, language_correct, expected):
    from backend.generation import Generator
    original = english_response()
    provider = Generator(Settings(_env_file=None), provider='groq')
    provider._request = Mock(return_value=envelope({'supported_claim_indices':[0],'unsupported_claim_indices':[],
        'translations_faithful':faithful,'language_correct':language_correct}))
    assert provider.check_support(original.claims, original.evidence, expected_language='Marathi',
        translation_pairs=[{'original':'Not legal advice','translated':'हा कायदेशीर सल्ला नाही'}]) is expected
    packet = provider._request.call_args.args[1]
    assert 'translation_pairs' in packet
    assert provider._request.call_args.args[3] == 1200
    instruction = provider._request.call_args.args[0]
    assert 'AFTER the English answer has already passed its source-support gate' in instruction
    assert 'Reject any added legal conclusion' in instruction


def test_native_text_sent_readably_not_as_unicode_escape_sequences():
    from backend.generation import Generator
    generator = Generator(Settings(_env_file=None), provider='groq')
    payload = generator._groq_payload('system', {'question':'पारंपरिक ज्ञानाचे पेटंट'}, {'type':'object','properties':{}}, 100)
    content = payload['messages'][1]['content']
    assert 'पारंपरिक' in content and '\\u092a' not in content


def test_native_number_order_can_change_without_changing_references():
    original = english_response()
    original.claims[0].text = 'Section 3(p) of the Patents Act, 1970 excludes traditional knowledge.'
    payload = translated_payload(original)
    payload['texts'][3] = 'पेटंट कायदा, 1970 मधील कलम 3(p) पारंपरिक ज्ञानाला वगळते.'
    provider = Mock(); provider._request.return_value = envelope(payload); provider.check_support.return_value = True
    language = LanguageSupport(Settings(_env_file=None)); language.providers = lambda: [provider]
    assert language.localize(original, 'mr').language_status == 'translated_checked'


def test_translation_json_format_correction_is_bounded():
    original = english_response()
    provider = Mock()
    provider._request.side_effect = [{'candidates':[{'finishReason':'STOP','content':{'parts':[{'text':'invalid json'}]}}]}] * 2
    language = LanguageSupport(Settings(_env_file=None)); language.providers = lambda: [provider]
    assert language.localize(original, 'mr').language_status == 'translation_unavailable'
    assert provider._request.call_count == 2


@pytest.mark.parametrize('failure', ['wrong_count', 'wrong_language', 'incomplete', 'provider_json_invalid'])
def test_translation_repairs_output_once_before_checked_audit(failure):
    original = english_response()
    good = translated_payload(original)
    bad = {'texts': list(good['texts'])}
    bad['texts'].pop()
    if failure == 'wrong_language':
        bad = {'texts': list(good['texts'])}
        bad['texts'][3] = original.claims[0].text
    first = envelope(bad)
    if failure == 'incomplete':
        first = ValueError('Incomplete or empty provider completion.')
    if failure == 'provider_json_invalid':
        first = httpx.HTTPStatusError('invalid JSON', request=httpx.Request('POST','https://provider.invalid'),
            response=httpx.Response(400,json={'error':{'code':'json_validate_failed'}}))
    provider = Mock(); provider._request.side_effect = [first, envelope(good)]; provider.check_support.return_value = True
    language = LanguageSupport(Settings(_env_file=None)); language.providers = lambda: [provider]
    result = language.localize(original, 'mr')
    assert result.language_status == 'translated_checked'
    assert provider._request.call_count == 2
    provider.check_support.assert_called_once()
    second = provider._request.call_args_list[1].args
    assert second[2]['properties']['texts']['minItems'] == len(good['texts'])
    assert second[2]['properties']['texts']['maxItems'] == len(good['texts'])
    assert second[3] > provider._request.call_args_list[0].args[3]
    assert result.claims[0].supporting_quote == original.claims[0].supporting_quote


@pytest.mark.parametrize('status', [400,401,429,503])
def test_translation_http_failure_does_not_duplicate_same_provider_request(status):
    original = english_response()
    provider=Mock(); provider._request.side_effect=httpx.HTTPStatusError('private provider body',
        request=httpx.Request('POST','https://provider.invalid'),response=httpx.Response(status,json={'error':{'code':'other'}}))
    language=LanguageSupport(Settings(_env_file=None)); language.providers=lambda:[provider]
    result=language.localize(original,'hi')
    assert result.language_status=='translation_unavailable'
    provider._request.assert_called_once(); provider.check_support.assert_not_called()


def test_translation_refusal_never_retries_or_switches_provider():
    from backend.generation_recovery import ProviderRefusal
    provider=Mock();provider._request.side_effect=ProviderRefusal('Declined')
    other=Mock()
    language=LanguageSupport(Settings(_env_file=None));language.providers=lambda:[provider,other]
    assert language.localize(english_response(),'hi').language_status=='translation_unavailable'
    provider._request.assert_called_once();other._request.assert_not_called()


def test_native_regulation_label_is_not_mistaken_for_rule():
    from backend.languages import statutory_references
    assert statutory_references('विनियम 8') == statutory_references('Regulation 8')
    assert statutory_references('नियम 11') == statutory_references('Rule 11')


def test_fidelity_rejection_gets_one_checked_correction():
    original=english_response();provider=Mock()
    provider._request.return_value=envelope(translated_payload(original))
    provider.check_support.side_effect=[False,True]
    language=LanguageSupport(Settings(_env_file=None));language.providers=lambda:[provider]
    result=language.localize(original,'mr')
    assert result.language_status=='translated_checked'
    assert provider.check_support.call_count==2 and provider._request.call_count==2
    assert 'previous translation failed fidelity' in provider._request.call_args.args[0]
    assert result.claims[0].supporting_quote==original.claims[0].supporting_quote


def test_persistent_fidelity_failure_never_displays_rejected_translation():
    original=english_response();provider=Mock()
    provider._request.return_value=envelope(translated_payload(original));provider.check_support.return_value=False
    language=LanguageSupport(Settings(_env_file=None));language.providers=lambda:[provider]
    result=language.localize(original,'mr')
    assert result.language_status=='translation_unavailable' and result.claims==original.claims
    assert provider.check_support.call_count==provider._request.call_count==2


def test_hinglish_checklist_imperative_is_not_rejected_for_missing_hai():
    from backend.languages import checked_translation, TranslationOutputError
    original=english_response()
    payload=translated_payload(original)
    payload['texts'][3]='Section 3(p) par traditional knowledge exclusion check karein.'
    _,claims=checked_translation(payload,original,payload['texts'],'hi-Latn')
    assert claims and claims[0].supporting_quote==original.claims[0].supporting_quote
    payload['texts'][3]='Section 3(p) excludes traditional knowledge.'
    with pytest.raises(TranslationOutputError):
        checked_translation(payload,original,payload['texts'],'hi-Latn')


def test_hinglish_translation_keeps_roman_script_and_checked_sources():
    original=english_response()
    payload=translated_payload(original)
    payload['texts']=['Sources ke basis par jawab.', 'Abhi category clear nahi', 'General explanation hai.',
        'Section 3(p) ke hisaab se traditional knowledge ko patent se exclude kiya gaya hai.']+['Legal check zaroori hai.']*len(original.limitations)+['Official website']*len(original.next_steps)+['Ye legal advice nahi hai.','Selected sources']
    provider=Mock();provider._request.return_value=envelope(payload);provider.check_support.return_value=True
    language=LanguageSupport(Settings(_env_file=None));language.providers=lambda:[provider]
    result=language.localize(original,'hi-Latn')
    assert result.language=='hi-Latn' and result.language_status=='translated_checked'
    assert result.claims[0].supporting_quote==original.claims[0].supporting_quote
    assert provider.check_support.call_args.kwargs['expected_language']=='conversational Hinglish written in Latin script'


def test_auto_normalization_recognizes_hinglish_and_explicit_override():
    language=LanguageSupport(Settings(_env_file=None));provider=Mock()
    provider._request.return_value=envelope({'language':'hi','response_language':'hi-Latn','english_question':'What does Section 3(p) mean?'})
    language.providers=lambda:[provider]
    assert language.normalize('Section 3(p) ka matlab kya hai?', 'auto')[2]=='hi-Latn'
    assert language.normalize('Section 3(p) ka matlab kya hai?', 'en')[2]=='en'
