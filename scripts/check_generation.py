"""Exercise real Gemini generation and support checking with the actual source text.

No fake provider. Independent of database configuration; complements, not replaces, end-to-end tests.
"""
import json
import sys
import argparse
from pathlib import Path
import httpx

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from backend.config import Settings
from backend.generation import Generator
from backend.models import Evidence, ProductFacts
from backend.verification import verify


def main():
    parser = argparse.ArgumentParser(); parser.add_argument('--model'); parser.add_argument('--full-evidence', action='store_true'); args = parser.parse_args()
    settings = Settings()
    if args.model:
        settings.gemini_model = args.model
    if not settings.gemini_api_key:
        raise SystemExit('Set GEMINI_API_KEY in .env first.')
    corpus = json.loads((ROOT / 'data' / 'processed' / 'corpus.json').read_text(encoding='utf-8'))
    source = next(s for s in corpus['sources'] if s['id'] == 'ipindia-patents-section-3')
    chunk = next(c for c in corpus['chunks'] if c['id'] == 'patents-3-p')
    evidence = [Evidence(id=chunk['id'], title=source['title'], locator=chunk['locator'], text=chunk['text'],
                         url=source['url'], jurisdiction=source['jurisdiction'], version=source['version'], checked_on=source['checked_on'])]
    if args.full_evidence:
        from backend.repository import Repository
        from backend.embeddings import Embedder
        repository = Repository(settings)
        try:
            question = 'What does Section 3(p) say about traditional knowledge and patents?'
            evidence = repository.search(question, Embedder(settings).encode([question])[0], 'India', 'patent')
            print('Retrieved source packet:', len(evidence), 'passages', flush=True)
        finally:
            repository.close()
    provider = Generator(settings, provider='gemini')
    try:
        answer = provider.generate('Explain what Section 3(p) says about traditional knowledge.', ProductFacts(), 'India', evidence)
        claims, errors = verify(answer, evidence)
        supported = bool(claims) and provider.check_support(claims, evidence)
    except httpx.HTTPStatusError as exc:
        try:
            message = exc.response.json().get('error', {}).get('message', 'No provider details')
        except ValueError:
            message = 'Non-JSON provider response'
        message = str(message).replace(settings.gemini_api_key, '[REDACTED]')[:700]
        raise SystemExit(f'Live generation HTTP {exc.response.status_code}: {message}') from None
    except Exception as exc:
        raise SystemExit(f'Live generation check failed ({type(exc).__name__}); response and credentials not printed.') from None
    report = {'model': settings.gemini_model, 'reported_model_version': provider.last_model_version, 'test': 'single live source-backed explanation; not a legal accuracy benchmark',
              'citation_checks_passed': bool(claims), 'support_check_passed': supported,
              'errors': errors, 'claims': [c.model_dump() for c in claims]}
    (ROOT / 'planning' / 'generation-live.json').write_text(json.dumps(report, indent=2), encoding='utf-8')
    print({k: v for k, v in report.items() if k != 'claims'})
    if not supported:
        raise SystemExit(1)


if __name__ == '__main__':
    main()
