from types import SimpleNamespace
from unittest.mock import Mock
from uuid import uuid4
import pytest
from backend.config import Settings
from backend.media import MediaService
from backend.models import LabelDetails,ConfirmedLabel,LabelRegion,ChatRequest,ProductFacts
from backend.label_review import review_label
from test_media import image_url,source_response


def region(**extra):
    return {'id':'r1','image_index':0,'text':'ONLY FOR DIETARY USE','readability':'clear',
        'x':.1,'y':.2,'width':.5,'height':.1,**extra}


def test_regions_require_valid_locations_and_matching_observed_text():
    label=LabelDetails(label_text='ONLY FOR DIETARY USE',regions=[region()])
    assert label.regions[0].x==.1
    for invalid in (region(x=.9),region(text='Fabricated text'),region(image_index=2)):
        with pytest.raises(ValueError):LabelDetails(label_text='ONLY FOR DIETARY USE',regions=[invalid])
    with pytest.raises(ValueError):LabelDetails(label_text='ONLY FOR DIETARY USE',regions=[region(),region()])
    assert LabelDetails(label_text='Label partly unreadable',regions=[region(text='',readability='unreadable')]).regions


def test_invalid_photo_metadata_does_not_destroy_readable_extraction():
    service=MediaService(Settings(_env_file=None));service.object=Mock(return_value={
        'details':{'label_text':'ONLY FOR DIETARY USE','regions':[region(),region(x=.9),region(text='Invented')]}})
    result=service.extract([image_url()])
    assert len(result.details.regions)==1 and result.details.regions[0].id=='r1'
    assert result.details.label_text=='ONLY FOR DIETARY USE'
    assert 'photo locations' in result.details.uncertain_fields[0]


def test_review_separates_observation_rule_missing_evidence_and_photo_reference():
    service=SimpleNamespace(chat=Mock(return_value=source_response()),settings=Settings(_env_file=None))
    label=ConfirmedLabel(label_text='ONLY FOR DIETARY USE',confirmed=True,regions=[region()])
    answer=review_label(service,ChatRequest(question='Review this label',label=label,
        facts=ProductFacts(intended_use='food',therapeutic_claims='no')))
    finding=next(item for item in answer.review.findings if item.observation=='ONLY FOR DIETARY USE')
    assert finding.observed_text=='ONLY FOR DIETARY USE' and finding.region_ids==['r1']
    assert finding.rule_locators==['Regulation 13']
    assert answer.review.rule_pack_status=='source_guidance'
    assert 'compliance' in finding.explanation


def test_missing_photo_warning_is_not_asserted_absent_or_compliant():
    service=SimpleNamespace(chat=Mock(return_value=source_response()),settings=Settings(_env_file=None))
    label=ConfirmedLabel(label_text='Front panel only, small text unreadable.',confirmed=True,uncertain_fields=['Back panel not provided'])
    answer=review_label(service,ChatRequest(question='Review this label',label=label,facts=ProductFacts(intended_use='food',therapeutic_claims='no')))
    finding=next(item for item in answer.review.findings if item.observation=='ONLY FOR DIETARY USE')
    assert finding.status=='needs_information' and finding.observation_source=='not_observed'
    assert finding.missing_evidence and 'does not prove' in finding.explanation
    assert not finding.region_ids


def test_transcription_flags_uncertain_words_without_rewriting_them():
    service=MediaService(Settings(_env_file=None));service.request=Mock(return_value={
        'text':'Section three bee','duration':3,'segments':[{'avg_logprob':-1.4,'no_speech_prob':.2}]})
    import wave
    from io import BytesIO
    output=BytesIO()
    with wave.open(output,'wb') as wav:wav.setparams((1,2,16000,0,'NONE','not compressed'));wav.writeframes(b'\0\0'*16000)
    result=service.transcribe(output.getvalue(),'audio/wav','en')
    assert result['text']=='Section three bee' and result['uncertainties'] and result['review_required']
