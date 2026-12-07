"""Resume Cloudflare embedding and insert an isolated, immutable Supabase release.

Run --embed, then --load. Neither command selects this release for any app.
Provider/quota failures stop safely; completed embeddings remain cached.
"""
import argparse
import hashlib
import json
import math
import sys
from pathlib import Path

import psycopg

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from backend.config import Settings
from backend.corpus_profiles import PHASE1_RELEASE
from backend.embeddings import CloudflareEmbedder, CF_MODEL, CF_REVISION, CF_RELEASE

OUT = ROOT / 'data/processed/phase1'
CACHE = OUT / 'embedding-cache'


def valid_vector(vector):
    return (isinstance(vector, list) and len(vector) == 1024
            and all(type(v) in (int, float) and math.isfinite(v) for v in vector)
            and abs(sum(v * v for v in vector) - 1) < .0001)


def fingerprint(corpus):
    return hashlib.sha256(json.dumps(corpus, sort_keys=True, ensure_ascii=False).encode()).hexdigest()


def embed(corpus):
    settings = Settings().model_copy(update={'embedding_backend': 'cloudflare', 'embedding_model': CF_MODEL,
                                             'embedding_revision': CF_REVISION, 'corpus_release': CF_RELEASE})
    embedder = CloudflareEmbedder(settings)
    CACHE.mkdir(parents=True, exist_ok=True)
    sources = {s['id']: s for s in corpus['sources']}
    missing, vectors = [], {}
    for chunk in corpus['chunks']:
        source = sources[chunk['source_id']]
        text = source['title'] + '\n' + chunk['locator'] + '\n' + chunk['text']
        key = hashlib.sha256((CF_MODEL + '\n' + CF_REVISION + '\n' + text).encode()).hexdigest()
        path = CACHE / (key + '.json')
        if path.exists():
            vector = json.loads(path.read_text())
            if not valid_vector(vector):
                raise ValueError('Corrupt cached vector; remove only the affected cache file')
            vectors[chunk['id']] = vector
        else:
            missing.append((chunk['id'], text, path))
    print(f'Cached: {len(vectors)}; remaining: {len(missing)} public passages.', flush=True)
    for start in range(0, len(missing), 4):
        batch = missing[start:start + 4]
        result = embedder.encode([row[1] for row in batch])
        for (ident, _, path), vector in zip(batch, result, strict=True):
            if not valid_vector(vector):
                raise ValueError('Cloudflare profile validation failed')
            path.write_text(json.dumps(vector), encoding='utf-8')
            vectors[ident] = vector
        print(f'Cloudflare embedded {min(start + 4, len(missing))}/{len(missing)} new passages.', flush=True)
    payload = {**corpus, 'input_sha256': fingerprint(corpus),
               'chunks': [{**c, 'embedding': vectors[c['id']]} for c in corpus['chunks']]}
    (OUT / 'indexed-corpus.json').write_text(json.dumps(payload, ensure_ascii=False), encoding='utf-8')
    print('Embedding complete. Supabase and runtime selection unchanged.', flush=True)


def load(corpus):
    indexed = json.loads((OUT / 'indexed-corpus.json').read_text(encoding='utf-8'))
    if indexed['input_sha256'] != fingerprint(corpus):
        raise ValueError('Screened corpus changed after embedding; run --embed again')
    settings = Settings()
    with psycopg.connect(settings.database_url, connect_timeout=15, sslmode='require') as conn:
        before = conn.execute('select id,md5(content || embedding::text),release from ipshakti.chunks where release<>%s order by id', (PHASE1_RELEASE,)).fetchall()
        size = conn.execute('select pg_database_size(current_database())').fetchone()[0]
        estimate = sum(len(c['text'].encode()) + 4104 for c in indexed['chunks']) * 3
        if size + estimate > 450_000_000:
            raise ValueError('Conservative free-tier storage margin exceeded; no rows changed')
        for source in indexed['sources']:
            row = conn.execute('select sha256,title,url,version from ipshakti.sources where id=%s', (source['id'],)).fetchone()
            expected = tuple(source[k] for k in ('sha256', 'title', 'url', 'version'))
            if row:
                if row != expected:
                    raise ValueError('Existing source is immutable; prepare a new source ID')
                continue
            conn.execute('''insert into ipshakti.sources (id,title,url,jurisdiction,topic,version,checked_on,review_status,active,sha256)
                values (%(id)s,%(title)s,%(url)s,%(jurisdiction)s,%(topic)s,%(version)s,%(checked_on)s,%(review_status)s,%(active)s,%(sha256)s)''', source)
        for chunk in indexed['chunks']:
            if not valid_vector(chunk['embedding']):
                raise ValueError('Invalid indexed vector')
            old = conn.execute('select content,source_id,locator,release,embedding_revision,embedding::text from ipshakti.chunks where id=%s', (chunk['id'],)).fetchone()
            if old:
                if old[:5] != (chunk['text'], chunk['source_id'], chunk['locator'], PHASE1_RELEASE, CF_REVISION):
                    raise ValueError('Existing release differs; use a new release, never overwrite')
                if any(abs(a - b) > 1e-7 for a, b in zip(json.loads(old[5]), chunk['embedding'], strict=True)):
                    raise ValueError('Existing embedding differs; use a new release')
                continue
            conn.execute('''insert into ipshakti.chunks (id,source_id,locator,content,release,embedding_revision,embedding)
                values (%s,%s,%s,%s,%s,%s,%s::extensions.vector)''',
                         (chunk['id'], chunk['source_id'], chunk['locator'], chunk['text'], PHASE1_RELEASE, CF_REVISION, json.dumps(chunk['embedding'])))
        count = conn.execute('select count(*) from ipshakti.chunks where release=%s and embedding_revision=%s', (PHASE1_RELEASE, CF_REVISION)).fetchone()[0]
        after = conn.execute('select id,md5(content || embedding::text),release from ipshakti.chunks where release<>%s order by id', (PHASE1_RELEASE,)).fetchall()
        if before != after or count != len(indexed['chunks']):
            raise ValueError('Release preservation/count failed; transaction rolls back')
        dims = conn.execute('select min(extensions.vector_dims(embedding)),max(extensions.vector_dims(embedding)) from ipshakti.chunks where release=%s', (PHASE1_RELEASE,)).fetchone()
    report = {'release': PHASE1_RELEASE, 'passages': count, 'dimensions': list(dims),
              'existing_passages_preserved': len(before), 'screened_input_sha256': fingerprint(corpus),
              'status': 'loaded_not_selected', 'database_bytes_before': size}
    (ROOT / 'planning/phase1-index-report.json').write_text(json.dumps(report, indent=2), encoding='utf-8')
    (ROOT / 'deployment/phase1-corpus.json').write_text(json.dumps(corpus, ensure_ascii=False, indent=2), encoding='utf-8')
    print(f'Supabase loaded {count} candidate-release passages. Preserved {len(before)} existing passages. No runtime activation.', flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--embed', action='store_true')
    parser.add_argument('--load', action='store_true')
    args = parser.parse_args()
    try:
        corpus = json.loads((OUT / 'screened-corpus.json').read_text(encoding='utf-8'))
        if (corpus['release'], corpus['embedding_model'], corpus['embedding_revision']) != (PHASE1_RELEASE, CF_MODEL, CF_REVISION):
            raise ValueError('Unexpected release/profile')
        if args.embed:
            embed(corpus)
        if args.load:
            load(corpus)
        if not (args.embed or args.load):
            parser.error('Select --embed and/or --load')
    except Exception as exc:
        # Provider bodies/DSNs may contain credentials; print only failure class.
        raise SystemExit(f'Phase 1 index stopped safely ({type(exc).__name__}). Cached embeddings preserved; runtime unchanged.') from None
