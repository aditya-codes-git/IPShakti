from uuid import uuid4
from unittest.mock import Mock
from fastapi import HTTPException
import pytest
from backend.knowledge import KnowledgeStore
from backend.knowledge_models import identity, ReferenceDecision
from tests.test_knowledge import knowledge_db,seed


def test_admin_cannot_confirm_a_reference():
    with pytest.raises(HTTPException) as exc:
        KnowledgeStore(Mock()).bind_reference('x',None,uuid4())
    assert exc.value.status_code==403


def test_review_binding_is_one_time_and_does_not_approve(knowledge_db):
    conn,store=knowledge_db
    src,same,_=seed(conn)
    target,_,_=seed(conn)
    link=identity(str(uuid4()))
    conn.execute("""insert into ipshakti.knowledge_links(id,from_version,target_locator,kind,source_text)
                  values (%s,%s,'Section 1','cross_reference','statutory wording')""",(link,src))
    decision=ReferenceDecision(source_version=src,target_version=target,notes='Synthetic rollback fixture')
    actor=uuid4()
    with pytest.raises(HTTPException):
        store.bind_reference(link,decision.model_copy(update={'target_version':same}),actor,True)
    assert store.bind_reference(link,decision,actor,True)['link']==link
    with pytest.raises(HTTPException):
        store.bind_reference(link,decision,actor,True)
    assert conn.execute('select state from ipshakti.knowledge_versions where id=%s',(src,)).fetchone()['state']=='technical_checked'
    assert conn.execute("select actor_id from ipshakti.knowledge_events where entity_id=%s and action='reference_bound'",(src,)).fetchone()['actor_id']==actor
