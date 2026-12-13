"""Private official-source registry and explicit review lifecycle.

All content is immutable. Administrative decisions are audited in the same
transaction. Source-management access never implies legal-review permission.
"""
import hashlib
import json
from datetime import date
from uuid import UUID
from threading import BoundedSemaphore

from fastapi import APIRouter, Depends, HTTPException, Response
from fastapi.encoders import jsonable_encoder
from psycopg.types.json import Jsonb

from .auth import require_user
from .knowledge_models import SourceCandidate, ReviewDecision, TableReview, SnapshotDecision, identity, official_url

_source_check_slot=BoundedSemaphore(1)


def role_ids(value):
    return {UUID(part.strip()) for part in value.split(',') if part.strip()}


def eligibility_sql(as_of):
    """Same permission/date gate for lexical and semantic candidates.

    Missing metadata fails closed when enabled. Snapshot mode preserves only
    the original technically screened release; it does not certify current law.
    """
    scope = ("v.state in ('active','superseded') and v.dates_verified and v.effective_from<=%(legal_as_of)s "
             "and (v.effective_until is null or %(legal_as_of)s<v.effective_until)" if as_of else
             "((v.legacy_release=c.release and v.state='technical_checked') or (v.state='active' and v.dates_verified and v.effective_from<=current_date and (v.effective_until is null or current_date<v.effective_until)))")
    return f''' and exists (select 1 from ipshakti.knowledge_versions v
      join ipshakti.knowledge_snapshots ks on ks.id=v.snapshot_id
      where v.chunk_id=c.id and ks.origin='public_official' and ks.state='technical_checked'
        and ({scope})
        and (not v.table_based or exists(select 1 from ipshakti.knowledge_tables kt where kt.version_id=v.id))
        and coalesce((select sum(length(kt.payload::text)) from ipshakti.knowledge_tables kt where kt.version_id=v.id),0)<=12000
        and not exists(select 1 from ipshakti.knowledge_tables kt where kt.version_id=v.id and kt.state<>'legal_reviewed'))'''


class KnowledgeStore:
    def __init__(self, repository):
        self.repository=repository

    @staticmethod
    def event(conn,kind,ident,action,actor,details):
        conn.execute('''insert into ipshakti.knowledge_events(entity_type,entity_id,action,actor_id,details)
          values (%s,%s,%s,%s,%s)''',(kind,ident,action,actor,Jsonb(jsonable_encoder(details))))

    def list(self):
        with self.repository.pool.connection() as conn:
            return conn.execute('''select s.id,s.document_id,s.state,s.source_id,s.declared_hash,s.hash_kind,s.body_sha256,
              s.body is not null as original_available,s.media_type,s.notification_date,s.acquired_at,
              coalesce(s.metadata->'proposed_edition'->>'title',d.title) as title,d.authority,d.topic,d.document_type,d.jurisdiction,d.language,s.official_url,
              (select count(*) from ipshakti.knowledge_versions v where v.snapshot_id=s.id) as versions,
              (select count(*) from ipshakti.knowledge_versions v where v.snapshot_id=s.id and v.chunk_id is not null) as indexed_versions,
              (select count(*) from ipshakti.knowledge_tables t where t.snapshot_id=s.id) as tables
              from ipshakti.knowledge_snapshots s join ipshakti.knowledge_documents d on d.id=s.document_id
              order by d.authority,d.title,s.acquired_at desc limit 250''').fetchall()

    def search_extractions(self,query,topic=None):
        """Private review queue. Never use this query for serving or generation."""
        if not 2<=len(query.strip())<=300:
            raise ValueError('Search needs 2 to 300 characters')
        with self.repository.pool.connection() as conn:
            return conn.execute("""with terms as (
                  select to_tsquery('english',string_agg(quote_literal(term),' | ')) q,
                         array_agg(term) words
                  from unnest(tsvector_to_array(to_tsvector('english',%(query)s))) term),
                pool as materialized (
                  select v.id,v.snapshot_id,p.locator,d.topic,d.title,d.authority,d.jurisdiction,
                    s.official_url,s.body_sha256,v.text_sha256,v.page_start,v.page_end,
                    v.table_based,v.state,v.original_text,
                    lower(p.locator)=lower(%(query)s) exact,
                    to_tsvector('english',v.original_text) body
                  from ipshakti.knowledge_versions v
                  join ipshakti.knowledge_snapshots s on s.id=v.snapshot_id
                  join ipshakti.knowledge_provisions p on p.id=v.provision_id and p.document_id=s.document_id
                  join ipshakti.knowledge_documents d on d.id=s.document_id cross join terms
                  where v.state='extracted' and s.state in ('extracted','technical_checked')
                    and v.chunk_id is null and s.body_sha256 is not null
                    and (%(topic)s::text is null or d.topic=%(topic)s)
                    and (to_tsvector('english',v.original_text) @@ terms.q
                         or lower(p.locator)=lower(%(query)s))),
                matches as (
                  select id,word,count(*) over(partition by word) frequency,
                    word=any(tsvector_to_array(to_tsvector('english',left(original_text,120)))) near_heading
                  from pool cross join terms cross join lateral unnest(terms.words) word
                  where word=any(tsvector_to_array(body))),
                scores as (
                  select id,sum((1+near_heading::int)*ln(1+(select count(*) from pool)::float/frequency)) score
                  from matches group by id)
                select id,snapshot_id,locator,topic,title,authority,jurisdiction,official_url,body_sha256,
                       text_sha256,page_start,page_end,table_based,state,
                       ts_headline('english',original_text,terms.q,
                          'StartSel=[,StopSel=],MaxWords=40,MinWords=16') excerpt
                from pool left join scores using(id) cross join terms
                order by exact desc, score desc nulls last,ts_rank_cd(body,terms.q,32) desc,id limit 10""",
                dict(query=query.strip(),topic=topic)).fetchall()

    def bind_reference(self,ident,decision,actor,legal=False):
        if not legal:
            raise HTTPException(403,'Legal reviewer required.')
        with self.repository.pool.connection() as conn:
            row=conn.execute("""select t.provision_id
                from ipshakti.knowledge_links l
                join ipshakti.knowledge_versions v on v.id=l.from_version
                join ipshakti.knowledge_snapshots s on s.id=v.snapshot_id
                join ipshakti.knowledge_documents d on d.id=s.document_id
                join ipshakti.knowledge_versions t on t.id=%s
                join ipshakti.knowledge_snapshots ts on ts.id=t.snapshot_id
                join ipshakti.knowledge_documents td on td.id=ts.document_id
                where l.id=%s and l.kind='cross_reference' and not l.reviewed
                  and l.target_provision is null and v.id=%s
                  and s.state='technical_checked' and ts.state='technical_checked'
                  and v.state='technical_checked' and v.chunk_id is null and v.legacy_release is null
                  and t.state in ('technical_checked','legal_reviewed','active')
                  and v.provision_id<>t.provision_id and d.jurisdiction=td.jurisdiction
                  and length(trim(l.source_text))>0 and strpos(v.original_text,l.source_text)>0
                for update of l,v,t,s,ts""",(decision.target_version,ident,decision.source_version)).fetchone()
            if not row:
                raise HTTPException(409,'Check link, versions, jurisdiction and technical review state.')
            conn.execute("""update ipshakti.knowledge_links set target_provision=%s,reviewed=true
                where id=%s""",(row['provision_id'],ident))
            self.event(conn,'version',decision.source_version,'reference_bound',actor,
                       dict(link=ident,**decision.model_dump()))
        return {'link':ident,'target_provision':row['provision_id']}

    def detail(self,ident):
        with self.repository.pool.connection() as conn:
            snapshot=conn.execute('''select s.id,s.state,s.document_id,s.source_id,s.official_url,s.declared_hash,
              s.hash_kind,s.body_sha256,s.media_type,s.notification_date,s.acquired_at,s.metadata,
              s.body is not null as original_available,coalesce(s.metadata->'proposed_edition'->>'title',d.title) as title,d.authority,d.document_type,d.jurisdiction,d.language
              from ipshakti.knowledge_snapshots s join ipshakti.knowledge_documents d on d.id=s.document_id where s.id=%s''',(ident,)).fetchone()
            if not snapshot:
                raise HTTPException(404,'Source snapshot not found.')
            snapshot['versions']=conn.execute('''select v.*,p.locator from ipshakti.knowledge_versions v
              join ipshakti.knowledge_provisions p on p.id=v.provision_id where snapshot_id=%s order by p.locator,v.id limit 500''',(ident,)).fetchall()
            snapshot['tables']=conn.execute('''select id,page,version_id,payload,payload_sha256,state,review_notes,reviewed_at
              from ipshakti.knowledge_tables where snapshot_id=%s order by page,id limit 100''',(ident,)).fetchall()
            snapshot['links']=conn.execute('''select l.* from ipshakti.knowledge_links l join ipshakti.knowledge_versions v
              on v.id=l.from_version where v.snapshot_id=%s order by l.id limit 1000''',(ident,)).fetchall()
            snapshot['events']=conn.execute('''select sequence,entity_type,entity_id,action,actor_id,details,created_at
              from ipshakti.knowledge_events where (entity_type='snapshot' and entity_id=%s)
                or (entity_type='version' and entity_id in (select id from ipshakti.knowledge_versions where snapshot_id=%s))
                or (entity_type='table' and entity_id in (select id from ipshakti.knowledge_tables where snapshot_id=%s))
              order by sequence desc limit 200''',(ident,ident,ident)).fetchall()
            return snapshot

    def register(self,candidate,actor):
        doc=candidate.document_id or identity(candidate.authority,candidate.url,candidate.jurisdiction)
        ident=identity(doc,'discovery',candidate.model_dump(mode='json'))
        with self.repository.pool.connection() as conn:
            if candidate.document_id:
                existing=conn.execute('select authority,jurisdiction from ipshakti.knowledge_documents where id=%s',(doc,)).fetchone()
                if not existing or (existing['authority'],existing['jurisdiction'])!=(candidate.authority,candidate.jurisdiction):
                    raise HTTPException(409,'Select an existing instrument with matching authority and jurisdiction.')
            conn.execute('''insert into ipshakti.knowledge_documents(id,title,authority,document_type,jurisdiction,language,topic,canonical_url)
              values (%s,%s,%s,%s,%s,%s,%s,%s) on conflict do nothing''',
              (doc,candidate.title,candidate.authority,candidate.document_type,candidate.jurisdiction,candidate.language,candidate.topic,candidate.url))
            created=conn.execute('''insert into ipshakti.knowledge_snapshots(id,document_id,official_url,declared_hash,hash_kind,state,notification_date,metadata)
              values (%s,%s,%s,%s,'legacy_source_record','discovered',%s,%s) on conflict do nothing returning id''',
              (ident,doc,candidate.url,identity(candidate.model_dump(mode='json')),candidate.notification_date,Jsonb({'registration_only':True,'proposed_edition':candidate.model_dump(mode='json')}))).fetchone()
            if created:
                self.event(conn,'snapshot',ident,'discovered',actor,{'source':'official URL registration; no extraction or legal approval'})
        return {'id':ident,'state':'discovered'}

    def original(self,ident):
        with self.repository.pool.connection() as conn:
            row=conn.execute('select body,body_sha256,media_type from ipshakti.knowledge_snapshots where id=%s',(ident,)).fetchone()
        if not row or row['body'] is None:
            raise HTTPException(404,'Original snapshot bytes are not available; the live official URL is not an immutable archive.')
        body=bytes(row['body'])
        if hashlib.sha256(body).hexdigest()!=row['body_sha256']:
            raise HTTPException(503,'Snapshot integrity check failed.')
        return body,row['media_type']

    def decide_snapshot(self,ident,decision,actor):
        with self.repository.pool.connection() as conn:
            row=conn.execute('select state,body is not null as available from ipshakti.knowledge_snapshots where id=%s for update',(ident,)).fetchone()
            if not row:raise HTTPException(404,'Source snapshot not found.')
            if row['state']!=decision.expected_state:raise HTTPException(409,'Source state changed; reload first.')
            if decision.action=='technical_approve' and (row['state']!='extracted' or not row['available']):
                raise HTTPException(409,'An archived and extracted source is required for technical approval.')
            state='technical_checked' if decision.action=='technical_approve' else 'quarantined'
            conn.execute('update ipshakti.knowledge_snapshots set state=%s where id=%s',(state,ident))
            self.event(conn,'snapshot',ident,decision.action,actor,decision.model_dump(mode='json'))
        return {'id':ident,'state':state}

    def decide(self,ident,decision,actor,legal=False):
        if decision.action in ('legal_approve','activate','supersede') and not legal:
            raise HTTPException(403,'An independently authorized legal reviewer is required.')
        with self.repository.pool.connection() as conn:
            # Serialize decisions across versions of one provision (overlap safety).
            provision=conn.execute('select provision_id from ipshakti.knowledge_versions where id=%s',(ident,)).fetchone()
            if not provision:
                raise HTTPException(404,'Provision version not found.')
            conn.execute('select id from ipshakti.knowledge_provisions where id=%s for update',(provision['provision_id'],))
            row=conn.execute('select * from ipshakti.knowledge_versions where id=%s for update',(ident,)).fetchone()
            if row['revision']!=decision.revision:
                raise HTTPException(409,'This version changed. Reload before reviewing.')
            action=decision.action
            state=row['state']
            if action=='quarantine':
                target='quarantined'
            elif action=='technical_approve':
                if state!='extracted':
                    raise HTTPException(409,'Only extracted content can receive technical approval.')
                target='technical_checked'
            elif action=='legal_approve':
                if state!='technical_checked':
                    raise HTTPException(409,'Technical approval is required before legal review.')
                original=conn.execute('select body_sha256,body is not null as available,state from ipshakti.knowledge_snapshots where id=%s',(row['snapshot_id'],)).fetchone()
                if not original['available'] or original['state']!='technical_checked':
                    raise HTTPException(409,'A technically checked, archived original is required for legal review.')
                conn.execute('''update ipshakti.knowledge_versions set effective_from=%s,effective_until=%s,
                  dates_verified=true,reviewed_by=%s,reviewed_at=now() where id=%s''',
                  (decision.effective_from,decision.effective_until,actor,ident))
                target='legal_reviewed'
            elif action=='activate':
                if state!='legal_reviewed' or not row['dates_verified']:
                    raise HTTPException(409,'Reviewed effective dates are required before activation.')
                tables=conn.execute('select state from ipshakti.knowledge_tables where version_id=%s',(ident,)).fetchall()
                if (row['table_based'] and not tables) or any(t['state']!='legal_reviewed' for t in tables):
                    raise HTTPException(409,'Required table cells, units and footnotes must be reviewed first.')
                overlap=conn.execute('''select id from ipshakti.knowledge_versions where provision_id=%s and snapshot_id<>%s
                  and state in ('active','superseded') and dates_verified
                  and daterange(effective_from,effective_until,'[)') && daterange(%s,%s,'[)') limit 1''',
                  (row['provision_id'],row['snapshot_id'],row['effective_from'],row['effective_until'])).fetchone()
                if overlap:
                    raise HTTPException(409,'A different active snapshot overlaps this legal interval. Review supersession first.')
                target='active'
            elif action=='supersede':
                successor=conn.execute('select * from ipshakti.knowledge_versions where id=%s',(decision.successor_id,)).fetchone()
                if (state!='active' or not successor or successor['snapshot_id']==row['snapshot_id']
                    or successor['provision_id']!=row['provision_id'] or successor['state'] not in ('legal_reviewed','active')
                    or not successor['dates_verified'] or successor['effective_from']!=decision.effective_until
                    or decision.effective_until<=row['effective_from']):
                    raise HTTPException(409,'Supersession needs an approved successor with a matching effective boundary.')
                conn.execute('update ipshakti.knowledge_versions set effective_until=%s where id=%s',(decision.effective_until,ident))
                conn.execute('''insert into ipshakti.knowledge_links(id,from_version,target_provision,target_locator,kind,source_text,reviewed)
                  values (%s,%s,%s,%s,'supersedes',%s,true) on conflict do nothing''',
                  (identity(decision.successor_id,ident,'supersedes'),decision.successor_id,row['provision_id'],ident,decision.notes))
                target='superseded'
            conn.execute('update ipshakti.knowledge_versions set state=%s,revision=revision+1 where id=%s',(target,ident))
            self.event(conn,'version',ident,action,actor,{**decision.model_dump(mode='json'),'previous_state':state,'new_state':target})
        return {'id':ident,'state':target,'revision':decision.revision+1}

    def review_table(self,ident,decision,actor,legal=False):
        if decision.action=='legal_approve' and not legal:
            raise HTTPException(403,'An independently authorized legal reviewer is required.')
        target='legal_reviewed' if decision.action=='legal_approve' else 'quarantined'
        with self.repository.pool.connection() as conn:
            row=conn.execute('select state from ipshakti.knowledge_tables where id=%s for update',(ident,)).fetchone()
            if not row:
                raise HTTPException(404,'Table artifact not found.')
            conn.execute('update ipshakti.knowledge_tables set state=%s,review_notes=%s,reviewed_by=%s,reviewed_at=now() where id=%s',
                (target,decision.notes,actor,ident))
            self.event(conn,'table',ident,decision.action,actor,decision.model_dump(mode='json'))
        return {'id':ident,'state':target}

    def export_candidate(self):
        """A review manifest, never a mutation of the serving chunk/vector release."""
        with self.repository.pool.connection() as conn:
            versions=conn.execute('''select v.id,v.chunk_id,v.snapshot_id,v.provision_id,v.state,v.text_sha256,v.effective_from,
              v.effective_until,v.dates_verified,v.legacy_release,s.body_sha256
              from ipshakti.knowledge_versions v join ipshakti.knowledge_snapshots s on s.id=v.snapshot_id order by v.id''').fetchall()
            tables=conn.execute('select id,payload_sha256,state from ipshakti.knowledge_tables order by id').fetchall()
        payload=jsonable_encoder({'versions':versions,'tables':tables})
        return {'schema_version':1,'status':'candidate_not_activated','content_sha256':identity(payload),**payload,
            'limits':'No new vector release is selected by exporting this manifest. No unreviewed date/table conclusion is approved.'}


def knowledge_router(store,settings):
    router=APIRouter(prefix='/api/knowledge')
    admins=role_ids(settings.knowledge_admin_user_ids)
    reviewers=role_ids(settings.knowledge_legal_reviewer_user_ids)

    def allowed(user=Depends(require_user)):
        if not settings.knowledge_enabled or user.id not in admins|reviewers:
            raise HTTPException(403,'Source review is restricted to authorized reviewers.')
        return user

    @router.get('/access')
    def access(response:Response,user=Depends(require_user)):
        response.headers['Cache-Control']='private, no-store'
        return {'enabled':settings.knowledge_enabled,'admin':settings.knowledge_enabled and user.id in admins,
                'legal_reviewer':settings.knowledge_enabled and user.id in reviewers}

    @router.get('/extractions')
    def search_extractions(response:Response,q:str,topic:str|None=None,user=Depends(allowed)):
        response.headers['Cache-Control']='private, no-store'
        if not 2<=len(q.strip())<=300:
            raise HTTPException(422,'Search needs 2 to 300 characters.')
        return {'review_only':True,'serving':False,'results':store.search_extractions(q,topic)}

    @router.get('/snapshots')
    def snapshots(response:Response,user=Depends(allowed)):
        response.headers['Cache-Control']='private, no-store'
        return {'snapshots':store.list()}

    @router.get('/snapshots/{ident}')
    def detail(ident:str,response:Response,user=Depends(allowed)):
        response.headers['Cache-Control']='private, no-store'
        return store.detail(ident)

    @router.get('/snapshots/{ident}/original')
    def original(ident:str,user=Depends(allowed)):
        body,media=store.original(ident)
        pdf=media=='application/pdf'
        return Response(body,media_type='application/pdf' if pdf else 'text/plain',headers={
            'Cache-Control':'private, no-store','X-Content-Type-Options':'nosniff',
            'Content-Disposition':f'inline; filename="source.{"pdf" if pdf else "txt"}"',
            'Content-Security-Policy':"default-src 'none'; sandbox"})

    @router.post('/snapshots')
    def register(candidate:SourceCandidate,user=Depends(allowed)):
        return store.register(candidate,user.id)

    @router.post('/snapshots/{ident}/decision')
    def snapshot_decision(ident:str,decision:SnapshotDecision,user=Depends(allowed)):
        return store.decide_snapshot(ident,decision,user.id)

    @router.post('/snapshots/{ident}/check')
    def check(ident:str,user=Depends(allowed)):
        from .source_watch import fetch_official,record_change
        if not _source_check_slot.acquire(blocking=False):
            raise HTTPException(429,'A source check is already running. Wait for it to finish.')
        try:
            detail=store.detail(ident)
            body,media,_=fetch_official(detail['official_url'],detail['media_type']=='application/pdf')
            return record_change(store,ident,body,media,user.id)
        except (ValueError, OSError):
            raise HTTPException(503,'Official source could not be checked safely. No evidence was activated.') from None
        except Exception:
            raise HTTPException(503,'Official source check failed. Retry later; no evidence was activated.') from None
        finally:
            _source_check_slot.release()

    @router.post('/versions/{ident}/decision')
    def decide(ident:str,decision:ReviewDecision,user=Depends(allowed)):
        return store.decide(ident,decision,user.id,user.id in reviewers)

    @router.post('/tables/{ident}/decision')
    def table(ident:str,decision:TableReview,user=Depends(allowed)):
        return store.review_table(ident,decision,user.id,user.id in reviewers)

    @router.get('/candidate-manifest')
    def candidate(response:Response,user=Depends(allowed)):
        response.headers['Cache-Control']='private, no-store'
        return {**store.export_candidate(),'serving_release':settings.corpus_release,
                'embedding_profile':{'model':settings.embedding_model,'revision':settings.embedding_revision,'dimensions':1024}}

    if settings.app_env == 'staging':
        from .knowledge_models import ReferenceDecision

        @router.post('/references/{ident}/bind')
        def bind(ident:str,decision:ReferenceDecision,user=Depends(allowed)):
            return store.bind_reference(ident,decision,user.id,user.id in reviewers)

    if settings.app_env == 'staging' and settings.knowledge_channel:
        from .review_routes import register as register_review_routes
        register_review_routes(router,store,settings,allowed,reviewers)
    return router
