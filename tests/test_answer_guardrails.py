import json
from types import SimpleNamespace

import pytest

from backend.generation import audit_partition, question_fields
from backend.languages import protect_pinpoints, restore_pinpoints, TranslationOutputError
from backend.question_planning import merge_rankings
from backend.verification import unsupported_entitlement, misplaced_exception, weakened_duty
from scripts.publish_knowledge_release import publication_batches
from scripts.unverified_corpus import ExperimentalCorpus


def test_search_hints_and_old_subject_cannot_replace_latest_request():
    fields = question_fields('renewal fee\nCurrent user message (verbatim): Who can oppose it?'
                             '\nUser-supplied subject (not legal evidence; current facts supersede older details): A mark')
    assert fields == dict(question='Who can oppose it?',search_hint_only='renewal fee',
                          earlier_context_only='A mark')


def test_independent_retrieval_survives_bad_expansion():
    a,b,c = [SimpleNamespace(id=i) for i in 'abc']
    assert merge_rankings([a,b],[c,b]) == [a,c,b]


@pytest.mark.parametrize('flag',['relevant','supported','scope_preserved'])
def test_positive_verdict_cannot_override_negative_dimension(flag):
    positive = dict(basis='condition present',supported=True,relevant=True,scope_preserved=True)
    failed = dict(positive, **{flag:False})
    packet = json.dumps(dict(claim_0=positive,claim_1=failed))
    assert json.loads(audit_partition(packet,2,False))['unsupported_claim_indices']==[1]
    with pytest.raises(ValueError):
        audit_partition(packet,3,False)
    with pytest.raises(ValueError):
        audit_partition(packet,2,True)
    with pytest.raises(ValueError):
        audit_partition(packet.replace('false','"false"'),2,False)


def test_downstream_right_cannot_establish_entry_criteria():
    assert unsupported_entitlement('the society can obtain protection',
                                   'the registered proprietor has the exclusive right to use the mark')
    assert unsupported_entitlement('the device may be registrable', 'the device must be novel')
    assert not unsupported_entitlement('a member can apply for renewal','a member may apply for renewal')


def test_exception_stays_with_its_antecedent():
    quote='no transfer of a permit or sale of a registered vehicle unless such registered vehicle is inspected'
    assert misplaced_exception('no transfer of a permit unless the vehicle is inspected',quote)
    assert not misplaced_exception('no sale of a registered vehicle unless inspected',quote)
    assert not misplaced_exception('no transfer of a permit',quote)


def test_same_actor_duty_does_not_become_discretion():
    source='the applicant may submit a request and the board shall record it'
    assert weakened_duty('the board may record the request',source)
    assert not weakened_duty('the applicant may submit a request',source)


def test_pinpoints_are_bound_to_source_positions():
    from backend.languages import PARTIAL_NOTICE, PARTIAL_TRANSLATIONS, checked_translation
    assert checked_translation({'texts':['पूर्ण उत्तर']},SimpleNamespace(claims=[]),
                               [PARTIAL_NOTICE],'hi')[0][0]==PARTIAL_TRANSLATIONS['hi']
    masked,keys=protect_pinpoints(['See Schedule D'])
    with pytest.raises(TranslationOutputError):
        restore_pinpoints(dict(texts=['See Schedule J']),keys)
    masked,keys=protect_pinpoints(['Article 8(2) applies','Rule 4 applies'])
    assert restore_pinpoints(dict(texts=masked),keys)['texts'][0]=='Article 8(2) applies'
    with pytest.raises(TranslationOutputError):
        restore_pinpoints(dict(texts=['[[REF0]] [[REF0]]',masked[1]]),keys)


def test_unordered_provider_output_keeps_text_association(monkeypatch):
    from backend.generation import Generator
    from backend.languages import TranslatedTexts, read_object
    gen=Generator(SimpleNamespace())
    def send(system,fields,schema,tokens):
        assert list(fields)==['text_0','text_1']
        assert schema['required']==list(fields)
        return {'candidates':[dict(finishReason='STOP',content={'parts':[dict(
            text=json.dumps(dict(text_1='दुसरे',text_0='पहिले')))]})]}
    monkeypatch.setattr(gen,'_send',send)
    assert read_object(gen,'translate',{'texts':['first','second']},
                       TranslatedTexts.model_json_schema(),200)['texts']==['पहिले','दुसरे']


def test_experimental_index_is_scoped_and_exact():
    from backend.knowledge_models import digest
    c=ExperimentalCorpus.__new__(ExperimentalCorpus)
    c.offline=True
    rows=[]
    expected={}
    for key,scope,topic in [('a','India','patent'),('b','International','pct')]:
        d=dict(hash=key,snapshot=key,document=key,
               source=dict(url='https://example.org',jurisdiction=scope,topic=topic,title='Simulated'))
        text='An early withdrawal request.'
        expected[key]=(d,dict(locator='Rule 6',sha=digest(text),id=key))
        rows.append(dict(id=key,body_sha256=key,snapshot_id=key,document_id=key,
                         locator='Rule 6',original_text=text,text_sha256=digest(text),official_url=d['source']['url']))
    c.build(rows,expected)
    try:
        assert c.lookup('withdrawal','India','pct')==[]
        assert c.lookup('Rule 7','India','patent')==[]
        hit,=c.lookup('Rule 6','India','patent')
        assert hit.review_status=='unverified'
        assert not c.evidence_still_eligible([hit.id],'2024-01-01')
        assert not c.evidence_still_eligible([hit.id,'unknown'])
    finally:
        c.db.close()


def test_staging_only_experimental_search():
    for env,channel in [('production',''),('staging','reviewed')]:
        repo=SimpleNamespace(settings=SimpleNamespace(app_env=env,knowledge_channel=channel,knowledge_enabled=True))
        with pytest.raises(ValueError):
            ExperimentalCorpus(repo)


def test_date_lookup_and_channel_do_not_use_unverified_index():
    c=ExperimentalCorpus.__new__(ExperimentalCorpus)
    c.offline=False
    c.repo=SimpleNamespace(search=lambda *a:['old'],eligible_topics=lambda *a:{'old'})
    c.domains={'India':{'experimental'}}
    assert c.eligible_topics('India','2020-01-01')=={'old'}
    assert c.search('rights',None,'India','experimental','2020-01-01')==['old']
    assert 'experimental' not in c.eligible_topics('International',None)


def test_large_reviewed_sets_use_deterministic_bounded_batches():
    ids=[f'{n:064x}' for n in range(321)]
    parts=publication_batches('knowledge-package',ids)
    assert parts==publication_batches('knowledge-package',ids[::-1])
    assert [len(batch) for name,batch in parts]==[150,150,21]
    assert [i for _,batch in parts for i in batch]==ids
    assert len({name for name,_ in parts})==3
    with pytest.raises(ValueError):
        publication_batches('knowledge-package',ids+ids[:1])
