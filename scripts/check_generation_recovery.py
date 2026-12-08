"""Opt-in live staging verification. Inject failures locally; never change provider keys or remote config."""
import json
from datetime import datetime, timezone
from pathlib import Path
import sys
import time

import httpx

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from backend.config import Settings
from backend.embeddings import create_embedder
from backend.generation import Generator
from backend.models import ChatRequest
from backend.repository import Repository
from backend.service import ChatService


class CapacityFailure(Generator):
    def _request(self, *args, **kwargs):
        request = httpx.Request('POST', 'https://injected.invalid')
        raise httpx.HTTPStatusError('Injected capacity failure', request=request,
            response=httpx.Response(429, request=request))


def main():
    settings = Settings(_env_file=ROOT / '.env.staging')
    if settings.app_env != 'staging':
        raise SystemExit('Staging configuration required.')
    repository = Repository(settings)
    embedder = create_embedder(settings)
    cases = [
        ('groq_capacity_to_nvidia', 'groq', 'nvidia',
         'Compare Section 3(p), Section 3(e) and Section 10 of the Patents Act for herbal inventions: traditional knowledge, mere admixtures, and disclosure of biological material and geographical origin.'),
        ('nvidia_capacity_to_groq', 'nvidia', 'groq', 'Explain Section 3(p) traditional knowledge patent exclusions.'),
    ]
    results = []
    try:
        for name, broken, expected, question in cases:
            providers = {p: (CapacityFailure if p == broken else Generator)(settings, p) for p in ('groq', 'nvidia')}
            service = ChatService(settings, repository, embedder, providers['groq'], providers['nvidia'], fallback_only_capacity=True)
            started = time.monotonic()
            answer = service.chat(ChatRequest(question=question))
            result = {'case': name, 'passed': answer.status == 'answered' and answer.routing.get('used_provider') == expected,
                      'status': answer.status, 'routing': answer.routing, 'retrieval': answer.retrieval,
                      'claims': len(answer.claims), 'locators': [e.locator for e in answer.evidence],
                      'partial_answer': answer.routing.get('answer_completeness') == 'partial_verified',
                      'limitations': answer.limitations, 'seconds': round(time.monotonic() - started, 2)}
            results.append(result)
            print(json.dumps(result, ensure_ascii=True), flush=True)
    finally:
        repository.close()
    directory = ROOT / 'planning/generation-recovery'
    directory.mkdir(parents=True, exist_ok=True)
    report = json.dumps({
        'checked_at': datetime.now(timezone.utc).isoformat(),
        'scope': 'Local updated backend with real staging Supabase, Cloudflare embeddings and live answer providers. Primary 429 injected locally. This is not a deployed HTTP test.',
        'results': results}, indent=2)
    (directory / 'live-staging-dependencies.json').write_text(report, encoding='utf-8')
    if not all(result['passed'] for result in results):
        raise SystemExit(1)


if __name__ == '__main__':
    main()
