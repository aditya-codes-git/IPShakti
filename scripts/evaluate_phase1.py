"""Live candidate-release checks. Does not change local or Render selection."""
import argparse
import hashlib
import json
import sys
from datetime import datetime, timezone
from pathlib import Path
from unittest.mock import Mock

import httpx
import psycopg

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from backend.config import Settings
from backend.corpus_profiles import PHASE1_RELEASE
from backend.embeddings import CloudflareEmbedder, CF_MODEL, CF_REVISION
from backend.repository import Repository
from backend.generation import Generator
from backend.service import ChatService
from backend.models import ChatRequest, GeneratedAnswer, GeneratedClaim
from scripts.evaluate_retrieval import CASES as OLD_CASES

CASES = [
    ('Who is entitled to apply for a patent?', 'India', 'patent', '-6-'),
    ('What must a complete patent specification disclose?', 'India', 'patent', '-10-'),
    ('What is an inventive step under the Patents Act?', 'India', 'patent', '-2-'),
    ('What rights does a patent give its owner?', 'India', 'patent', '-48-'),
    ('What should Ayurveda Aahara labels say about dietary use?', 'India', 'food', '-13-'),
    ('Can Ayurveda Aahara labels claim to cure human disease?', 'India', 'food', '-8-'),
    ('What does the Ayurveda Aahara regulation say about adding vitamins and natural vitamins?', 'India', 'food', '-3-'),
    ('Which packaging regulations does Ayurveda Aahara refer to?', 'India', 'food', '-6-'),
    ('Who maintains records and issues certificates of origin for cultivated medicinal plants?', 'India', 'biodiversity', 'amendment-rules-2025-screened-v1-19-'),
    ('What procedure does Rule 16 set out before grant of intellectual property rights?', 'India', 'biodiversity', 'nba-rules-2024-screened-v1-16-'),
    ('How does an applicant report compliance with ABS approval conditions?', 'India', 'biodiversity', 'abs-regulations-2025-screened-v1-14-'),
    ('Who may file an international application under PCT Article 9?', 'International', 'pct', '-9-'),
    ('What must the description disclose under PCT Article 5?', 'International', 'pct', '-5-'),
    ('How must claims define the protection sought under PCT Article 6?', 'International', 'pct', '-6-'),
]


def main(answers=False):
    settings = Settings().model_copy(update={'embedding_backend': 'cloudflare', 'embedding_model': CF_MODEL,
                                             'embedding_revision': CF_REVISION, 'corpus_release': PHASE1_RELEASE})
    embedder = CloudflareEmbedder(settings)
    repository = Repository(settings)
    cache = ROOT / 'data/processed/phase1/query-cache'
    cache.mkdir(exist_ok=True)
    class CachedEmbedder:
        def encode(self, texts):
            result = []
            for text in texts:
                path = cache / (hashlib.sha256((CF_REVISION + text).encode()).hexdigest() + '.json')
                if path.exists():
                    vector = json.loads(path.read_text())
                else:
                    vector = embedder.encode([text])[0]
                    path.write_text(json.dumps(vector), encoding='utf-8')
                result.append(vector)
            return result
    query_embedder = CachedEmbedder()
    results = []
    try:
        for question, jurisdiction, topic, expected in [*OLD_CASES, *CASES]:
            vector = query_embedder.encode([question])[0]
            hybrid = repository.search(question, vector, jurisdiction, topic)
            lexical = repository.search(question, None, jurisdiction, topic)
            ids = [e.id for e in hybrid]
            passed = any(expected in ident for ident in ids[:3])
            results.append({'question': question, 'expected': expected, 'top6': ids,
                            'top3_passed': passed, 'lexical_top6': [e.id for e in lexical]})
            print('PASS' if passed else 'FAIL', topic, expected, flush=True)
        # Test real Cloudflare transport separately from cached development queries.
        fresh = embedder.encode(['An Ayurveda food label must say ONLY FOR DIETARY USE.'])[0]
        fresh_results = repository.search('Ayurveda food dietary use label', fresh, 'India', 'food')
        # Exercise Cloudflare quota failure through the real service and real database.
        failed_embedder = Mock()
        request = httpx.Request('POST', 'https://api.cloudflare.com')
        failed_embedder.encode.side_effect = httpx.HTTPStatusError('quota', request=request, response=httpx.Response(429, request=request))
        generator = Mock()
        def generate(question, facts, jurisdiction, evidence):
            e = evidence[0]
            return GeneratedAnswer(claims=[GeneratedClaim(text='The retrieved source supplies this passage.', evidence_ids=[e.id], supporting_quote=e.text[:200])])
        generator.generate.side_effect = generate
        generator.check_support.return_value = True
        fallback = ChatService(settings, repository, failed_embedder, generator).chat(ChatRequest(question='Explain Ayurveda Aahara dietary labelling requirements'))
        with psycopg.connect(settings.database_url, connect_timeout=15, sslmode='require') as conn:
            rows = conn.execute('select release,count(*),min(extensions.vector_dims(embedding)),max(extensions.vector_dims(embedding)) from ipshakti.chunks group by release order by release').fetchall()
            norms = conn.execute('select min(extensions.vector_norm(embedding)),max(extensions.vector_norm(embedding)) from ipshakti.chunks where release=%s', (PHASE1_RELEASE,)).fetchone()
            db_size = conn.execute('select pg_database_size(current_database())').fetchone()[0]
            # Independent recomputation of both candidate ranks and fusion ordering.
            question = CASES[4][0]
            vector = query_embedder.encode([question])[0]
            eligible = '''from ipshakti.chunks c join ipshakti.sources s on s.id=c.source_id where c.release=%s and c.embedding_revision=%s and s.topic='food' and s.jurisdiction='India' and s.active and s.review_status='technical_checked' '''
            # Independently determine informative lexemes in Python from stored term sets.
            terms = conn.execute("select tsvector_to_array(to_tsvector('english',%s))", (question,)).fetchone()[0]
            stored_terms = conn.execute('select tsvector_to_array(c.fts) ' + eligible, (PHASE1_RELEASE, CF_REVISION)).fetchall()
            informative = [term for term in terms if term not in ('say','must','explain','mean','state','give')
                           and 0 < sum(term in row[0] for row in stored_terms) <= len(stored_terms) * .4]
            query = conn.execute("select string_agg(quote_literal(x),' | ' order by x)::tsquery from unnest(%s::text[]) x", (informative or terms,)).fetchone()[0]
            keyword = conn.execute('select c.id ' + eligible + 'and c.fts @@ %s::tsquery order by ts_rank_cd(c.fts,%s::tsquery,2) desc,c.id limit 30', (PHASE1_RELEASE, CF_REVISION, query, query)).fetchall()
            semantic = conn.execute('select c.id ' + eligible + '''and 1-(c.embedding OPERATOR(extensions.<=>) %s::extensions.vector)>=0.35 order by c.embedding OPERATOR(extensions.<=>) %s::extensions.vector,c.id limit 30''', (PHASE1_RELEASE, CF_REVISION, json.dumps(vector), json.dumps(vector))).fetchall()
            scores = {}
            for candidates in (keyword, semantic):
                for rank, (ident,) in enumerate(candidates, 1):
                    scores[ident] = scores.get(ident, 0) + 1 / (60 + rank)
            expected_ids = sorted(scores, key=lambda ident: (-scores[ident], ident))[:6]
            actual_ids = [e.id for e in repository.search(question, vector, 'India', 'food')]
            rrf_passed = expected_ids == actual_ids
            corpus = json.loads((ROOT / 'deployment/phase1-corpus.json').read_text(encoding='utf-8'))
            sources = {s['id']: s for s in corpus['sources']}
            samples = [next(c for c in corpus['chunks'] if marker in c['id']) for marker in (
                'screened-v1-6-1', '5f5de99bea8321a5f45a-screened-v1-13-1', 'amendment-rules-2025-screened-v1-19-1')]
            fresh_vectors = embedder.encode([sources[c['source_id']]['title'] + '\n' + c['locator'] + '\n' + c['text'] for c in samples])
            similarities = []
            for chunk, fresh_vector in zip(samples, fresh_vectors, strict=True):
                stored = json.loads(conn.execute('select embedding::text from ipshakti.chunks where id=%s and release=%s', (chunk['id'], PHASE1_RELEASE)).fetchone()[0])
                similarities.append(sum(a*b for a,b in zip(stored, fresh_vector, strict=True)) /
                                    (sum(v*v for v in stored) * sum(v*v for v in fresh_vector)) ** .5)
        answer_results = []
        if answers:
            primary, secondary = Generator(settings), Generator(settings, provider='nvidia')
            service = ChatService(settings, repository, embedder, primary, secondary, fallback_only_capacity=True)
            for question in ['What should Ayurveda Aahara labels say about dietary use?',
                             'Who may file a PCT international application under Article 9?',
                             'What is a certificate of origin for cultivated medicinal plants?']:
                primary.last_provider = secondary.last_provider = None
                response = service.chat(ChatRequest(question=question))
                answer_results.append({'question': question, 'status': response.status, 'retrieval': response.retrieval,
                                       'claims': [c.model_dump() for c in response.claims], 'limitations': response.limitations,
                                       'provider': secondary.last_provider if secondary.last_provider else primary.last_provider})
                print('ANSWER', response.status, question, flush=True)
        report = {'release': PHASE1_RELEASE, 'checked_at': datetime.now(timezone.utc).isoformat(),
                  'tested_from': 'local Python process using real Cloudflare and Supabase; not Render production',
                  'retrieval_passed': sum(r['top3_passed'] for r in results), 'retrieval_total': len(results),
                  'results': results, 'fresh_cloudflare_dimensions': len(fresh), 'fresh_cloudflare_retrieved': len(fresh_results),
                  'quota_fallback': {'mode': fallback.retrieval['mode'], 'passages': len(fallback.evidence), 'status': fallback.status,
                                     'note': 'Injected Cloudflare 429; real PostgreSQL search; mocked answer/support provider.'},
                  'rrf_independently_matched': rrf_passed, 'database_releases': rows,
                  'vector_norm_range': list(norms), 'database_bytes': db_size, 'answer_tests': answer_results,
                  'fresh_document_vector_cosines': similarities,
                  'legal_accuracy': 'Development checks only; no independent legal or held-out benchmark approval.'}
        (ROOT / 'planning/phase1-evaluation-report.json').write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding='utf-8')
        if not all(r['top3_passed'] for r in results) or not rrf_passed or fallback.retrieval['mode'] != 'text_only' or min(similarities) < .999:
            raise SystemExit('Candidate retrieval gate failed; do not activate. See phase1-evaluation-report.json.')
        print('Candidate retrieval gates passed.', flush=True)
    finally:
        repository.close()


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--answers', action='store_true', help='Also use real Groq/NVIDIA for three end-to-end examples')
    args = parser.parse_args()
    main(args.answers)
