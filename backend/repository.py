from .telemetry import observed
import json
import re
from threading import Lock
from contextlib import nullcontext

from psycopg.rows import dict_row
from psycopg_pool import ConnectionPool

from .config import Settings
from .models import Evidence
from .corpus_profiles import PHASE1_RELEASE
from .question_planning import REFERENCE


def requested_locator_pattern(question):
    """Only explicit statutory locators; never treat bare numbers as citations."""
    references = re.findall(r'\b(section|article|rule|regulation|guideline)\s+(\d+[a-z]*(?:\.\d+)?(?:\s*\([a-z0-9]+\))*)', question, re.I)
    patterns = []
    for kind, number in references[:6]:
        number = re.sub(r'\s+', '', number.lower())
        patterns.append(re.escape(kind.lower()) + '[[:space:]]+' + re.escape(number))
    return '^(' + '|'.join(dict.fromkeys(patterns)) + ')([[:space:]·]|$)' if patterns else 'a^'


def query_terms_sql(expanded):
    if not expanded:
        return "select replace(plainto_tsquery('english', %(q)s)::text, ' & ', ' | ')::tsquery as query"
    # Domain words appear throughout a larger corpus. Discard lexemes present in
    # more than 40% of the eligible passages when informative query terms remain.
    # PostgreSQL parses/stems the input; quote_literal safely builds lexeme queries.
    return '''with parsed as (
        select unnest(tsvector_to_array(to_tsvector('english', %(q)s))) as term
      ), frequency as (
        select term, (select count(*) from eligible where fts @@ quote_literal(term)::tsquery) as n
        from parsed
      ), informative as (
        select term from frequency where n > 0 and n <= (select count(*) * 0.4 from eligible)
          and term not in ('say','must','explain','mean','state','give')
      )
      select coalesce((select string_agg(quote_literal(term), ' | ' order by term)::tsquery from informative),
        replace(plainto_tsquery('english', %(q)s)::text, ' & ', ' | ')::tsquery) as query'''


def recipe_terms_sql(base):
    """Names get a separate lexical score; generic regulatory words do not pin recipes."""
    return '''select original.query, (select string_agg(quote_literal(term),' | ' order by term)::tsquery
      from unnest(tsvector_to_array(to_tsvector('english',%(q)s))) term
      where term !~ '^[0-9.]' and term not in
      ('recip','list','aahara','ayurveda','ayurved','categori','order','paragraph','regul','pdf','page','juli',
       'food','product','name','refer','authorit','book','prepar','ingredi','inclus','unlist','fssai',
       'what','say','must','explain','mean','state','give','permit','approv','claim','list','compar')) as recipe_query
      from ('''+base+''') original'''


def recipe_name_order(alias):
    # Only a selected reviewed recipe supplement receives this title-name score.
    # RRF still fuses keyword/semantic ranks with the same 1/(60+rank) formula.
    return f'''case when {alias}release=%(recipe_release)s and {alias}locator like 'Recipe %%'
      then coalesce(ts_rank_cd(to_tsvector('english',{alias}locator),query_terms.recipe_query),0)
      else 0 end desc,'''


def recipe_exact_order(alias):
    """Pin an explicitly named recipe, like an explicitly requested statutory section.

    Match complete catalogue names/aliases, not shared ingredients or one generic
    word such as milk. This is document identification, never product eligibility.
    """
    return f'''case when {alias}release=%(recipe_release)s and {alias}locator like 'Recipe %%'
      then exists (select 1 from regexp_split_to_table(
        regexp_replace(split_part({alias}locator,' · ',2),'[([].*$',''),'[[:space:]]*/[[:space:]]*') as names(name)
        where length(trim(name))>=4 and position(
          ' '||lower(trim(regexp_replace(name,'[^[:alnum:]]+',' ','g')))||' ' in
          ' '||lower(trim(regexp_replace(%(q)s,'[^[:alnum:]]+',' ','g')))||' ')>0)
      else false end desc,'''


def evidence_from_row(row):
    """Expose archived PDF coordinates without changing immutable index locators."""
    provenance=row.get('provenance') or {}
    start,end=provenance.get('page_start'),provenance.get('page_end')
    if start and end and 'PDF page' not in row['locator']:
        suffix=f'PDF page {start}' if start==end else f'PDF pages {start}–{end}'
        row={**row,'locator':row['locator']+' · '+suffix}
    return Evidence(**row)


def evidence_scope(repository, as_of=None, manifest=None):
    """Construct a common predicate over chunks c and sources s. Bind all runtime values."""
    settings = repository.settings
    predicate = "s.review_status='technical_checked' and s.active and c.embedding_revision=%(revision)s"
    params = dict(revision=settings.embedding_revision, legal_as_of=as_of)
    channel = getattr(settings, 'knowledge_channel', '')
    if channel:
        params.update(channel=channel, manifest=manifest, model=settings.embedding_model)
        return predicate + ''' and c.id in (
            select chunk_id from ipshakti.reviewed_ids(%(channel)s,%(revision)s,%(legal_as_of)s::date)
            join ipshakti.review_manifests m on m.digest=manifest
            where m.payload->>'model'=%(model)s and (%(manifest)s::text is null or manifest=%(manifest)s))''', params
    params['releases'] = repository.releases()
    predicate += ' and c.release=any(%(releases)s)'
    if settings.knowledge_enabled:
        from .knowledge import eligibility_sql
        predicate += eligibility_sql(as_of)
    elif as_of is not None:
        raise ValueError('Date-reviewed retrieval is not enabled.')
    return predicate, params


class Repository:
    def __init__(self, settings: Settings):
        self.settings = settings
        self._pool = None
        self._lock = Lock()

    @property
    def pool(self):
        with self._lock:
            if self._pool is None:
                if not self.settings.database_url:
                    raise RuntimeError('Database is not configured.')
                self._pool = ConnectionPool(self.settings.database_url, min_size=1, max_size=3,
                                            timeout=15, max_waiting=8, check=ConnectionPool.check_connection,
                                            kwargs={'connect_timeout': 10, 'sslmode': 'require', 'row_factory': dict_row}, open=True)
        return self._pool

    def close(self):
        if self._pool is not None:
            self._pool.close()

    def count(self) -> int:
        predicate, params = evidence_scope(self)
        with self.pool.connection() as conn:
            return conn.execute(f'''select count(*) as n from ipshakti.chunks c
                join ipshakti.sources s on s.id=c.source_id where {predicate}''', params).fetchone()['n']

    def eligible_topics(self, jurisdiction, as_of):
        predicate, params = evidence_scope(self,as_of)
        with self.pool.connection() as conn:
            rows = conn.execute(f'''select distinct s.topic from ipshakti.chunks c
                join ipshakti.sources s on s.id=c.source_id
                where {predicate} and s.jurisdiction=%(jurisdiction)s''',
                dict(params,jurisdiction=jurisdiction)).fetchall()
        return {row['topic'] for row in rows}

    def source_inventory(self):
        predicate, params = evidence_scope(self)
        # Snapshot mode retains indexed counts for disabled rows. Reviewed mode only reports its own selection.
        inventory = predicate if self.settings.knowledge_channel else 'c.release=any(%(releases)s) and c.embedding_revision=%(revision)s'
        with self.pool.connection() as conn:
            return conn.execute(f'''select s.id,s.title,s.url,s.topic,s.version,s.checked_on::text as source_checked_on,
                count(*) as indexed_passages, count(*) filter (where {predicate}) as eligible_passages,
                count(distinct s.id) as source_records
                from ipshakti.chunks c join ipshakti.sources s on s.id=c.source_id
                where {inventory} group by s.id order by s.topic,s.id''', params).fetchall()

    def releases(self):
        return [self.settings.corpus_release]+([self.settings.knowledge_extra_release]
            if self.settings.knowledge_enabled and self.settings.knowledge_extra_release else [])

    def evidence_still_eligible(self,ids,legal_as_of=None,*,connection=None,manifest=None):
        if not self.settings.knowledge_enabled:
            return True
        predicate, params = evidence_scope(self,legal_as_of,manifest)
        with (nullcontext(connection) if connection is not None else self.pool.connection()) as conn:
            rows = conn.execute(f'''select c.id from ipshakti.chunks c join ipshakti.sources s on s.id=c.source_id
                where c.id=any(%(ids)s) and {predicate}''',dict(params,ids=list(ids))).fetchall()
        return bool(ids) and {r['id'] for r in rows}==set(ids)

    def reviewed_clauses(self, as_of, route):
        if not self.settings.knowledge_channel:
            return []
        predicate, params = evidence_scope(self,as_of)
        with self.pool.connection() as conn:
            return conn.execute(f'''select c.id,s.title,c.locator,c.content as text,s.url,s.jurisdiction,
                s.version,s.checked_on::text,s.review_status,rule,
                jsonb_build_object('manifest',m.digest,'version_id',v.id,'snapshot_id',v.snapshot_id,
                  'page_start',v.page_start,'page_end',v.page_end,'effective_from',v.effective_from,
                  'effective_until',v.effective_until,'authority_role',member->>'authority_role') as provenance
                from ipshakti.review_channels h join ipshakti.review_manifests m on m.digest=h.digest
                cross join lateral jsonb_array_elements(m.payload->'members') member
                cross join lateral jsonb_array_elements(member->'clauses') rule
                join ipshakti.knowledge_versions v on v.id=member->>'id'
                join ipshakti.chunks c on c.id=v.chunk_id join ipshakti.sources s on s.id=c.source_id
                where h.name=%(channel)s and s.jurisdiction='India' and rule->>'route'=%(route)s
                and {predicate} order by v.id,rule::text''',dict(params,route=route)).fetchall()

    def proof_corpus(self):
        predicate, params = evidence_scope(self)
        with self.pool.connection() as conn:
            return conn.execute(f'''select c.id,s.title,c.locator,c.content as text,s.url,s.jurisdiction,
                s.version,s.checked_on::text,s.review_status,s.topic,c.embedding::text as vector
                from ipshakti.chunks c join ipshakti.sources s on s.id=c.source_id
                where {predicate} and c.embedding is not null order by c.id''', params).fetchall()

    def search_parts(self, as_of):
        predicate, params = evidence_scope(self, as_of)
        manifest = ('(select digest from ipshakti.review_channels where name=%(channel)s)'
                    if self.settings.knowledge_channel else 'null::text')
        provenance = f''' ,(select jsonb_build_object('manifest',{manifest},'snapshot_id',kv.snapshot_id,'version_id',kv.id,
              'effective_from',kv.effective_from,'effective_until',kv.effective_until,'dates_verified',kv.dates_verified,
              'page_start',kv.page_start,'page_end',kv.page_end,
              'tables',coalesce((select jsonb_agg(jsonb_build_object('artifact_id',kt.id,'review_state',kt.state,'reviewed_at',kt.reviewed_at,'artifact',kt.payload)) from ipshakti.knowledge_tables kt
                where kt.version_id=kv.id and kt.state='legal_reviewed'),'[]'::jsonb))
              from ipshakti.knowledge_versions kv where kv.chunk_id=e.id) as provenance ''' if self.settings.knowledge_enabled else ''
        eligible = f'''with eligible as materialized (
          select c.*, s.title, s.url, s.version, s.checked_on, s.jurisdiction, s.review_status
          from ipshakti.chunks c join ipshakti.sources s on s.id = c.source_id
          where {predicate} and s.jurisdiction = %(jurisdiction)s and s.topic = %(topic)s
        )'''
        return eligible, provenance, params

    @observed('retrieval')
    def search(self, question: str, vector: list[float] | None, jurisdiction: str, topic: str, legal_as_of=None) -> list[Evidence]:
        if vector is None or REFERENCE.fullmatch(question):
            return self.search_lexical(question, jurisdiction, topic, legal_as_of)
        # Both candidate searches share the same permission/version/jurisdiction boundary.
        eligible, provenance, params = self.search_parts(legal_as_of)
        sql = f'''{eligible}, query_terms as (QUERY_TERMS), keywords as (
          select id, row_number() over(order by RECIPE_NAME_ORDERts_rank_cd(fts, query_terms.query, 2) desc, id) as rank
          from eligible cross join query_terms where fts @@ query_terms.query order by rank, id limit 30
        ), semantic as (
          select id, row_number() over(order by embedding OPERATOR(extensions.<=>) %(v)s::extensions.vector, id) as rank
          from eligible where 1 - (embedding OPERATOR(extensions.<=>) %(v)s::extensions.vector) >= 0.35
          order by embedding OPERATOR(extensions.<=>) %(v)s::extensions.vector, id limit 30
        ), fused as (
          select coalesce(k.id, d.id) as id,
            coalesce(1.0/(60+k.rank),0) + coalesce(1.0/(60+d.rank),0) as score
          from keywords k full outer join semantic d on k.id=d.id
        )
        select e.id, e.title, e.locator, e.content as text, e.url, e.jurisdiction,
          e.version, e.checked_on::text, e.review_status, coalesce(f.score,0) as score {provenance}
        from eligible e left join fused f on e.id=f.id
        where f.id is not null or e.locator ~* %(pinpoints)s
        order by (e.locator ~* %(pinpoints)s) desc, RECIPE_EXACT_ORDERf.score desc nulls last, e.id limit 6
        '''
        recipe_catalog=self.settings.knowledge_enabled and self.settings.knowledge_extra_release.startswith('knowledge-aahara-')
        terms=query_terms_sql(self.settings.corpus_release == PHASE1_RELEASE)
        sql = sql.replace('QUERY_TERMS', recipe_terms_sql(terms) if recipe_catalog else terms)
        sql = sql.replace('RECIPE_NAME_ORDER',recipe_name_order('') if recipe_catalog else '')
        sql = sql.replace('RECIPE_EXACT_ORDER',recipe_exact_order('e.') if recipe_catalog else '')
        with self.pool.connection() as conn:
            rows = conn.execute(sql, {**params, 'q': question, 'v': json.dumps(vector), 'jurisdiction': jurisdiction,
                                     'topic': topic,
                                     'pinpoints':requested_locator_pattern(question),'recipe_release':self.settings.knowledge_extra_release}).fetchall()
        return [evidence_from_row(r) for r in rows]

    @observed('lexical_retrieval')
    def search_lexical(self, question: str, jurisdiction: str, topic: str, legal_as_of=None) -> list[Evidence]:
        eligible, provenance, params = self.search_parts(legal_as_of)
        sql = f'''{eligible}, query_terms as (QUERY_TERMS)
        select e.id,e.title,e.locator,e.content as text,e.url,e.jurisdiction,
          e.version,e.checked_on::text,e.review_status,ts_rank_cd(e.fts,query_terms.query,2) as score {provenance}
        from eligible e cross join query_terms where (not %(exact)s and e.fts @@ query_terms.query) or e.locator ~* %(pinpoints)s
        order by (e.locator ~* %(pinpoints)s) desc,RECIPE_EXACT_ORDERRECIPE_NAME_ORDERscore desc,e.id limit 6
        '''
        recipe_catalog=self.settings.knowledge_enabled and self.settings.knowledge_extra_release.startswith('knowledge-aahara-')
        terms=query_terms_sql(self.settings.corpus_release == PHASE1_RELEASE)
        sql = sql.replace('QUERY_TERMS',recipe_terms_sql(terms) if recipe_catalog else terms)
        sql = sql.replace('RECIPE_NAME_ORDER',recipe_name_order('e.') if recipe_catalog else '')
        sql = sql.replace('RECIPE_EXACT_ORDER',recipe_exact_order('e.') if recipe_catalog else '')
        with self.pool.connection() as conn:
            rows = conn.execute(sql, {**params, 'q': question, 'jurisdiction': jurisdiction, 'topic': topic,
                                      'exact':bool(REFERENCE.fullmatch(question)),
                                      'pinpoints':requested_locator_pattern(question),'recipe_release':self.settings.knowledge_extra_release}).fetchall()
        return [evidence_from_row(r) for r in rows]
