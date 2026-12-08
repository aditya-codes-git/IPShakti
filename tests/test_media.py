import base64
from io import BytesIO
from types import SimpleNamespace
from unittest.mock import Mock

import httpx
from fastapi import FastAPI, HTTPException
from fastapi.testclient import TestClient
from PIL import Image
import pytest

from backend import media
from backend.auth import AuthUser, require_user
from backend.config import Settings
from backend.label_review import review_label
from backend.models import ChatRequest, ChatResponse, Classification, ConfirmedLabel, Evidence, FactSuggestions, ProductFacts, VerifiedClaim


def image_url(format='PNG', size=(64,64)):
    output=BytesIO()
    with Image.new('RGB',size,'white') as image: image.save(output,format=format)
    return 'data:image/'+format.lower()+';base64,'+base64.b64encode(output.getvalue()).decode()


@pytest.fixture
def client():
    app=FastAPI();app.include_router(media.media_router(Settings(_env_file=None,groq_api_key='test-only')))
    app.dependency_overrides[require_user]=lambda:AuthUser(id='00000000-0000-0000-0000-000000000001')
    return TestClient(app)


def test_media_routes_require_auth_before_processing():
    app=FastAPI();app.include_router(media.media_router(Settings(_env_file=None)))
    with TestClient(app) as client:
        for path in ['transcribe','extract-label','suggest-facts','speak']:
            assert client.post('/api/media/'+path,content=b'not media').status_code==401


@pytest.mark.parametrize('path,limit', [('transcribe',media.AUDIO_LIMIT),('extract-label',media.IMAGE_REQUEST_LIMIT),('suggest-facts',40_000)])
def test_oversized_upload_rejected_before_provider(client,monkeypatch,path,limit):
    call=Mock();monkeypatch.setattr(media.MediaService,'request',call)
    response=client.post('/api/media/'+path,content=b'a',headers={'Content-Length':str(limit+1)})
    assert response.status_code==413
    call.assert_not_called()


@pytest.mark.parametrize('payload', [{'images':['https://example.org/private.jpg']},{'images':[image_url()]*3},{'images':[]},{'images':[image_url()],'user_id':'other'}])
def test_remote_or_invalid_images_rejected(client,payload):
    assert client.post('/api/media/extract-label',json=payload).status_code in (415,422)


def test_malformed_image_content_not_sent_to_provider(client,monkeypatch):
    call=Mock();monkeypatch.setattr(media.MediaService,'request',call)
    response=client.post('/api/media/extract-label',json={'images':['data:image/png;base64,'+base64.b64encode(b'not an image').decode()]})
    assert response.status_code==422
    call.assert_not_called()


def test_safe_image_reencoded_without_original_metadata():
    clean=media.clean_image(image_url())
    assert clean.startswith('data:image/jpeg;base64,')
    with Image.open(BytesIO(base64.b64decode(clean.split(',')[1]))) as image:
        assert image.format=='JPEG' and not image.getexif()


def test_pixel_limit_checked_before_decode():
    with pytest.raises(HTTPException) as exc:media.clean_image(image_url(size=(4000,3000)))
    assert exc.value.status_code==422


def test_invalid_audio_mime_and_signature_rejected(client,monkeypatch):
    call=Mock();monkeypatch.setattr(media.MediaService,'request',call)
    assert client.post('/api/media/transcribe',content=b'<script>fake</script>',headers={'Content-Type':'audio/webm'}).status_code==415
    assert client.post('/api/media/transcribe',content=b'\x1aE\xdf\xa3test',headers={'Content-Type':'application/octet-stream'}).status_code==415
    call.assert_not_called()


def test_transcription_requires_review_and_preserves_language(client,monkeypatch):
    call=Mock(return_value={'text':'पारंपरिक ज्ञान म्हणजे काय?','duration':4,'language':'marathi'})
    monkeypatch.setattr(media.MediaService,'request',call)
    response=client.post('/api/media/transcribe?language=mr',content=b'\x1aE\xdf\xa3test',headers={'Content-Type':'audio/webm;codecs=opus'})
    assert response.status_code==200 and response.json()['review_required'] is True
    assert 'पारंपरिक' in response.json()['text']
    assert call.call_args.kwargs['data']['language']=='mr'
    assert call.call_args.kwargs['data']['model']=='whisper-large-v3-turbo'
    assert response.headers['cache-control']=='private, no-store'


@pytest.mark.parametrize('body', [{'text':'long recording','duration':66},{'text':'thanks','segments':[{'no_speech_prob':.98}]}])
def test_long_or_no_speech_audio_rejected(client,monkeypatch,body):
    monkeypatch.setattr(media.MediaService,'request',Mock(return_value=body))
    assert client.post('/api/media/transcribe',content=b'\x1aE\xdf\xa3test',headers={'Content-Type':'audio/webm'}).status_code==422


def test_fabricated_fact_support_removed():
    result=media.supported_suggestions(FactSuggestions(facts=ProductFacts(intended_use='food',formulation_basis='new',therapeutic_claims='yes'),
        supporting_text={'intended_use':'FOOD PRODUCT','formulation_basis':'invented quote','therapeutic_claims':'cures diabetes'}),'FOOD PRODUCT. Cures diabetes.')
    assert result.facts.intended_use=='food' and result.facts.therapeutic_claims=='yes'
    assert result.facts.formulation_basis=='unknown' and 'formulation_basis' not in result.supporting_text


def test_media_capacity_does_not_leak_provider_body(monkeypatch):
    def respond(request):return httpx.Response(429,json={'error':{'message':'private credential-like provider text'}})
    original=httpx.Client
    monkeypatch.setattr(media.httpx,'Client',lambda **kwargs:original(**kwargs,transport=httpx.MockTransport(respond)))
    with pytest.raises(HTTPException) as exc:media.MediaService(Settings(_env_file=None,groq_api_key='test')).request('extract','test',json={})
    assert exc.value.status_code==503 and 'private credential' not in exc.value.detail


def test_resource_slots_released_after_error():
    with pytest.raises(RuntimeError):
        with media.media_slot():raise RuntimeError('test')
    with media.media_slot():
        with media.media_slot():
            with pytest.raises(HTTPException):
                with media.media_slot():pass
    with media.media_slot():pass


def confirmed_label():
    return ConfirmedLabel(product_name='Demo food',label_text='Food product. Cures diabetes.',claims=['Cures diabetes.'],confirmed=True)


def source_response(supported=True):
    sources=[Evidence(id='reg8',title='Regulations',locator='Regulation 8',text='Labels shall not claim to prevent, treat or cure human disease.',url='https://example.org',jurisdiction='India',version='test',checked_on='2026-12-03'),
        Evidence(id='reg13',title='Regulations',locator='Regulation 13',text='The label must specify ONLY FOR DIETARY USE.',url='https://example.org',jurisdiction='India',version='test',checked_on='2026-12-03')]
    return ChatResponse(status='answered' if supported else 'abstained',message='General rules only.',jurisdiction='India',classification=Classification(category='Not yet classified',rationale='General'),
        evidence=sources,claims=[VerifiedClaim(text='General source rule.',evidence_ids=['reg8','reg13'],supporting_quote=sources[0].text)] if supported else [],corpus_release='test',request_id='test')


def test_label_finding_requires_verified_rule_citation():
    service=SimpleNamespace(chat=Mock(return_value=source_response()),settings=Settings(_env_file=None))
    request=ChatRequest(question='Review this label',input_type='label',label=confirmed_label(),facts=ProductFacts(intended_use='food',therapeutic_claims='yes'))
    answer=review_label(service,request)
    assert answer.review.findings[0].status=='potential_issue' and answer.review.findings[0].evidence_ids==['reg8']
    warning=next(item for item in answer.review.findings if item.evidence_ids==['reg13'])
    assert warning.status=='needs_information' and 'does not prove' in warning.explanation
    service.chat.return_value=source_response(False)
    withheld=review_label(service,request)
    assert not any(finding.status=='potential_issue' for finding in withheld.review.findings)
    assert 'Cures diabetes' not in service.chat.call_args.args[0].question


def test_unknown_route_and_international_review_do_not_invent_compliance():
    service=SimpleNamespace(chat=Mock(),settings=Settings(_env_file=None))
    request=ChatRequest(question='Review this label',label=confirmed_label())
    assert review_label(service,request).status=='clarification'
    assert review_label(service,request.model_copy(update={'jurisdiction':'International'})).status=='abstained'
    service.chat.assert_not_called()


def test_rejected_interpretation_can_show_only_exact_verified_source_excerpts():
    withheld=source_response(False)
    withheld.evidence[0].text='The labelling shall not claim preventing, treating or curing a human disease.'
    service=SimpleNamespace(chat=Mock(return_value=withheld),settings=Settings(_env_file=None))
    request=ChatRequest(question='Review label',label=confirmed_label(),facts=ProductFacts(intended_use='food',therapeutic_claims='yes'),language='en')
    answer=review_label(service,request)
    assert answer.status=='answered' and answer.routing['source_excerpt_fallback']
    assert all(claim.text==claim.supporting_quote for claim in answer.claims)
    assert any(finding.status=='potential_issue' and finding.evidence_ids for finding in answer.review.findings)


def test_unconfirmed_label_or_raw_media_cannot_be_saved_as_label():
    from pydantic import ValidationError
    with pytest.raises(ValidationError):ChatRequest(question='Review label',label={'label_text':'label text','confirmed':False})
    with pytest.raises(ValidationError):ChatRequest(question='Review label',label={**confirmed_label().model_dump(),'image':'data:image/png;base64,secret'})


@pytest.mark.parametrize('payload',[{'text':'Hello','language':'hi'},{'text':'Hello','language':'mr'},{'text':'x'*201,'language':'en'},{'text':'   ','language':'en'},{'text':'Hello','language':'en','model':'other'}])
def test_speech_rejects_unsupported_language_or_oversized_text(client,monkeypatch,payload):
    call=Mock();monkeypatch.setattr(media.MediaService,'speak',call)
    assert client.post('/api/media/speak',json=payload).status_code==422
    call.assert_not_called()


def test_english_speech_uses_private_fixed_model_and_returns_wav(client,monkeypatch):
    seen=[]
    def respond(request):
        import json
        seen.append(json.loads(request.content))
        assert request.headers['authorization']=='Bearer test-only'
        return httpx.Response(200,content=b'RIFF'+b'0000'+b'WAVE'+b'test',headers={'content-type':'audio/wav'})
    original=httpx.Client
    monkeypatch.setattr(media.httpx,'Client',lambda **kwargs:original(**kwargs,transport=httpx.MockTransport(respond)))
    result=client.post('/api/media/speak',json={'text':'Do not claim compliance.','language':'en'})
    assert result.status_code==200
    assert base64.b64decode(result.json()['audio']).startswith(b'RIFF')
    assert result.headers['cache-control']=='private, no-store'
    assert seen==[{'model':'canopylabs/orpheus-v1-english','voice':'troy','input':'Do not claim compliance.','response_format':'wav'}]


def test_speech_capacity_and_invalid_audio_fail_safely(monkeypatch):
    original=httpx.Client
    for status,body in [(429,b'private provider text'),(200,b'invalid audio')]:
        monkeypatch.setattr(media.httpx,'Client',lambda **kwargs:original(**kwargs,transport=httpx.MockTransport(lambda request:httpx.Response(status,content=body))))
        with pytest.raises(HTTPException) as exc:media.MediaService(Settings(_env_file=None,groq_api_key='test-only')).speak('Hello')
        assert exc.value.status_code==503 and 'private provider' not in exc.value.detail
