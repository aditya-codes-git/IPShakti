import math
from unittest.mock import Mock
import httpx
import pytest
from backend.config import Settings
from backend.embeddings import CloudflareEmbedder, CF_MODEL, CF_RELEASE, CF_REVISION
from backend.models import ChatRequest, Evidence, GeneratedAnswer, GeneratedClaim
from backend.service import ChatService


def settings():
    return Settings(_env_file=None, database_url='test', groq_api_key='test', embedding_backend='cloudflare', embedding_model=CF_MODEL, embedding_revision=CF_REVISION, corpus_release=CF_RELEASE, cloudflare_account_id='account', cloudflare_api_token='secret')


def test_cloudflare_endpoint_normalization_and_credentials(monkeypatch):
    requests=[]
    def handle(request):
        requests.append(request)
        return httpx.Response(200,request=request,json={'success':True,'result':{'data':[[2.0]*1024]}})
    original=httpx.Client
    monkeypatch.setattr('backend.embeddings.httpx.Client',lambda **kwargs: original(transport=httpx.MockTransport(handle)))
    embedder=CloudflareEmbedder(settings())
    vector=embedder.encode(['public query'])[0]
    assert len(vector)==1024 and math.isclose(sum(x*x for x in vector),1)
    assert requests[0].url.path.endswith('/ai/run/@cf/baai/bge-m3')
    assert requests[0].headers['Authorization']=='Bearer secret'
    assert embedder.ready


@pytest.mark.parametrize('result', [[], [[1.0]*8], [[0.0]*1024], [[True]*1024]])
def test_bad_embeddings_rejected(monkeypatch,result):
    original=httpx.Client
    monkeypatch.setattr('backend.embeddings.httpx.Client',lambda **kwargs: original(transport=httpx.MockTransport(lambda req: httpx.Response(200,request=req,json={'success':True,'result':{'data':result}}))))
    with pytest.raises(ValueError):
        CloudflareEmbedder(settings()).encode(['query'])


@pytest.mark.parametrize('failure,mode', [(None,'cloudflare_hybrid'),(429,'text_only'),(403,'text_only'),('timeout','text_only'),('malformed','text_only')])
def test_service_retrieval_route_and_safe_logs(failure,mode,caplog):
    s=settings()
    e=Evidence(id='p',title='Act',locator='Section 3(p)',text='An invention which in effect is traditional knowledge is excluded.',url='https://example.org',jurisdiction='India',version='test',checked_on='2026-12-03')
    repo=Mock(); repo.search.return_value=[e]
    embedder=Mock(); embedder.encode.return_value=[[.1]*1024]
    if isinstance(failure,int):
        req=httpx.Request('POST','https://api.cloudflare.com')
        embedder.encode.side_effect=httpx.HTTPStatusError('secret body',request=req,response=httpx.Response(failure,request=req))
    elif failure=='timeout':
        embedder.encode.side_effect=httpx.ReadTimeout('secret body')
    elif failure=='malformed':
        embedder.encode.side_effect=ValueError('secret body')
    g=Mock(); g.generate.return_value=GeneratedAnswer(claims=[GeneratedClaim(text='Traditional knowledge is excluded.', evidence_ids=['p'],supporting_quote=e.text)])
    g.check_support.return_value=True
    with caplog.at_level('INFO',logger='uvicorn.error'):
        result=ChatService(s,repo,embedder,g).chat(ChatRequest(question='Explain traditional knowledge patent exclusions'))
    assert result.status=='answered' and result.retrieval['mode']==mode
    assert (repo.search.call_args.args[1] is None)==bool(failure)
    assert 'retrieval_complete' in caplog.text and 'secret' not in caplog.text
    assert 'request_id' in result.model_dump()


def test_cloudflare_profile_cannot_use_gemini_index():
    with pytest.raises(ValueError):
        CloudflareEmbedder(settings().model_copy(update={'corpus_release':'gemini-release'}))
