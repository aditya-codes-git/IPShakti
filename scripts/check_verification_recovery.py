"""Two bounded live staging probes; no saved chats, provider configuration changes or auth bypass."""
import json
import argparse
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
from backend.models import ChatRequest, VerifiedClaim
from backend.repository import Repository
from backend.service import ChatService
from backend.telemetry import trace_request
from backend.generation_recovery import bounded_answer


class UnavailableAudit(Generator):
    def check_support(self, *args, **kwargs):
        request = httpx.Request('POST', 'https://injected.invalid')
        raise httpx.HTTPStatusError('Injected audit outage', request=request, response=httpx.Response(503, request=request))


@bounded_answer
def audit_only(settings):
    """Real verifier failover on a fixed public claim; no generation call needed."""
    repository = Repository(settings)
    try:
        evidence = next(e for e in repository.search_lexical('Section 3(p) traditional knowledge', 'India', 'patent') if e.locator == 'Section 3(p)')
        claim = VerifiedClaim(text='Section 3(p) excludes an invention which in effect is traditional knowledge.', evidence_ids=[evidence.id], supporting_quote=evidence.text)
        groq, nvidia = Generator(settings, 'groq'), UnavailableAudit(settings, 'nvidia')
        service = ChatService(settings, repository, None, groq, nvidia)
        routing = {'attempts': []}
        with trace_request() as trace:
            supported = service._audit(groq, [groq, nvidia], [claim], [evidence], routing)
        report = {'checked_at': datetime.now(timezone.utc).isoformat(),
            'scope': 'Local current audit helper with a fixed public statutory claim read from staging Supabase. NVIDIA audit outage injected; real Groq audit. No answer generation, Cloudflare call, saved chat or deployed HTTP inference.',
            'passed': supported and routing.get('verification_provider') == 'groq',
            'routing': routing, 'provider_usage': trace.providers}
        (ROOT / 'planning/generation-recovery/verification-audit-live.json').write_text(json.dumps(report, indent=2), encoding='utf-8')
        print(json.dumps(report), flush=True)
        if not report['passed']:
            raise SystemExit(1)
    finally:
        repository.close()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--audit-only', action='store_true')
    args = parser.parse_args()
    settings = Settings(_env_file=ROOT / '.env.staging')
    if settings.app_env != 'staging':
        raise SystemExit('Isolated staging required.')
    if args.audit_only:
        return audit_only(settings)
    repository = Repository(settings)
    embedder = create_embedder(settings)
    results = []
    cases = [
        ('reported_biodiversity_question', False, 'An Indian startup sources cultivated medicinal plants from farmers, develops an Ayurvedic formulation and plans to license its research to a foreign company. How do cultivation records, access to biological resources, transfer of research results and intellectual-property rights differ under the biodiversity framework? Identify the relevant authorities, conditions and exceptions, distinguish the applicable source versions, and flag anything the available evidence cannot establish.'),
        ('alternate_verifier_same_draft', True, 'Compare Section 3(p) and Section 3(e) patent exclusions.'),
    ]
    try:
        for name, injected, question in cases:
            groq = Generator(settings, 'groq')
            nvidia = (UnavailableAudit if injected else Generator)(settings, 'nvidia')
            service = ChatService(settings, repository, embedder, groq, nvidia, fallback_only_capacity=True)
            started = time.monotonic()
            with trace_request() as trace:
                answer = service.chat(ChatRequest(question=question))
            result = {'case': name, 'status': answer.status, 'message': answer.message,
                'routing': answer.routing, 'retrieval': answer.retrieval, 'claims': len(answer.claims),
                'provider_usage': trace.providers, 'seconds': round(time.monotonic() - started, 2),
                'passed': answer.status == 'answered' and (not injected or (
                    answer.routing.get('used_provider') == 'groq' and answer.routing.get('verification_provider') == 'groq'))}
            results.append(result)
            print(json.dumps(result, ensure_ascii=True), flush=True)
    finally:
        repository.close()
    output = ROOT / 'planning/generation-recovery/verification-live.json'
    output.write_text(json.dumps({'checked_at': datetime.now(timezone.utc).isoformat(),
        'scope': 'Local updated backend, real staging Supabase/Cloudflare and live providers. Second case injects only NVIDIA audit unavailability. No deployed authenticated HTTP inference was tested.',
        'results': results}, indent=2), encoding='utf-8')
    if not all(result['passed'] for result in results):
        raise SystemExit(1)


if __name__ == '__main__':
    main()
