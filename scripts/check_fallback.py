"""Real Groq-primary/Gemini-fallback verification on public corpus excerpts.

Injects a Groq timeout only with --force-groq-failure. No live retrieval or DB writes.
"""
import argparse
import json
import sys
from pathlib import Path
from unittest.mock import Mock

import httpx

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from backend.config import Settings
from backend.generation import Generator
from backend.models import ChatRequest, Evidence
from backend.service import ChatService


class TimeoutGroq(Generator):
    def _request_groq(self, *args, **kwargs):
        raise httpx.ReadTimeout('Injected Groq timeout for fallback verification')


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--case')
    parser.add_argument('--force-groq-failure', action='store_true')
    args = parser.parse_args()
    corpus = json.loads((ROOT / 'data/processed/corpus.json').read_text(encoding='utf-8'))
    sources = {s['id']: s for s in corpus['sources']}
    settings = Settings()
    primary = TimeoutGroq(settings) if args.force_groq_failure else Generator(settings)
    fallback = Generator(settings, provider='gemini')
    cases = [
        ('patents-3-p', 'What does Section 3(p) say about traditional knowledge and patents?'),
        ('fssai-aahara-b', 'What does the FSSAI definition exclude even when a product contains botanical ingredients?'),
        ('pct-faq-1', 'Does a PCT application give me a worldwide patent?'),
    ]
    results = []
    for ident, question in cases:
        if args.case and ident != args.case:
            continue
        primary.last_provider = None
        fallback.last_provider = None
        chunk = next(c for c in corpus['chunks'] if c['id'] == ident)
        source = sources[chunk['source_id']]
        evidence = [Evidence(**{k: source[k] for k in ('title', 'url', 'jurisdiction', 'version', 'checked_on')},
                             id=ident, locator=chunk['locator'], text=chunk['text'])]
        repository = Mock()
        repository.search.return_value = evidence
        embedder = Mock()
        embedder.encode.return_value = [[0.0] * 1024]
        service = ChatService(settings, repository, embedder, primary, fallback_generator=fallback)
        response = service.chat(ChatRequest(question=question, jurisdiction=source['jurisdiction']))
        expected = 'gemini' if args.force_groq_failure else 'groq'
        used = fallback.last_provider if fallback.last_provider else primary.last_provider
        passed = response.status == 'answered' and bool(response.claims) and used == expected
        results.append({'case': ident, 'passed': passed, 'provider': used, 'response': response.model_dump()})
        print('PASS' if passed else 'FAIL', ident, 'provider', used, 'status', response.status, flush=True)
    if not results:
        raise SystemExit('No cases matched.')
    report = {'scope': 'Public stored excerpts; real provider generation and support checks; mocked retrieval',
              'forced_groq_timeout': args.force_groq_failure,
              'passed': sum(r['passed'] for r in results), 'total': len(results), 'results': results}
    filename = 'gemini-fallback-live.json' if args.force_groq_failure else 'groq-primary-live.json'
    (ROOT / 'planning' / filename).write_text(json.dumps(report, indent=2), encoding='utf-8')
    if not all(r['passed'] for r in results):
        raise SystemExit(1)


if __name__ == '__main__':
    main()
