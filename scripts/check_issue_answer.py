"""One opt-in live staging question; no saved conversations or production writes."""
import json
from datetime import datetime, timezone
from pathlib import Path
import sys
import time

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from backend.config import Settings
from backend.embeddings import create_embedder
from backend.generation import Generator
from backend.models import ChatRequest
from backend.repository import Repository
from backend.service import ChatService
from backend.telemetry import trace_request


def main():
    settings = Settings(_env_file=ROOT / '.env.staging')
    if settings.app_env != 'staging':
        raise SystemExit('Isolated staging required.')
    settings = settings.model_copy(update={'retrieval_policy':'issues_v1'})
    case = json.loads((ROOT / 'planning/stage3/retrieval-cases.json').read_text(encoding='utf-8'))['cases'][0]
    repository = Repository(settings)
    started = time.monotonic()
    try:
        service = ChatService(settings, repository, create_embedder(settings), Generator(settings,'groq'), Generator(settings,'nvidia'), fallback_only_capacity=True)
        with trace_request() as trace:
            answer = service.chat(ChatRequest(question=case['question']))
    finally:
        repository.close()
    checks = {'answered_without_repeated_form':answer.status == 'answered',
        'three_issues_visible':{item.id for item in answer.coverage} == {'food_category','food_claims','food_labels'},
        'verified_points_for_each_issue':all(item.claim_indices for item in answer.coverage),
        'recipe_not_invented':answer.facts_used is not None and answer.facts_used.formulation_basis == 'unknown',
        'remaining_checks_disclosed':answer.routing.get('answer_completeness') == 'partial_verified',
        'hybrid_retrieval':answer.retrieval.get('mode') == 'cloudflare_hybrid'}
    report = {'checked_at':datetime.now(timezone.utc).isoformat(),
        'scope':'Local issues_v1 backend with actual staging Supabase, Cloudflare and answer providers. No saved chat, deployed authenticated HTTP inference or independent legal review.',
        'checks':checks,'passed':all(checks.values()),'seconds':round(time.monotonic()-started,2),
        'question':case['question'],'answer':answer.model_dump(mode='json'),'provider_usage':trace.providers}
    (ROOT / 'planning/stage3/live-answer.json').write_text(json.dumps(report,indent=2),encoding='utf-8')
    print(json.dumps({key:report[key] for key in ('checks','passed','seconds')}) ,flush=True)
    print(json.dumps({'claims':[claim.text for claim in answer.claims], 'coverage':[item.model_dump() for item in answer.coverage], 'routing':answer.routing}),flush=True)
    if not report['passed']:
        raise SystemExit(1)


if __name__ == '__main__':
    main()
