from uuid import uuid4
from datetime import date
import os
from pathlib import Path
from types import SimpleNamespace
from contextlib import contextmanager

import pytest
from fastapi import HTTPException
from backend.models import ChatRequest, ProductFacts
from backend.conversation_context import history_notices
from backend.release_gate import ReviewedClause
from tests.test_issue_planning import pipeline


def turn(engine,rows,text,values=None):
    reply=None
    if values is not None:
        reply=dict(turn_id=rows[0]['id'],answers=[dict(question_id='review_'+key,answer=value)
                                                  for key,value in values.items()])
    req=ChatRequest(question=text,clarification_reply=reply)
    answer,payload,_=engine.respond(req,rows)
    rows.insert(0,dict(id=uuid4(),question=payload.question,jurisdiction='India',legal_as_of=None,
                       input_type='text',facts=payload.facts.model_dump(),answer=answer.model_dump(mode='json')))
    return answer


def test_owned_questions_corrections_and_unknown():
    engine,_,embed,_=pipeline()
    rows=[]
    first=turn(engine,rows,'Assess my product')
    assert [q.id for q in first.clarification_questions]==['review_intended_use']
    second=turn(engine,rows,'reply',{'intended_use':'Food'})
    assert [q.id for q in second.clarification_questions]==['review_therapeutic_claims']
    third=turn(engine,rows,'reply',{'therapeutic_claims':'Not sure'})
    assert third.status=='abstained' and not third.claims
    assert third.context['assessment_v2']['facts']['therapeutic_claims']=='unknown'
    updated=turn(engine,rows,'Change therapeutic claims to no')
    assert updated.context['assessment_v2']['route']=='food'
    history_notices(list(reversed(rows)),None)
    assert 'context_notice' in rows[1]
    stale=ChatRequest(question='x',clarification_reply=dict(turn_id=rows[2]['id'],
        answers=[dict(question_id='review_therapeutic_claims',answer='Yes')]))
    with pytest.raises(HTTPException):
        engine.respond(stale,rows)
    embed.encode.assert_not_called()


@pytest.mark.parametrize('use,basis,domain',[
    ('medicine','authoritative_modified','proprietary'),('medicine','new','new_drug'),
    ('medicine','authoritative_unchanged','classical'),('medicine','purified_fraction','phytopharmaceutical'),
    ('food','unknown','food'),('cosmetic','unknown','cosmetic'),('research','unknown','research')])
def test_candidate_families(use,basis,domain):
    engine,_,_,_=pipeline()
    req=ChatRequest(question='Review my product',facts=ProductFacts(intended_use=use,
                    formulation_basis=basis,therapeutic_claims='no'))
    answer,_,_=engine.respond(req,[])
    assert answer.context['assessment_v2']['route']==domain
    assert 0<len(answer.clarification_questions)<=4
    assert not answer.claims
    assert all(q.id.removeprefix('review_') not in req.facts.model_dump() for q in answer.clarification_questions)


def test_review_clause_rejects_other_scope_and_bad_offset():
    clause=ReviewedClause(domain='product',route='food',when={'intended_use':'food'},
                          quote='Synthetic statutory wording',offset=0)
    row=dict(original_text=clause.quote,jurisdiction='India')
    clause.validate_source(row)
    with pytest.raises(ValueError):
        clause.validate_source(dict(row,jurisdiction='International'))
    with pytest.raises(ValueError):
        clause.model_copy(update={'offset':1}).validate_source(row)


@pytest.mark.skipif(os.getenv('IPShakti_TEST_DATABASE')!='1',reason='rollback only')
def test_clause_in_reviewed_manifest():
    import psycopg
    from psycopg.rows import dict_row
    from backend.config import Settings
    from backend.knowledge import KnowledgeStore
    from backend.monitor import observe
    from backend.release_gate import Attestation,seal,select_manifest
    from backend.repository import Repository
    from tests.test_knowledge import seed,decision
    staging=Settings(_env_file='.env.staging')
    assert staging.app_env=='staging'
    first,second=uuid4(),uuid4()
    settings=Settings(_env_file=None,knowledge_enabled=True,knowledge_channel='pilot_'+uuid4().hex,
        embedding_revision='knowledge-test',knowledge_legal_reviewer_user_ids=f'{first},{second}')
    with psycopg.connect(staging.database_url,sslmode='require',connect_timeout=10,row_factory=dict_row) as db, db.transaction(force_rollback=True):
        db.execute("set local lock_timeout='4s'")
        db.execute(Path('database/reviewed_release.sql').read_text(encoding='utf8'))
        @contextmanager
        def connection():
            with db.transaction():
                yield db
        repo=Repository(settings)
        repo._pool=SimpleNamespace(connection=connection)
        store=KnowledgeStore(repo)
        old,_,snap=seed(db,with_chunks=True)
        row=db.execute("""select k.body,k.body_sha256,c.source_id from ipshakti.knowledge_versions v
            join ipshakti.knowledge_snapshots k on k.id=v.snapshot_id
            join ipshakti.chunks c on c.id=v.chunk_id where v.id=%s""",(old,)).fetchone()
        db.execute('update ipshakti.sources set sha256=%s where id=%s',(row['body_sha256'],row['source_id']))
        store.decide(old,decision('legal_approve',0,effective_from=date(2024,1,1),dates_verified=True),first,legal=True)
        store.decide(old,decision('activate',1),first,legal=True)
        rule=dict(route='food',domain='marketing',when={'therapeutic_claims':'no'},
                  quote='Synthetic statutory wording',offset=0)
        member=Attestation(id=old,preparer=uuid4(),rights_reference='Synthetic rights only',
            decision_reference='Synthetic review only',authority_role='binding',cadence_days=1,
            dependencies=[],references_complete=True,tables_verified=True,clauses=[rule])
        key=seal(db,settings,second,[member],[])
        observe(db,snap,fetch=lambda *_:(bytes(row['body']),'application/pdf',''))
        select_manifest(db,settings,second,key,None)
        assert repo.reviewed_clauses(date(2023,12,31),'food')==[]
        assert repo.reviewed_clauses(None,'cosmetic')==[]
        assert repo.reviewed_clauses(None,'food')[0]['provenance']['manifest']==key
        engine,_,_,_=pipeline()
        engine.settings=settings
        engine.repository=repo
        rows=[]
        turn(engine,rows,'Assess my product')
        turn(engine,rows,'reply',{'intended_use':'Food'})
        questions=turn(engine,rows,'reply',{'therapeutic_claims':'No'})
        result=turn(engine,rows,'reply',{q.id[7:]:'Not sure' for q in questions.clarification_questions})
        assert result.claims[0].text==rule['quote'] and result.retrieval['manifest']==key
        changed=turn(engine,rows,'Change therapeutic claims to yes')
        assert not changed.claims and not changed.evidence
        store.decide(old,decision('quarantine',2),first,legal=True)
        assert not repo.reviewed_clauses(None,'food')


def test_abs_to_ip_without_repeating_and_without_clearance():
    engine,_,_,_=pipeline()
    rows=[]
    answer=turn(engine,rows,'Check ABS')
    data={'actor':'Cultivator','control':'Foreign','resource':'Plant','origin':'India',
          'source':'Cultivated','community_knowledge':'Not sure','access_date':'2024-01-01',
          'use':'research','commercial_use':'Yes','transfer':'Yes','recipient':'Foreign',
          'ip_stage':'Filing','origin_certificate':'Not sure'}
    seen=set()
    while answer.status=='clarification':
        keys={q.id[7:] for q in answer.clarification_questions}
        assert keys and not seen.intersection(keys)
        seen.update(keys)
        answer=turn(engine,rows,'reply',{k:data[k] for k in keys})
    assert seen==set(data)
    assert answer.status=='abstained' and not answer.claims
    assert 'foreign' in next(i.note for i in answer.coverage if i.id=='review_abs')
    changed=turn(engine,rows,'Change transfer to no')
    assert 'recipient' not in changed.context['assessment_v2']['facts']
    turn(engine,rows,'Check IP')
    answer=turn(engine,rows,'reply',dict(asset='trade secret',prior_disclosure='No',
                                        collaborators='Yes',traditional_basis='Not sure'))
    assert 'confidentiality' in next(i.note for i in answer.coverage if i.id=='review_ip')
    assert answer.context['assessment_v2']['facts']['actor']=='cultivator'
    fresh=turn(engine,rows,'Assess my product')
    assert 'actor' not in fresh.context['assessment_v2']['facts']


def test_proposed_and_printed_wording_do_not_merge():
    engine,_,_,_=pipeline()
    rows=[]
    turn(engine,rows,'Check marketing')
    answer=turn(engine,rows,'reply',dict(presentation='capsule',proposed_wording='draft',confirmed_label='Not sure'))
    facts=answer.context['assessment_v2']['facts']
    assert facts['proposed_wording']=='draft' and facts['confirmed_label']=='unknown'
    assert not answer.claims


def test_compatibility_profile_keeps_embedding_contract():
    engine,repo,embed,_=pipeline()
    engine.settings.exact_lookup_without_embedding=False
    embed.encode.return_value=[[0.1]*1024]*2
    engine.chat(ChatRequest(question='Explain Ayurveda Aahara Regulation 13 and Regulation 4.'))
    assert repo.search.call_count==2
    embed.encode.assert_called_once()



@pytest.mark.parametrize('basis,key',[
    ('authoritative_modified','listed_ingredients'),
    ('purified_fraction','standardised')])
def test_contrary_answers_block_route(basis,key):
    from backend.assessment import assess
    from backend.intake import question,decode
    options=question('formulation_basis').options
    assert basis in [decode('formulation_basis',v) for v in options]
    facts=ProductFacts(intended_use='medicine',formulation_basis=basis)
    assert assess(facts,{key:'no'})['route']=='unresolved'


def test_stale_form_cannot_reverse_a_correction():
    engine,_,_,_=pipeline()
    rows=[]
    turn(engine,rows,'Assess my product')
    turn(engine,rows,'reply',{'intended_use':'Cosmetic'})
    turn(engine,rows,'reply',{'therapeutic_claims':'No'})
    turn(engine,rows,'Change therapeutic claims to yes')
    answer,_,_=engine.respond(ChatRequest(question='Check IP',facts=ProductFacts(
        intended_use='cosmetic',therapeutic_claims='no')),rows)
    assert answer.context['assessment_v2']['route']=='unresolved'
    assert answer.facts_used.therapeutic_claims=='yes'
