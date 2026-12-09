import time

import httpx
import pytest

from backend.config import Settings
from backend.generation import Generator
from backend.generation_recovery import Budget, current_budget, remember_provider_failure
from backend.languages import LanguageSupport, language_generator
from backend.telemetry import trace_request


@pytest.mark.parametrize('question,detected,selected,expected',[
    ('Dava ka matlab kya hai?','hi','auto','hi-Latn'),
    ('दवा का मतलब क्या है?','hi-Latn','auto','hi'),
    ('Explain it in Hindi','hi','auto','hi'),
    ('Simple Hindi mein samjhao','hi','auto','hi'),
    ('Hinglish mein samjhao','hi','auto','hi-Latn'),
    ('Dava kya hai?','hi','en','en'),
    ('What is a patent?','en','auto','en'),
    ('packet print karne se pehle mujhe kya check karna chahiye?','en','auto','hi-Latn'),
    ('packet print karne se pehle mujhe kya check karna chahiye?','hi','en','en'),
    ('Mala kay check karave lagel?','mr','auto','mr'),
    ('What does Ayurveda Aahara mean?','hi-Latn','auto','en')])
def test_hindi_script_matches_input_without_overriding_explicit_preferences(question,detected,selected,expected):
    from backend.languages import match_hindi_script
    assert match_hindi_script(question,detected,selected)==expected


def test_marathi_grammar_is_not_misclassified_just_because_script_is_devanagari():
    from backend.languages import match_hindi_script
    question='पारंपरिक ज्ञानाबद्दल Section 3(p) काय सांगते?'
    assert match_hindi_script(question,'hi','auto')=='mr'
    assert match_hindi_script(question,'hi','hi')=='hi'


def test_native_hindi_grammar_overrides_an_english_guess_but_not_user_preference():
    from backend.languages import match_hindi_script
    question='पारंपरिक ज्ञान के बारे में Section 3(p) क्या कहता है?'
    assert match_hindi_script(question,'en','auto')=='hi'
    assert match_hindi_script(question,'hi','mr')=='mr'


def test_dedicated_language_key_never_replaces_answer_or_media_settings():
    settings=Settings(_env_file=None,groq_api_key='synthetic-main',groq_language_api_key='synthetic-language')
    selected=LanguageSupport(settings).providers()[0]
    assert selected.settings.groq_api_key=='synthetic-language'
    assert selected.quota_scope=='groq_language'
    assert selected.settings.groq_model=='openai/gpt-oss-20b'
    assert settings.groq_model=='openai/gpt-oss-120b'
    assert Generator(settings).settings.groq_api_key=='synthetic-main'
    assert settings.groq_api_key=='synthetic-main'


def test_optional_key_keeps_existing_configuration_and_shared_key_cooldown():
    settings=Settings(_env_file=None,groq_api_key='synthetic-main')
    assert language_generator(settings).quota_scope=='groq'
    assert language_generator(settings.model_copy(update={'groq_language_api_key':'synthetic-main'})).quota_scope=='groq'
    assert LanguageSupport(Settings(_env_file=None,groq_language_api_key='synthetic-only')).providers()[0].quota_scope=='groq_language'


def test_answer_account_429_does_not_block_dedicated_translation(monkeypatch):
    settings=Settings(_env_file=None,groq_api_key='synthetic-main',groq_language_api_key='synthetic-language')
    request=httpx.Request('POST','https://api.groq.com/openai/v1/chat/completions')
    error=httpx.HTTPStatusError('quota',request=request,response=httpx.Response(429,request=request))
    original=httpx.Client;calls=[]
    def handle(request):
        calls.append(request.headers['authorization'])
        return httpx.Response(200,json={'choices':[{'finish_reason':'stop','message':{'content':'{}'}}]})
    monkeypatch.setattr('backend.generation.httpx.Client',lambda **kwargs:original(**kwargs,transport=httpx.MockTransport(handle)))
    token=current_budget.set(Budget(time.monotonic()+90))
    try:
        remember_provider_failure('groq',error)
        with pytest.raises(httpx.HTTPStatusError):Generator(settings)._request('test',{}, {'type':'object'},50)
        with trace_request() as trace:
            language_generator(settings)._request('test',{}, {'type':'object'},50)
        assert calls==['Bearer synthetic-language']
        assert trace.providers[0]['provider']=='groq_language'
    finally:current_budget.reset(token)


def test_language_account_429_does_not_block_answer_account():
    from backend.generation_recovery import request_timeout
    settings=Settings(_env_file=None,groq_api_key='synthetic-main',groq_language_api_key='synthetic-language')
    req=httpx.Request('POST','https://provider.invalid')
    error=httpx.HTTPStatusError('quota',request=req,response=httpx.Response(429,request=req))
    token=current_budget.set(Budget(time.monotonic()+90))
    try:
        remember_provider_failure(language_generator(settings).quota_scope,error)
        assert request_timeout('groq')>0
        with pytest.raises(httpx.HTTPStatusError):request_timeout('groq_language')
    finally:current_budget.reset(token)
