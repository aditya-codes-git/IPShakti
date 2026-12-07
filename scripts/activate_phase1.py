"""Select the verified Phase 1 release locally. Does not deploy or change Render."""
import argparse
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

import psycopg
from dotenv import set_key

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from backend.config import Settings
from backend.corpus_profiles import PHASE1_RELEASE
from backend.embeddings import CF_MODEL, CF_REVISION
from scripts.index_phase1 import fingerprint


def activate():
    evaluation = json.loads((ROOT / 'planning/phase1-evaluation-report.json').read_text(encoding='utf-8'))
    indexed = json.loads((ROOT / 'planning/phase1-index-report.json').read_text(encoding='utf-8'))
    corpus = json.loads((ROOT / 'deployment/phase1-corpus.json').read_text(encoding='utf-8'))
    if not (evaluation['release'] == indexed['release'] == corpus['release'] == PHASE1_RELEASE):
        raise ValueError('Release mismatch')
    if indexed['screened_input_sha256'] != fingerprint(corpus):
        raise ValueError('Corpus changed after ingestion')
    if not (evaluation['retrieval_passed'] == evaluation['retrieval_total']
            and evaluation['retrieval_total'] >= 25 and evaluation['rrf_independently_matched']
            and evaluation['fresh_cloudflare_dimensions'] == 1024
            and min(evaluation.get('fresh_document_vector_cosines', [0])) >= .999
            and evaluation['quota_fallback']['mode'] == 'text_only'
            and len(evaluation['answer_tests']) == 3
            and all(a['status'] == 'answered' for a in evaluation['answer_tests'])):
        raise ValueError('Candidate release has not passed all activation checks')
    settings = Settings()
    with psycopg.connect(settings.database_url, sslmode='require', connect_timeout=15) as conn:
        count = conn.execute('select count(*) from ipshakti.chunks where release=%s and embedding_revision=%s', (PHASE1_RELEASE, CF_REVISION)).fetchone()[0]
        if count != len(corpus['chunks']):
            raise ValueError('Database release count changed')
    env = ROOT / '.env'
    backup = ROOT / '.env.before-phase1'
    if not backup.exists():
        backup.write_bytes(env.read_bytes())
    for name, value in {'EMBEDDING_BACKEND': 'cloudflare', 'EMBEDDING_MODEL': CF_MODEL,
                        'EMBEDDING_REVISION': CF_REVISION, 'CORPUS_RELEASE': PHASE1_RELEASE}.items():
        set_key(str(env), name, value)
    report = {'release': PHASE1_RELEASE, 'local_environment_selected': True,
              'selected_at': datetime.now(timezone.utc).isoformat(), 'render_changed': False,
              'restart_required': True, 'passages': count,
              'rollback': 'Restore .env.before-phase1 to .env and restart the backend. No database deletion is needed.'}
    (ROOT / 'planning/phase1-activation-report.json').write_text(json.dumps(report, indent=2), encoding='utf-8')
    print('Selected verified Phase 1 release in local .env. Restart local backend. Render unchanged.')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--local', action='store_true', required=True)
    parser.parse_args()
    try:
        activate()
    except Exception as exc:
        raise SystemExit(f'Local activation stopped ({type(exc).__name__}); inspect release gate reports. No Render changes.') from None
