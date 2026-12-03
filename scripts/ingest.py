"""Load the prepared corpus atomically into the selected project's private schema."""
import json
import sys
from pathlib import Path

import psycopg

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from backend.config import Settings


def main():
    settings = Settings()
    if not settings.database_url:
        raise SystemExit('Set DATABASE_URL in .env first. Do not put credentials on the command line.')
    corpus = json.loads((ROOT / 'data' / 'processed' / 'indexed-corpus.json').read_text(encoding='utf-8'))
    if corpus['release'] != settings.corpus_release or corpus['embedding_revision'] != settings.embedding_revision:
        raise SystemExit('Corpus release or embedding revision does not match configuration.')
    # A transaction protects against partially loaded releases. Source IDs belong only to this dedicated app.
    with psycopg.connect(settings.database_url, connect_timeout=15, sslmode='require') as conn:
        for s in corpus['sources']:
            conn.execute('''insert into ipshakti.sources (id,title,url,jurisdiction,topic,version,checked_on,review_status,active,sha256)
                values (%(id)s,%(title)s,%(url)s,%(jurisdiction)s,%(topic)s,%(version)s,%(checked_on)s,%(review_status)s,%(active)s,%(sha256)s)
                on conflict(id) do update set title=excluded.title, url=excluded.url, version=excluded.version,
                checked_on=excluded.checked_on, review_status=excluded.review_status, active=excluded.active, sha256=excluded.sha256''', s)
        conn.execute('delete from ipshakti.chunks where release = %s', (corpus['release'],))
        for c in corpus['chunks']:
            conn.execute('''insert into ipshakti.chunks (id,source_id,locator,content,release,embedding_revision,embedding)
                values (%s,%s,%s,%s,%s,%s,%s::extensions.vector)''',
                         (c['id'], c['source_id'], c['locator'], c['text'], corpus['release'], corpus['embedding_revision'], json.dumps(c['embedding'])))
        count = conn.execute('select count(*) from ipshakti.chunks where release=%s', (corpus['release'],)).fetchone()[0]
        if count != len(corpus['chunks']):
            raise ValueError('Corpus row count mismatch; transaction rolled back.')
    print(f'Loaded {count} passages into Supabase. Run the live retrieval checks next.')


if __name__ == '__main__':
    main()
