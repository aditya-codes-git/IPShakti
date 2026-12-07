"""Regression checks for the six real questions that exposed production failures."""
import argparse
import json
import os
import sys
from datetime import datetime, timezone
from pathlib import Path

import httpx

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from backend.config import Settings
from backend.embeddings import CloudflareEmbedder
from backend.generation import Generator
from backend.models import ChatRequest, ProductFacts
from backend.repository import Repository
from backend.service import ChatService

CASES = [
    ('Does ‘patent or proprietary Ayurvedic medicine’ mean the manufacturer owns a patent?', {}, ['ayush', 'patent']),
    ('Can Ayurveda Aahara contain naturally occurring vitamins even though adding vitamins is prohibited?', {}, ['food']),
    ('Can an Ayurveda Aahara label say ‘ONLY FOR DIETARY USE’ and also claim to cure diabetes?', {}, ['food']),
    ('Who maintains the cultivation records, who receives the certificate application, and which forms are involved for cultivated medicinal plants?', {}, ['biodiversity']),
    ('What must a complete patent specification disclose about biological material and its geographical origin?', {}, ['patent']),
    ('If my herbal formulation gets a patent, does that automatically make its disease claims acceptable on an Ayurveda Aahara label?',
     {'intended_use': 'cosmetic', 'formulation_basis': 'new', 'therapeutic_claims': 'no'}, ['food', 'patent']),
]


def main(live=False):
    token = os.environ.get('IPShakti_AUTH_ACCESS_TOKEN', '') if live else ''
    if live and not token:
        raise SystemExit('Live chat requires IPShakti_AUTH_ACCESS_TOKEN in the private process environment. Never print or commit the session token.')
    settings = Settings()
    repository = Repository(settings)
    service = ChatService(settings, repository, CloudflareEmbedder(settings), Generator(settings),
                          Generator(settings, provider='nvidia'), fallback_only_capacity=True)
    results = []
    try:
        with httpx.Client(timeout=90) as client:
            for question, facts, topics in CASES:
                request = ChatRequest(question=question, facts=ProductFacts(**facts))
                body = (client.post('https://ipshakti.onrender.com/api/chat', json=request.model_dump(),
                                    headers={'Authorization': 'Bearer ' + token}).raise_for_status().json()
                        if live else service.chat(request).model_dump())
                passed = (body['status'] == 'answered' and body['retrieval']['mode'] == 'cloudflare_hybrid'
                          and body['retrieval']['topics'] == topics
                          and body['classification']['category'] != 'Cosmetic candidate')
                results.append({'question': question, 'sent_facts': facts, 'passed': passed, 'response': body})
                print('PASS' if passed else 'FAIL', body['status'], question, flush=True)
        report = {'checked_at': datetime.now(timezone.utc).isoformat(),
                  'tested_from': 'Render public HTTP API' if live else 'Local updated code using real Cloudflare, Supabase, Groq/NVIDIA',
                  'passed': sum(r['passed'] for r in results), 'total': len(results), 'results': results}
        path = ROOT / ('planning/tricky-questions-production.json' if live else 'planning/tricky-questions-development.json')
        path.write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding='utf-8')
        if not all(r['passed'] for r in results):
            raise SystemExit('Some reported failures remain. Inspect the report; do not claim a complete fix.')
    finally:
        repository.close()


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--live', action='store_true')
    main(parser.parse_args().live)
