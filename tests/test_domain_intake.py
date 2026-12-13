from pathlib import Path
import json
from unittest.mock import Mock

import pytest
from backend.config import Settings
from backend.domain_scope import DIRECTORY, INDEXED, INTERNATIONAL
from backend.generation import Generator
from backend.knowledge_models import SourceCandidate
from backend.models import VerifiedClaim
from scripts.prepare_intake import CATALOG, OUT
from tests.test_verification_recovery import source


def test_direct_quotation_needs_its_own_span():
    from backend.verification import verify
    from backend.models import GeneratedAnswer, GeneratedClaim
    evidence=source()
    first='A permit may be granted to the applicant.'
    second='A receipt must be retained by the owner.'
    evidence.text=first+' '+second
    claim=GeneratedClaim(text='The rule states "'+second+'"',supporting_quote=first,
                         evidence_ids=[evidence.id])
    answer=GeneratedAnswer(claims=[claim])
    assert not verify(answer,[evidence])[0]
    claim.supporting_quote=second
    assert verify(answer,[evidence])[0]


@pytest.mark.parametrize('extra',['Form 27B','5 percent','Appendix 4'])
def test_detail_elsewhere_in_passage_is_not_support(extra):
    from backend.verification import verify
    from backend.models import GeneratedAnswer, GeneratedClaim
    evidence=source()
    first='The second category has a separate procedure.'
    evidence.text=first+' For the third category see '+extra+'.'
    claim=GeneratedClaim(text='For the second category see '+extra+'.',
                         supporting_quote=first,evidence_ids=[evidence.id])
    assert not verify(GeneratedAnswer(claims=[claim]),[evidence])[0]


def test_every_serving_topic_has_an_intake_path():
    expected=INDEXED|set(DIRECTORY)
    assert expected=={entry[0] for entry in CATALOG.values()}
    migration=Path('database/expand_source_topics.sql').read_text()
    seen=set()
    for record in json.loads((OUT/'intake.json').read_bytes()):
        candidate=SourceCandidate.model_validate(record['source'])
        seen.add(candidate.topic)
        assert (candidate.jurisdiction=='International')==(candidate.topic in INTERNATIONAL)
        assert "'"+candidate.topic+"'" in migration
        assert record['units'] and all('body' not in u for u in record['units'])
    assert seen==expected


@pytest.mark.parametrize('field',['irrelevant_indices','scope_error_indices'])
def test_semantic_veto_cannot_be_overridden_by_positive_partition(field):
    evidence=source()
    generator=Generator(Settings(_env_file=None),'nvidia')
    payload={'supported_claim_indices':[0],'unsupported_claim_indices':[],field:[0]}
    generator._request=Mock(return_value={'candidates':[{'finishReason':'STOP','content':{
        'parts':[{'text':json.dumps(payload)}]}}]})
    claim=VerifiedClaim(text=evidence.text,evidence_ids=[evidence.id],supporting_quote=evidence.text)
    report={}
    assert not generator.check_support([claim],[evidence],report=report)
    assert report['supported']==[] and report['unsupported']==[0]
