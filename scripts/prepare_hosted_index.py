"""Add a separate Gemini index for free hosting; preserve the existing BGE release.

Only public corpus excerpts are embedded. No schema/security changes, source
updates or deletion of the original release. Re-running updates only these IDs.
"""
import json
import sys
from pathlib import Path

import psycopg

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from backend.config import Settings
from backend.embeddings import HostedEmbedder, HOSTED_MODEL, HOSTED_REVISION, HOSTED_RELEASE
from backend.repository import Repository
from scripts.evaluate_retrieval import CASES


def main():
    local = Settings()
    settings = local.model_copy(update={'embedding_backend': 'gemini', 'embedding_model': HOSTED_MODEL,
                                        'embedding_revision': HOSTED_REVISION, 'corpus_release': HOSTED_RELEASE})
    corpus = json.loads((ROOT / 'data/processed/corpus.json').read_text(encoding='utf-8'))
    sources = {s['id']: s for s in corpus['sources']}
    embedder = HostedEmbedder(settings)
    chunks = []
    for chunk in corpus['chunks']:
        source = sources[chunk['source_id']]
        vector = embedder.embed([source['title'] + '\n' + chunk['locator'] + '\n' + chunk['text']], 'RETRIEVAL_DOCUMENT')[0]
        chunks.append({**chunk, 'id': chunk['id'] + '-gemini-v1', 'embedding': vector})
        print('Embedded public passage:', chunk['id'], flush=True)
    with psycopg.connect(settings.database_url, sslmode='require', connect_timeout=15) as conn:
        old_count = conn.execute('select count(*) from ipshakti.chunks where release=%s', (local.corpus_release,)).fetchone()[0]
        for source in sources.values():
            row = conn.execute('select sha256 from ipshakti.sources where id=%s', (source['id'],)).fetchone()
            if not row or row[0] != source['sha256']:
                raise ValueError('Existing source differs from the reviewed corpus; do not overwrite it.')
        for chunk in chunks:
            conn.execute('''insert into ipshakti.chunks (id,source_id,locator,content,release,embedding_revision,embedding)
                values (%s,%s,%s,%s,%s,%s,%s::extensions.vector)
                on conflict(id) do update set content=excluded.content, locator=excluded.locator,
                embedding=excluded.embedding, release=excluded.release, embedding_revision=excluded.embedding_revision''',
                (chunk['id'], chunk['source_id'], chunk['locator'], chunk['text'], HOSTED_RELEASE, HOSTED_REVISION, json.dumps(chunk['embedding'])))
        assert conn.execute('select count(*) from ipshakti.chunks where release=%s', (local.corpus_release,)).fetchone()[0] == old_count
        assert conn.execute('select count(*) from ipshakti.chunks where release=%s', (HOSTED_RELEASE,)).fetchone()[0] == len(chunks)
    repository = Repository(settings)
    results = []
    try:
        for question, jurisdiction, topic, expected in CASES:
            vector = embedder.encode([question])[0]
            ids = [e.id for e in repository.search(question, vector, jurisdiction, topic)][:3]
            passed = any(ident.startswith(expected + '-') for ident in ids)
            results.append({'question': question, 'expected': expected, 'top3': ids, 'passed': passed})
            print('PASS' if passed else 'FAIL', 'hosted retrieval:', expected, flush=True)
    finally:
        repository.close()
    report = {'release': HOSTED_RELEASE, 'revision': HOSTED_REVISION, 'passages': len(chunks),
              'preserved_original_passages': old_count, 'passed': sum(r['passed'] for r in results),
              'total': len(results), 'results': results}
    (ROOT / 'planning/hosted-retrieval-live.json').write_text(json.dumps(report, indent=2), encoding='utf-8')
    if not all(r['passed'] for r in results):
        raise SystemExit('Hosted retrieval needs review; do not activate deployment yet.')
    corpus['release'] = HOSTED_RELEASE
    (ROOT / 'deployment/corpus.json').write_text(json.dumps(corpus, indent=2, ensure_ascii=False), encoding='utf-8')
    print('Hosted index ready; original release and local .env unchanged.', flush=True)


if __name__ == '__main__':
    try:
        main()
    except Exception as exc:
        raise SystemExit(f'Hosted index preparation failed ({type(exc).__name__}); credentials and provider bodies omitted.') from None
