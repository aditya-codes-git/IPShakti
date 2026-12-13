import json
from types import SimpleNamespace

import httpx
import pytest

from backend.answer_policy import Scope
from backend.config import Settings
from backend.dialogue import direct_lookup
from backend.generation import Generator
from backend.languages import match_hindi_script
from backend.verification import unsupported_period


def test_provider_cooldown_shared_only_by_same_scope_and_model(monkeypatch):
    settings = Settings(_env_file=None, groq_api_key='test')
    now = [90.]
    monkeypatch.setattr('backend.generation.time', SimpleNamespace(monotonic=lambda:now[0]))
    monkeypatch.setattr(Generator, '_request_groq', lambda *args: 'called')
    response = httpx.Response(429, headers={'retry-after':'40'},
                              request=httpx.Request('POST','https://example.org/'))
    with pytest.raises(httpx.HTTPStatusError) as err:
        response.raise_for_status()
    Generator(settings)._remember(err.value)
    def send(g):
        return g._send('',{}, {},1)
    with pytest.raises(httpx.HTTPStatusError):
        send(Generator(settings.model_copy()))
    assert send(Generator(settings,quota_scope='separate'))=='called'
    assert send(Generator(settings.model_copy(update={'groq_model':'different'})))=='called'
    now[0]+=41
    assert send(Generator(settings))=='called'


def test_named_provision_requires_one_compatible_address():
    scope = Scope('India')
    assert direct_lookup('Explain Section 30 of the Designs Act.',scope)
    for text in ['Explain Article 12 of the Budapest Treaty.', 'Break down Section 9.',
                 'Compare Sections 20 and 21 of the Copyright Act.',
                 'Current law under Section 30 of the Designs Act?']:
        assert not direct_lookup(text,scope)


def test_translation_reassembles_original_order_with_interface_copy(monkeypatch):
    generator=Generator(Settings(_env_file=None))
    def transport(system,packet,schema,tokens):
        assert packet=={'text_1':'Open the document'}
        return {'candidates':[{'finishReason':'STOP','content':{'parts':[
            {'text':json.dumps({'text_1':'दस्तऐवज उघडा'})}]}}]}
    monkeypatch.setattr(generator,'_send',transport)
    output=generator._request('',{'language':'mr','texts':['Not yet classified','Open the document']},
                              {'title':'TranslatedTexts'},300)
    texts=json.loads(output['candidates'][0]['content']['parts'][0]['text'])['texts']
    assert texts==['अद्याप वर्गीकरण झालेले नाही','दस्तऐवज उघडा']


def test_ambiguous_shared_script_and_explicit_user_override():
    text='माझ्या कंपनीच्या नावाची नोंदणी करायची का?'
    assert match_hindi_script(text,'hi','auto')=='mr'
    assert match_hindi_script(text,'hi','hi')=='hi'


def test_deadline_must_match_quoted_branch():
    quote='submit within three months after filing.'
    assert not unsupported_period('submit within 3 months after filing.',quote)
    assert unsupported_period('submit three months before filing.',quote)
    assert unsupported_period('submit within three weeks.',quote)
    assert unsupported_period('submit within three months.', 'submit earlier than three months.')
    assert unsupported_period('submit one day before expiry.', 'submit twenty-one days before expiry.')


def test_development_locator_handles_page_metadata_without_prefix_collision():
    import sqlite3
    from scripts.unverified_corpus import ExperimentalCorpus
    index=ExperimentalCorpus.__new__(ExperimentalCorpus)
    index.db=sqlite3.connect(':memory:')
    index.db.execute('create table docs (key, scope, topic, locator)')
    index.records={}
    try:
        for key in ['Rule 8 · PDF pages 4–5','Rule 80','Rule 8a','Rule 8(1)']:
            index.records[key]=SimpleNamespace(locator=key)
            index.db.execute('insert into docs values (?,?,?,?)',(key,'India','design',key))
        hit,=index.lookup('Rule 8','India','design')
        assert hit.locator=='Rule 8 · PDF pages 4–5'
    finally:
        index.db.close()
