"""Small sequential real-provider check; no user chat rows are written."""
import json
import argparse
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from backend.config import Settings
from backend.embeddings import create_embedder
from backend.generation import Generator
from backend.models import ChatRequest
from backend.repository import Repository
from backend.service import ChatService


def main(only_case=None):
    settings = Settings()
    repository = Repository(settings)
    service = ChatService(settings, repository, create_embedder(settings), Generator(settings), Generator(settings, provider='nvidia'), fallback_only_capacity=True)
    cases = [
        ('english_normal', ChatRequest(question='What does Section 3(p) say about traditional knowledge and patents?'), 'en', 'nvidia'),
        ('english_complex', ChatRequest(question='If a herbal formulation gets a patent, does that automatically make disease claims acceptable on an Ayurveda Aahara label?'), 'en', 'groq'),
        ('hindi', ChatRequest(question='परंपरागत ज्ञान के बारे में Section 3(p) क्या कहता है?', language='hi'), 'hi', 'nvidia'),
        ('marathi', ChatRequest(question='पारंपरिक ज्ञानाबद्दल Section 3(p) काय सांगते?', language='mr'), 'mr', 'nvidia'),
    ]
    results = []
    try:
        for name, request, language, provider in cases:
            if only_case and name != only_case:
                continue
            response = service.chat(request)
            passed = (response.status == 'answered' and response.language == language
                      and response.routing.get('preferred_provider') == provider
                      and (response.routing.get('used_provider') == provider or response.routing.get('quality_escalation') or response.routing.get('capacity_fallback'))
                      and response.retrieval.get('mode') == 'cloudflare_hybrid')
            results.append({'case':name,'passed':passed,'response':response.model_dump(mode='json')})
            print(name, 'PASS' if passed else 'FAIL', response.status, response.language, response.language_status, response.routing.get('used_provider'), flush=True)
        report = {'checked_at':datetime.now(timezone.utc).isoformat(), 'tested_from':'local code using real Cloudflare, Supabase, Groq and NVIDIA', 'passed':sum(row['passed'] for row in results), 'total':len(results), 'results':results}
        filename = f'routing-language-{only_case}-development.json' if only_case else 'routing-language-development.json'
        (ROOT/'planning'/filename).write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
        if not all(row['passed'] for row in results):
            raise SystemExit('Inspect failed language/routing cases; do not claim full verification.')
    finally:
        repository.close()


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--case', choices=['english_normal','english_complex','hindi','marathi'])
    main(parser.parse_args().case)
