"""Opt-in staging test. All DDL and synthetic data roll back together."""
from contextlib import contextmanager
from datetime import date
import os
from pathlib import Path
from types import SimpleNamespace
from uuid import uuid4

import psycopg
from psycopg.rows import dict_row
import pytest

from backend.config import Settings
from backend.conversations import ChatStore
from backend.monitor import observe, resolve
from backend.release_gate import Attestation, Relation, seal, select_manifest
from backend.repository import Repository
from tests.test_knowledge import seed, decision
from backend.knowledge import KnowledgeStore


@pytest.mark.skipif(os.getenv('IPShakti_TEST_DATABASE')!='1',reason='Requires isolated rollback-only staging')
def test_amendment_and_revocation():
    staging = Settings(_env_file='.env.staging')
    assert staging.app_env == 'staging'
    author, first, second = uuid4(), uuid4(), uuid4()
    settings = Settings(_env_file=None,knowledge_enabled=True,knowledge_channel='test_'+uuid4().hex,
                        embedding_revision='knowledge-test',knowledge_legal_reviewer_user_ids=f'{first},{second}')
    db = psycopg.connect(staging.database_url,sslmode='require',connect_timeout=10,row_factory=dict_row)
    try:
        db.execute("set local lock_timeout='4s'")
        db.execute(Path('database/reviewed_release.sql').read_text(encoding='utf8'))
        @contextmanager
        def connection():
            with db.transaction():
                yield db
        repo = Repository(settings)
        repo._pool = SimpleNamespace(connection=connection)
        store = KnowledgeStore(repo)
        old,new,snap1 = seed(db,with_chunks=True)
        def versions():
            return db.execute('''select v.id,v.chunk_id,k.id as snapshot,k.body,k.body_sha256,c.source_id
                from ipshakti.knowledge_versions v join ipshakti.knowledge_snapshots k on v.snapshot_id=k.id
                join ipshakti.chunks c on c.id=v.chunk_id where v.id=any(%s)''',([old,new],)).fetchall()
        units = {row['id']:row for row in versions()}
        def ok(*args):
            return bytes(units[old]['body']),'application/pdf','https://ipindia.gov.in/test'
        for unit in units.values():
            db.execute('update ipshakti.sources set sha256=%s where id=%s',(unit['body_sha256'],unit['source_id']))
        def attest(ident, **changes):
            values=dict(id=ident,preparer=author,rights_reference='Synthetic fixture rights',
                        decision_reference='Synthetic review decision',authority_role='binding',cadence_days=1,
                        dependencies=[],references_complete=True,tables_verified=True)
            return Attestation(**{**values,**changes})
        def choose(key, previous):
            return select_manifest(db,settings,second,key,previous)
        assert repo.count()==0
        with pytest.raises(ValueError):
            seal(db,settings,second,[attest(old)],[])
        start=date(2020,1,1)
        boundary=date(2024,1,1)
        store.decide(old,decision('legal_approve',0,effective_from=start,dates_verified=True),first,legal=True)
        store.decide(old,decision('activate',1),first,legal=True)
        with pytest.raises(ValueError):
            seal(db,settings,first,[attest(old)],[])
        with pytest.raises(ValueError):
            seal(db,settings,second,[attest(old,dependencies=[new])],[])
        with db.transaction(force_rollback=True):
            db.execute('''insert into ipshakti.knowledge_tables(id,snapshot_id,version_id,page,payload,payload_sha256)
                values (%s,%s,%s,1,'{}',%s)''',(uuid4().hex,snap1,old,'0'*64))
            with pytest.raises(ValueError):
                seal(db,settings,second,[attest(old)],[])
        before=seal(db,settings,second,[attest(old)],[])
        with pytest.raises(ValueError):
            choose(before,None)
        assert observe(db,snap1,fetch=ok)=='unchanged'
        choose(before,None)
        assert repo.count()==1
        store.decide(new,decision('legal_approve',0,effective_from=boundary,dates_verified=True),first,legal=True)
        store.decide(old,decision('supersede',2,successor_id=new,effective_from=start,effective_until=boundary),first,legal=True)
        assert repo.count()==0
        store.decide(new,decision('activate',1),first,legal=True)
        snap2 = units[new]['snapshot']
        observe(db,snap2,fetch=ok)
        link=Relation(source=new,target=old,kind='supersedes',evidence='Synthetic',start_offset=0,end_offset=9,
                      effective_from=boundary,mandatory=False)
        after=seal(db,settings,second,[attest(old),attest(new)],[link])
        choose(after,before)
        assert db.execute('select count(*) n from ipshakti.review_edges where digest=%s',(after,)).fetchone()['n']==1
        for vector in (None,[1.0]+[0.0]*1023):
            for when,version in [(date(2023,12,31),old),(boundary,new),(None,new)]:
                result=repo.search('synthetic statutory',vector,'India','patent',when)
                assert len(result)==1 and result[0].id==units[version]['chunk_id']
                assert result[0].provenance['manifest']==after
                assert not repo.search('synthetic statutory',vector,'International','patent',when)
        with pytest.raises(psycopg.Error),db.transaction():
            db.execute("update ipshakti.review_manifests set payload='{}' where digest=%s",(after,))
        correction=seal(db,settings,second,[attest(old),attest(new,decision_reference='Corrected review record')],[link])
        selected={'claims':[{'evidence_ids':[units[new]['chunk_id']]}],'retrieval':{'manifest':after}}
        chat=ChatStore(repo)
        assert chat.cache_sources_current(selected,None,db)
        choose(correction,after)
        assert not chat.cache_sources_current(selected,None,db)
        assert not chat.cache_sources_current({'claims':[]},None,db)
        with pytest.raises(ValueError):
            choose(after,before)
        choose(after,correction)
        assert chat.cache_sources_current(selected,None,db)
        assert observe(db,snap2,fetch=lambda *args:(b'changed','',''))=='changed'
        assert not repo.count()
        observe(db,snap2,fetch=ok)
        assert not repo.count()
        resolve(db,settings,second,snap2,'Synthetic correction inspected')
        assert repo.count()==1
        db.execute("""insert into ipshakti.review_observations(snapshot_id,observed_sha256,outcome,observed_at)
            select id,body_sha256,'unchanged',now()-interval '25 hours'
            from ipshakti.knowledge_snapshots where id=%s""",(snap2,))
        assert repo.count()==0
        observe(db,snap2,fetch=ok)
        assert repo.count()==1
        store.decide(new,decision('quarantine',2),first,legal=True)
        assert not repo.evidence_still_eligible({units[new]['chunk_id']},manifest=after)
        assert not repo.count()
        with pytest.raises(ValueError):
            choose(correction,after)
        # A corrigendum at the same legal boundary must have its own bytes and review.
        from backend.knowledge_models import digest
        fixed, snap3, source, chunk = [digest(uuid4().hex) for _ in range(4)]
        wording = 'Synthetic statutory corrected wording'
        body = b'%PDF-1.7 synthetic corrigendum ' + wording.encode()
        sha = digest(body)
        db.execute('''insert into ipshakti.knowledge_snapshots
            (id,document_id,official_url,declared_hash,hash_kind,body,body_sha256,media_type,state)
            select %s,document_id,official_url,%s,hash_kind,%s,%s,media_type,'technical_checked'
            from ipshakti.knowledge_snapshots where id=%s''',(snap3,sha,body,sha,snap2))
        db.execute('''insert into ipshakti.sources
            (id,title,url,jurisdiction,topic,version,checked_on,review_status,active,sha256)
            select %s,title,url,jurisdiction,topic,'Correction',current_date,review_status,true,%s
            from ipshakti.sources where id=%s''',(source,sha,units[new]['source_id']))
        db.execute('''insert into ipshakti.chunks
            (id,source_id,locator,content,release,embedding_revision,embedding)
            select %s,%s,locator,%s,release,embedding_revision,embedding
            from ipshakti.chunks where id=%s''',(chunk,source,wording,units[new]['chunk_id']))
        db.execute('''insert into ipshakti.knowledge_versions
            (id,provision_id,snapshot_id,original_text,text_sha256,extraction_method,state,chunk_id)
            select %s,provision_id,%s,%s,%s,'synthetic','technical_checked',%s
            from ipshakti.knowledge_versions where id=%s''',(fixed,snap3,wording,digest(wording),chunk,new))
        store.decide(fixed,decision('legal_approve',0,effective_from=boundary,dates_verified=True),first,legal=True)
        store.decide(fixed,decision('activate',1),first,legal=True)
        observe(db,snap3,fetch=lambda *args:(body,'application/pdf','https://ipindia.gov.in/test'))
        replacement=seal(db,settings,second,[attest(old),attest(fixed)],[link.model_copy(update={'source':fixed})])
        choose(replacement,after)
        assert [r.text for r in repo.search('corrected',None,'India','patent',boundary)] == [wording]
        assert not chat.cache_sources_current(selected,None,db)
        with pytest.raises(ValueError):
            choose(after,replacement)
        assert repo.count()==1
    finally:
        db.rollback()
        db.close()
