import json
from threading import Lock

from psycopg.rows import dict_row
from psycopg_pool import ConnectionPool

from .config import Settings
from .models import Evidence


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
                self._pool = ConnectionPool(self.settings.database_url, min_size=0, max_size=3,
                                            timeout=10, kwargs={'connect_timeout': 10, 'sslmode': 'require', 'row_factory': dict_row}, open=True)
        return self._pool

    def close(self):
        if self._pool is not None:
            self._pool.close()

    def count(self) -> int:
        with self.pool.connection() as conn:
            return conn.execute('select count(*) as n from ipshakti.chunks where release = %s and embedding_revision = %s',
                                (self.settings.corpus_release, self.settings.embedding_revision)).fetchone()['n']

    def search(self, question: str, vector: list[float] | None, jurisdiction: str, topic: str) -> list[Evidence]:
        if vector is None:
            return self.search_lexical(question, jurisdiction, topic)
        # Both candidate searches share the same permission/version/jurisdiction boundary.
        sql = '''
        with query_terms as (
          -- Conversational questions contain words absent from the law. OR the escaped,
          -- PostgreSQL-parsed lexemes; never concatenate raw user text into SQL/tsquery.
          select replace(plainto_tsquery('english', %(q)s)::text, ' & ', ' | ')::tsquery as query
        ), eligible as materialized (
          select c.*, s.title, s.url, s.version, s.checked_on, s.jurisdiction, s.review_status
          from ipshakti.chunks c join ipshakti.sources s on s.id = c.source_id
          where c.release = %(release)s and c.embedding_revision = %(revision)s
            and s.jurisdiction = %(jurisdiction)s and s.topic = %(topic)s
            and s.review_status = 'technical_checked' and s.active
        ), keywords as (
          select id, row_number() over(order by ts_rank_cd(fts, query_terms.query, 2) desc, id) as rank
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
          e.version, e.checked_on::text, e.review_status, f.score
        from fused f join eligible e on e.id=f.id order by f.score desc, e.id limit 6
        '''
        with self.pool.connection() as conn:
            rows = conn.execute(sql, {'q': question, 'v': json.dumps(vector), 'jurisdiction': jurisdiction,
                                     'topic': topic, 'release': self.settings.corpus_release,
                                     'revision': self.settings.embedding_revision}).fetchall()
        return [Evidence(**r) for r in rows]

    def search_lexical(self, question: str, jurisdiction: str, topic: str) -> list[Evidence]:
        sql = '''
        with terms as (
          select replace(plainto_tsquery('english', %(q)s)::text, ' & ', ' | ')::tsquery as query
        )
        select c.id, s.title, c.locator, c.content as text, s.url, s.jurisdiction,
          s.version, s.checked_on::text, s.review_status,
          ts_rank_cd(c.fts, terms.query, 2) as score
        from ipshakti.chunks c join ipshakti.sources s on s.id = c.source_id cross join terms
        where c.release = %(release)s and c.embedding_revision = %(revision)s
          and s.jurisdiction = %(jurisdiction)s and s.topic = %(topic)s
          and s.review_status = 'technical_checked' and s.active
          and c.fts @@ terms.query
        order by score desc, c.id limit 6
        '''
        with self.pool.connection() as conn:
            rows = conn.execute(sql, {'q': question, 'jurisdiction': jurisdiction, 'topic': topic,
                                      'release': self.settings.corpus_release,
                                      'revision': self.settings.embedding_revision}).fetchall()
        return [Evidence(**r) for r in rows]
