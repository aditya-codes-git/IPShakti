import json
from unittest.mock import Mock
import httpx
import pytest
from backend.config import Settings
from backend.generation import Generator
from backend.models import ChatRequest, Evidence, GeneratedAnswer, GeneratedClaim
from backend.service import ChatService

@pytest.mark.parametrize('status,expected_calls', [(429, 1), (503, 1), (401, 0), (400, 0)])
def test_fallback_only_for_provider_capacity(status, expected_calls):
    evidence = Evidence(id='p', title='Act', locator='Section 3(p)', text='An invention which in effect is traditional knowledge is excluded.', url='https://example.org', jurisdiction='India', version='test', checked_on='2026-12-03')
    repo=Mock(); repo.search.return_value=[evidence]
    embedder=Mock(); embedder.encode.return_value=[[0.0]]
    primary=Mock(); req=httpx.Request('POST','https://api.groq.com')
    primary.generate.side_effect=httpx.HTTPStatusError('test', request=req, response=httpx.Response(status,request=req))
    fallback=Mock(); fallback.generate.return_value=GeneratedAnswer(claims=[GeneratedClaim(text='Traditional knowledge is excluded.', evidence_ids=['p'], supporting_quote=evidence.text)])
    fallback.check_support.return_value=True
    service=ChatService(Settings(_env_file=None,database_url='test',groq_api_key='test',embedding_revision='test'),repo,embedder,primary,fallback, fallback_only_capacity=True)
    result=service.chat(ChatRequest(question='Explain traditional knowledge patent exclusions'))
    assert fallback.generate.call_count==expected_calls
    assert result.status==('answered' if expected_calls else 'unavailable')


def test_both_at_capacity_message():
    repo=Mock(); repo.search.return_value=[Mock()]
    embedder=Mock(); embedder.encode.return_value=[[0.0]]
    req=httpx.Request('POST','https://example.org'); error=httpx.HTTPStatusError('test',request=req,response=httpx.Response(429,request=req))
    primary=Mock(); primary.generate.side_effect=error
    fallback=Mock(); fallback.generate.side_effect=error
    service=ChatService(Settings(_env_file=None,database_url='test',groq_api_key='test',embedding_revision='test'),repo,embedder,primary,fallback, fallback_only_capacity=True)
    # Use real serializable evidence even when no explanation can be generated.
    repo.search.return_value=[Evidence(id='p',title='Act',locator='3(p)',text='Traditional knowledge is excluded.',url='https://example.org',jurisdiction='India',version='test',checked_on='2026-12-03')]
    assert service.chat(ChatRequest(question='Explain traditional knowledge patents')).message=='Answer providers are rate limited. Please retry shortly.'


def test_nvidia_credentials_and_schema_validation(monkeypatch):
    requests=[]
    def handle(request):
        requests.append(request)
        return httpx.Response(200,request=request,json={'model':'test','choices':[{'finish_reason':'stop','message':{'content':json.dumps({'claims':[],'limitations':[],'abstain':True})}}]})
    original=httpx.Client
    monkeypatch.setattr('backend.generation.httpx.Client',lambda **kwargs: original(transport=httpx.MockTransport(handle)))
    provider=Generator(Settings(_env_file=None,nvidia_api_key='nvidia-test',groq_api_key='groq-test'),provider='nvidia')
    data=provider._request('system',{},GeneratedAnswer.model_json_schema(),1200)
    assert requests[0].url.host=='integrate.api.nvidia.com'
    assert requests[0].headers['Authorization']=='Bearer nvidia-test'
    assert 'groq-test' not in requests[0].content.decode()
    GeneratedAnswer.model_validate_json(data['candidates'][0]['content']['parts'][0]['text'])
