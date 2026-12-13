"""Build reviewed packages from already indexed, independently approved provision versions."""
from datetime import date
import json
from typing import Literal
from uuid import UUID

from psycopg.types.json import Jsonb
from pydantic import BaseModel, ConfigDict, Field

from .knowledge import KnowledgeStore, role_ids
from .knowledge_models import digest, official_url


class ReviewedClause(BaseModel):
    """Routing conditions for an exact excerpt, never a grant or clearance."""
    model_config = ConfigDict(extra='forbid')
    route: str
    domain: Literal['product','ip','abs','marketing']
    when: dict[str,str] = Field(min_length=1, max_length=20)
    offset: int = Field(ge=0)
    quote: str = Field(min_length=15,max_length=1200)

    def validate_source(self, row):
        from .assessment import ROUTES
        from .intake import OPTIONS
        if (self.route not in ROUTES or self.route=='unresolved' or row['jurisdiction']!='India'
                or not self.quote.strip() or not row['original_text'].startswith(self.quote,self.offset)
                or any(v not in OPTIONS.get(k,()) for k,v in self.when.items())):
            raise ValueError('Invalid assessment condition, scope or source span.')


class Attestation(BaseModel):
    model_config = ConfigDict(extra='forbid', str_strip_whitespace=True)
    id: str
    preparer: UUID
    rights_reference: str = Field(min_length=12,max_length=500)
    decision_reference: str = Field(min_length=12,max_length=500)
    authority_role: Literal['binding','guidance','judgment','standard','record','treaty']
    cadence_days: Literal[1,7]
    dependencies: list[str]
    references_complete: Literal[True]
    tables_verified: Literal[True]
    clauses: list[ReviewedClause] = Field(default_factory=list,max_length=20)


class Relation(BaseModel):
    model_config = ConfigDict(extra='forbid')
    source: str
    target: str
    kind: Literal['defines','amends','repeals','implements','excepts','cites','requires_form',
                  'applies_to','supersedes','corrects']
    evidence: str = Field(min_length=5,max_length=1600)
    start_offset: int = Field(ge=0)
    end_offset: int = Field(gt=0)
    effective_from: date
    effective_until: date | None = None
    mandatory: bool


def canonical(payload):
    result = dict(payload)
    for key in ('members','links'):
        result[key] = sorted(payload[key],key=lambda item:json.dumps(item,sort_keys=True))
    return result


def manifest_id(payload):
    return digest(json.dumps(canonical(payload),sort_keys=True,separators=(',',':')))


def check_unit(row):
    if not row.get('body') or not row.get('reviewed_by') or not row.get('dates_verified'):
        raise ValueError('An archived original and independent dated review are required.')
    official_url(row['official_url'])
    if (digest(bytes(row['body'])) != row['body_sha256'] or digest(row['original_text']) != row['text_sha256']
            or not row['locator'].strip() or not row['authority'].strip()):
        raise ValueError('Original, provision or authority mismatch.')


def validate_graph(rows, attestations, links):
    last = {}
    for row in sorted(rows.values(),key=lambda r:r['effective_from']):
        key = (row['instrument'],' '.join(row['locator'].casefold().split()),row['language'])
        if key in last and last[key] > row['effective_from']:
            raise ValueError('Overlapping legal versions.')
        last[key] = row['effective_until'] or date.max
    resolved = {key:set() for key in rows}
    for edge in links:
        a,b = rows.get(edge.source), rows.get(edge.target)
        if not a or not b or edge.source == edge.target or a['jurisdiction'] != b['jurisdiction']:
            raise ValueError('Unresolved or cross-layer edge.')
        if (edge.end_offset > len(a['original_text']) or
                a['original_text'][edge.start_offset:edge.end_offset] != edge.evidence):
            raise ValueError('The cited span must match the original exactly.')
        end = edge.effective_until or date.max
        if not a['effective_from'] <= edge.effective_from < end <= (a['effective_until'] or date.max):
            raise ValueError('Relation outside its source interval.')
        if edge.kind in ('supersedes','repeals','corrects','amends'):
            if edge.mandatory or b['effective_from'] > edge.effective_from:
                raise ValueError('Lineage edges cannot supply current authority.')
        elif b['effective_from'] > edge.effective_from or (b['effective_until'] or date.max) < end:
            raise ValueError('Relation outside its target interval.')
        elif edge.mandatory:
            if (edge.effective_from != a['effective_from'] or end != (a['effective_until'] or date.max)
                    or b['effective_from'] > edge.effective_from or (b['effective_until'] or date.max) < end):
                raise ValueError('A required dependency must cover the entire interval.')
            resolved[edge.source].add(edge.target)
    if any(resolved[item.id] != set(item.dependencies) for item in attestations):
        raise ValueError('Mandatory dependency mismatch.')


def authorize(settings, actor):
    if not settings.knowledge_enabled or actor not in role_ids(settings.knowledge_legal_reviewer_user_ids):
        raise PermissionError('Authorized reviewer required.')


def seal(conn, settings, actor, attestations, links):
    """The second reviewer seals a content-addressed set. Selection is always separate."""
    authorize(settings,actor)
    ids = [item.id for item in attestations]
    if not ids or len(ids) != len(set(ids)):
        raise ValueError('Provide unique approved version IDs.')
    members, rows = [], {}
    for item in sorted(attestations,key=lambda x:x.id):
        row = conn.execute('''select u.*, k.body from ipshakti.review_units u
            join ipshakti.knowledge_snapshots k on k.id=u.snapshot_id where u.id=%s''',(item.id,)).fetchone()
        if not row or row['embedding_revision'] != settings.embedding_revision:
            raise ValueError('Missing eligible indexed version.')
        check_unit(row)
        for clause in item.clauses:
            clause.validate_source(row)
        authorize(settings,row['reviewed_by'])
        if len({actor,item.preparer,row['reviewed_by']}) != 3:
            raise ValueError('Preparation and both reviews must be independent.')
        row['references'] = conn.execute('''select target_provision,reviewed
            from ipshakti.knowledge_links where from_version=%s''',(item.id,)).fetchall()
        rows[item.id] = row
        members.append({**item.model_dump(mode='json'), 'dependencies':sorted(set(item.dependencies)),
            **{key:str(row[key]) for key in ('instrument','authority','language','document_type','jurisdiction',
                'topic','locator','release','snapshot_id','body_sha256','text_sha256','fingerprint','reviewed_by')},
            'effective_from':row['effective_from'].isoformat(),
            'effective_until':row['effective_until'].isoformat() if row['effective_until'] else None})
        del row['body']
    validate_graph(rows,attestations,links)
    for ident,row in rows.items():
        linked = {rows[edge.target]['provision_id'] for edge in links if edge.source==ident}
        if any(not ref['reviewed'] or ref['target_provision'] not in linked for ref in row['references']):
            raise ValueError('Unresolved registry reference.')
    payload = canonical(dict(revision=settings.embedding_revision, model=settings.embedding_model,
        approver=str(actor),members=members,links=[e.model_dump(mode='json') for e in links]))
    key = manifest_id(payload)
    inserted = conn.execute('''insert into ipshakti.review_manifests(digest,payload,sealed_by)
        values(%s,%s,%s) on conflict do nothing returning digest''',(key,Jsonb(payload),actor)).fetchone()
    if inserted:
        KnowledgeStore.event(conn,'manifest',key,'sealed',actor,{'count':len(ids)})
    return key


def select_manifest(conn, settings, actor, key, expected):
    """Compare-and-swap protects concurrent operators. Any failing probe rolls back selection."""
    authorize(settings,actor)
    channel = settings.knowledge_channel
    if not channel:
        raise ValueError('An explicit reviewed channel is required.')
    with conn.transaction():
        conn.execute("select pg_advisory_xact_lock(hashtext(%s))",('review:'+channel,))
        current = conn.execute('select digest from ipshakti.review_channels where name=%s',(channel,)).fetchone()
        if (current and current['digest']) != expected:
            raise ValueError('Channel changed. Reload before selecting.')
        manifest = conn.execute('select payload from ipshakti.review_manifests where digest=%s',(key,)).fetchone()
        if (not manifest or manifest_id(manifest['payload']) != key
                or manifest['payload']['model'] != settings.embedding_model):
            raise ValueError('Unverified manifest or model.')
        conn.execute('''insert into ipshakti.review_channels(name,digest,changed_by) values(%s,%s,%s)
            on conflict(name) do update set digest=excluded.digest, changed_by=excluded.changed_by,
            changed_at=clock_timestamp()''',(channel,key,actor))
        if not conn.execute('select 1 from ipshakti.reviewed_ids(%s,%s,null) limit 1',
                            (channel,settings.embedding_revision)).fetchone():
            raise ValueError('No current evidence, stale observation or invalid package.')
        KnowledgeStore.event(conn,'channel',channel,'selected',actor,{'previous':expected,'digest':key})
    return key
