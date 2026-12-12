"""Account-owned research organization; never alters the retrieval or answer engine."""
import html
import json
from typing import Literal
from uuid import UUID, uuid4

from fastapi import APIRouter, Depends, HTTPException, Query, Response
from pydantic import BaseModel, ConfigDict, Field
from psycopg.types.json import Jsonb

from .auth import AuthUser, require_user
from .models import ProductFacts
from .answer_policy import reusable


def scoped_findings(conn, user, workspace=None):
    """Also check legacy snapshots against their original turn on display and export."""
    query = '''select f.*, t.jurisdiction as turn_scope from ipshakti.research_findings f
        join ipshakti.chat_turns t on t.id=f.turn_id where f.user_id=%s'''
    params = (user,)
    if workspace:
        query += ' and f.workspace_id=%s'
        params += (workspace,)
    findings = conn.execute(query+' order by f.created_at desc limit 200', params).fetchall()
    return [item for item in findings if snapshot_matches(item['snapshot'],item['turn_scope'])]


def snapshot_matches(snapshot, scope):
    return snapshot.get('jurisdiction',scope) == scope and all(
        row.get('jurisdiction',scope) == scope for row in snapshot.get('evidence',[]))


class Profile(BaseModel):
    model_config = ConfigDict(extra='forbid', str_strip_whitespace=True)
    name: str = Field(default='', max_length=120)
    description: str = Field(default='', max_length=2000)
    ingredients: str = Field(default='', max_length=2000)
    facts: ProductFacts = Field(default_factory=ProductFacts)


class WorkspaceWrite(BaseModel):
    model_config = ConfigDict(extra='forbid', str_strip_whitespace=True)
    title: str | None = Field(default=None, min_length=1, max_length=100)
    objective: str | None = Field(default=None, max_length=2000)
    profile: Profile | None = None
    pinned: bool | None = None


class FindingWrite(BaseModel):
    model_config = ConfigDict(extra='forbid')
    turn_id: UUID
    claim_index: int = Field(ge=0, le=100)
    workspace_id: UUID | None = None


class NoteWrite(BaseModel):
    model_config = ConfigDict(extra='forbid', str_strip_whitespace=True)
    note: str = Field(max_length=2000)


class TaskWrite(BaseModel):
    model_config = ConfigDict(extra='forbid', str_strip_whitespace=True)
    title: str = Field(min_length=1, max_length=500)


class TaskUpdate(BaseModel):
    model_config = ConfigDict(extra='forbid')
    done: bool


class ResearchStore:
    def __init__(self, repository):
        self.repository = repository

    @staticmethod
    def owned(conn, user, workspace):
        row = conn.execute('select * from ipshakti.research_workspaces where id=%s and user_id=%s', (workspace, user)).fetchone()
        if not row:
            raise HTTPException(404, 'Research workspace not found.')
        return row

    def listing(self, user):
        with self.repository.pool.connection() as conn:
            return conn.execute('select * from ipshakti.research_workspaces where user_id=%s order by pinned_at desc nulls last,updated_at desc limit 200', (user,)).fetchall()

    def create(self, user, data):
        if not data.title:
            raise HTTPException(422, 'Give your research a name.')
        with self.repository.pool.connection() as conn:
            return conn.execute('''insert into ipshakti.research_workspaces(id,user_id,title,objective,profile)
                values(%s,%s,%s,%s,%s) returning *''', (uuid4(),user,data.title,data.objective or '',Jsonb((data.profile or Profile()).model_dump()))).fetchone()

    def update(self, user, workspace, data):
        with self.repository.pool.connection() as conn:
            self.owned(conn,user,workspace)
            return conn.execute('''update ipshakti.research_workspaces set title=coalesce(%s,title),objective=coalesce(%s,objective),
                profile=coalesce(%s,profile),pinned_at=case when %s::boolean is null then pinned_at when %s then now() else null end,
                updated_at=now() where id=%s and user_id=%s returning *''',
                (data.title,data.objective,Jsonb(data.profile.model_dump()) if data.profile else None,data.pinned,data.pinned,workspace,user)).fetchone()

    def attach(self, user, workspace, conversation):
        with self.repository.pool.connection() as conn:
            self.owned(conn,user,workspace)
            if not conn.execute('select id from ipshakti.conversations where id=%s and user_id=%s', (conversation,user)).fetchone():
                raise HTTPException(404, 'Conversation not found.')
            conn.execute('''insert into ipshakti.workspace_conversations(workspace_id,conversation_id) values(%s,%s)
                on conflict(conversation_id) do update set workspace_id=excluded.workspace_id''', (workspace,conversation))
            conn.execute('update ipshakti.research_workspaces set updated_at=now() where id=%s', (workspace,))

    def detail(self, user, workspace):
        with self.repository.pool.connection() as conn:
            row = self.owned(conn,user,workspace)
            chats = conn.execute('''select c.id,c.title,c.title_status,c.updated_at,c.pinned_at from ipshakti.conversations c
                join ipshakti.workspace_conversations m on m.conversation_id=c.id where m.workspace_id=%s and c.user_id=%s
                order by c.updated_at desc limit 200''', (workspace,user)).fetchall()
            turns = conn.execute('''select t.id,t.question,t.answer,t.sequence,t.jurisdiction from ipshakti.chat_turns t
                join ipshakti.conversations c on c.id=t.conversation_id join ipshakti.workspace_conversations m on m.conversation_id=c.id
                where m.workspace_id=%s and c.user_id=%s and t.answer is not null order by t.sequence desc limit 100''', (workspace,user)).fetchall()
            findings = scoped_findings(conn,user,workspace)
            tasks = conn.execute('select * from ipshakti.research_tasks where workspace_id=%s order by created_at', (workspace,)).fetchall()
            unresolved, sources, seen = [], {}, set()
            for turn in turns:
                answer = turn['answer'] or {}
                if not reusable(answer, turn['jurisdiction']):
                    continue
                for issue in answer.get('coverage') or []:
                    key = (turn['id'],issue.get('id'),issue.get('title'))
                    if key in seen:
                        continue
                    seen.add(key)
                    if issue.get('status') != 'supported_points':
                        unresolved.append({**issue,'turn_id':turn['id'],'question':turn['question']})
                for source in answer.get('evidence') or []:
                    sources.setdefault(source['id'],source)
            return {**row,'conversations':chats,'findings':findings,'tasks':tasks,'unresolved':unresolved,'evidence':list(sources.values()),'recent_questions':[{'id':t['id'],'question':t['question']} for t in turns[:5]],'scope':'Unresolved outcomes from the most recent 100 saved responses. Later answers do not automatically close earlier questions. Independent review may still be needed.'}

    def delete(self, user, workspace):
        with self.repository.pool.connection() as conn:
            self.owned(conn,user,workspace)
            conn.execute('delete from ipshakti.research_workspaces where id=%s and user_id=%s', (workspace,user))

    def save(self, user, data):
        with self.repository.pool.connection() as conn:
            if data.workspace_id:
                self.owned(conn,user,data.workspace_id)
            row = conn.execute('''select t.answer,t.jurisdiction from ipshakti.chat_turns t join ipshakti.conversations c on c.id=t.conversation_id
                where t.id=%s and c.user_id=%s''', (data.turn_id,user)).fetchone()
            if not row or not row['answer']:
                raise HTTPException(404, 'Saved response not found.')
            answer = row['answer']
            if not snapshot_matches(answer,row['jurisdiction']):
                raise HTTPException(422, 'Source jurisdiction mismatch. Repeat the question before saving.')
            claims = answer.get('claims') or []
            if data.claim_index >= len(claims):
                raise HTTPException(422, 'This response has no matching finding.')
            claim = claims[data.claim_index]
            snapshot = {'jurisdiction':row['jurisdiction'],'claim':claim,'evidence':[s for s in answer.get('evidence',[]) if s['id'] in claim.get('evidence_ids',[])],
                        'limitations':answer.get('limitations',[]),'status':answer.get('status'),'request_id':answer.get('request_id'),
                        'language':answer.get('language','en'),'message':answer.get('message',''),'coverage':answer.get('coverage',[]),'evidence_status':answer.get('evidence_status',''),'disclaimer':answer.get('disclaimer',''),'label':'Saved response excerpt; not independent product approval.'}
            saved = conn.execute('''insert into ipshakti.research_findings(id,user_id,workspace_id,turn_id,claim_index,snapshot)
                values(%s,%s,%s,%s,%s,%s) on conflict(user_id,turn_id,claim_index) do update
                set workspace_id=coalesce(excluded.workspace_id,ipshakti.research_findings.workspace_id) returning *''',
                (uuid4(),user,data.workspace_id,data.turn_id,data.claim_index,Jsonb(snapshot))).fetchone()
            if not snapshot_matches(saved['snapshot'],row['jurisdiction']):
                raise HTTPException(422, 'This saved excerpt has inconsistent source jurisdictions.')
            return saved

    def findings(self, user):
        with self.repository.pool.connection() as conn:
            return scoped_findings(conn,user)

    def note(self, user, finding, data):
        with self.repository.pool.connection() as conn:
            row = conn.execute('''update ipshakti.research_findings f set note=%s from ipshakti.chat_turns t
                where f.id=%s and f.user_id=%s and f.turn_id=t.id returning f.*,t.jurisdiction as turn_scope''',
                (data.note,finding,user)).fetchone()
            if row and not snapshot_matches(row['snapshot'],row['turn_scope']):
                raise HTTPException(422, 'This saved excerpt has inconsistent source jurisdictions.')
            if not row:
                raise HTTPException(404, 'Finding not found.')
            return row

    def remove_finding(self, user, finding):
        with self.repository.pool.connection() as conn:
            if not conn.execute('delete from ipshakti.research_findings where id=%s and user_id=%s returning id', (finding,user)).fetchone():
                raise HTTPException(404, 'Finding not found.')

    def task(self, user, workspace, title):
        with self.repository.pool.connection() as conn:
            self.owned(conn,user,workspace)
            return conn.execute('insert into ipshakti.research_tasks(id,workspace_id,title) values(%s,%s,%s) returning *', (uuid4(),workspace,title)).fetchone()

    def update_task(self, user, workspace, task, done):
        with self.repository.pool.connection() as conn:
            self.owned(conn,user,workspace)
            row = conn.execute('update ipshakti.research_tasks set done=%s where id=%s and workspace_id=%s returning *', (done,task,workspace)).fetchone()
            if not row:
                raise HTTPException(404, 'Task not found.')
            return row

    def remove_task(self, user, workspace, task):
        with self.repository.pool.connection() as conn:
            self.owned(conn,user,workspace)
            if not conn.execute('delete from ipshakti.research_tasks where id=%s and workspace_id=%s returning id', (task,workspace)).fetchone():
                raise HTTPException(404, 'Task not found.')

    def source(self, source_id):
        # Reuse the current release/eligibility policy; never expose unapproved
        # chunks, embeddings, raw document storage or arbitrary fetched URLs.
        from .knowledge import eligibility_sql
        policy = eligibility_sql(None) if self.repository.settings.knowledge_enabled else ''
        with self.repository.pool.connection() as conn:
            return conn.execute('''select c.id,c.locator,c.content as text,s.title,s.url,s.version,s.checked_on,s.jurisdiction
                from ipshakti.chunks c join ipshakti.sources s on s.id=c.source_id
                where s.id=%(source)s and c.release=any(%(releases)s) and c.embedding_revision=%(revision)s
                and s.review_status='technical_checked' and s.active '''+policy+''' order by c.locator limit 200''',
                {'source':source_id,'releases':self.repository.releases(),'revision':self.repository.settings.embedding_revision}).fetchall()


def report_markdown(data):
    lines = [f"# {data['title']}",data['objective'],'## Product profile',json.dumps(data['profile'],ensure_ascii=False,indent=2),
             '## Saved findings','Saved excerpts reflect dated responses, not independent legal approval.']
    for finding in data['findings']:
        snapshot = finding['snapshot']
        lines += [snapshot['claim']['text'],finding['note']]
        lines += [f"- {s['title']} · {s['locator']}\n  {s['url']}" for s in snapshot['evidence']]
        lines += [f'- Limitation: {note}' for note in snapshot['limitations']]
        if snapshot.get('message'):
            lines += [snapshot['message']]
        lines += [f"- Unresolved: {issue.get('title','')}: {issue.get('note','')}" for issue in snapshot.get('coverage',[]) if issue.get('status')!='supported_points']
    lines += ['## Unresolved questions']
    lines += [f"- {issue['title']}: {issue['note']}" for issue in data['unresolved']]
    lines += ['## Action plan','User-maintained tasks; completion does not establish regulatory compliance.']
    lines += [f"- [{'x' if task['done'] else ' '}] {task['title']}" for task in data['tasks']]
    lines += ['## Supporting evidence']+[f"- {s['title']} · {s['locator']}\n  {s['url']}" for s in data['evidence']]
    lines += ['## Scope',data['scope'],'Information, not legal advice. Source coverage is limited.']
    return '\n\n'.join(lines)


def research_router(store):
    def private(response: Response):
        response.headers['Cache-Control'] = 'private, no-store'
    router = APIRouter(prefix='/api/research',dependencies=[Depends(private)])

    @router.get('/workspaces')
    def listing(user: AuthUser = Depends(require_user)):
        return {'workspaces':store.listing(user.id)}

    @router.post('/workspaces',status_code=201)
    def create(data: WorkspaceWrite,user: AuthUser = Depends(require_user)):
        return store.create(user.id,data)

    @router.get('/workspaces/{workspace}')
    def detail(workspace: UUID,user: AuthUser = Depends(require_user)):
        return store.detail(user.id,workspace)

    @router.patch('/workspaces/{workspace}')
    def update(workspace: UUID,data: WorkspaceWrite,user: AuthUser = Depends(require_user)):
        return store.update(user.id,workspace,data)

    @router.delete('/workspaces/{workspace}',status_code=204)
    def delete(workspace: UUID,user: AuthUser = Depends(require_user)):
        store.delete(user.id,workspace)

    @router.put('/workspaces/{workspace}/conversations/{conversation}',status_code=204)
    def attach(workspace: UUID,conversation: UUID,user: AuthUser = Depends(require_user)):
        store.attach(user.id,workspace,conversation)

    @router.post('/workspaces/{workspace}/tasks',status_code=201)
    def add_task(workspace: UUID,data: TaskWrite,user: AuthUser = Depends(require_user)):
        return store.task(user.id,workspace,data.title)

    @router.patch('/workspaces/{workspace}/tasks/{task}')
    def update_task(workspace: UUID,task: UUID,data: TaskUpdate,user: AuthUser = Depends(require_user)):
        return store.update_task(user.id,workspace,task,data.done)

    @router.delete('/workspaces/{workspace}/tasks/{task}',status_code=204)
    def remove_task(workspace: UUID,task: UUID,user: AuthUser = Depends(require_user)):
        store.remove_task(user.id,workspace,task)

    @router.get('/findings')
    def findings(user: AuthUser = Depends(require_user)):
        return {'findings':store.findings(user.id)}

    @router.post('/findings',status_code=201)
    def save(data: FindingWrite,user: AuthUser = Depends(require_user)):
        return store.save(user.id,data)

    @router.patch('/findings/{finding}')
    def note(finding: UUID,data: NoteWrite,user: AuthUser = Depends(require_user)):
        return store.note(user.id,finding,data)

    @router.delete('/findings/{finding}',status_code=204)
    def remove_finding(finding: UUID,user: AuthUser = Depends(require_user)):
        store.remove_finding(user.id,finding)

    @router.get('/sources/{source_id}')
    def source(source_id: str,user: AuthUser = Depends(require_user)):
        if len(source_id) > 200:
            raise HTTPException(422,'Invalid source identifier.')
        return {'passages':store.source(source_id)}

    @router.get('/workspaces/{workspace}/report')
    def report(workspace: UUID,format: Literal['markdown','html']='markdown',user: AuthUser = Depends(require_user)):
        data = store.detail(user.id,workspace)
        text = report_markdown(data)
        if format == 'html':
            body = '<!doctype html><meta charset="utf-8"><title>IPShakti research report</title><style>body{font:16px/1.7 system-ui;max-width:800px;margin:40px auto;padding:24px}pre{white-space:pre-wrap;overflow-wrap:anywhere;font:inherit}@media print{body{margin:0}}</style><pre>'+html.escape(text)+'</pre>'
            return Response(body,media_type='text/html',headers={'Cache-Control':'private, no-store','Content-Security-Policy':"default-src 'none'; style-src 'unsafe-inline'; frame-ancestors 'none'"})
        return Response(text,media_type='text/markdown',headers={'Cache-Control':'private, no-store','Content-Disposition':'attachment; filename="ipshakti-research.md"'})

    @router.get('/workspaces/{workspace}/report-data')
    def report_data(workspace: UUID,user: AuthUser = Depends(require_user)):
        return {'markdown':report_markdown(store.detail(user.id,workspace))}
    return router
