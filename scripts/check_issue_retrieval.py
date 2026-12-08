"""Read-only staging retrieval comparison. No answer-model calls or user chats."""
import json
from datetime import datetime, timezone
from pathlib import Path
import sys
import time

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from backend.config import Settings
from backend.embeddings import create_embedder
from backend.repository import Repository
from backend.classification import route_topics
from backend.question_planning import plan_issues, select_issue_evidence, anchor_matches


def main():
    settings = Settings(_env_file=ROOT / '.env.staging')
    if settings.app_env != 'staging':
        raise SystemExit('Isolated staging required.')
    fixture = json.loads((ROOT / 'planning/stage3/retrieval-cases.json').read_text(encoding='utf-8'))
    repository, embedder = Repository(settings), create_embedder(settings)
    results = []
    try:
        for case in fixture['cases']:
            topics = route_topics(case['question'], case['jurisdiction'], True)
            issues, _ = plan_issues(case['question'], topics)
            queries = [case['question']] + [case['question'] + '\nFocus: ' + issue.focus for issue in issues]
            started = time.monotonic()
            vectors = embedder.encode(queries)
            for mode in ('hybrid', 'lexical'):
                baseline_groups = [repository.search(case['question'], vectors[0] if mode == 'hybrid' else None,
                    'International' if topic == 'pct' else case['jurisdiction'], topic) for topic in topics]
                baseline = list({e.id:e for rank in range(6) for group in baseline_groups for e in group[rank:rank+1]}.values())[:6]
                groups = [repository.search(query, vector if mode == 'hybrid' else None,
                    'International' if issue.topic == 'pct' else case['jurisdiction'], issue.topic)
                    for issue, query, vector in zip(issues, queries[1:], vectors[1:])]
                selected, metadata, characters = select_issue_evidence(issues, groups)
                missing = [anchor for anchor in case['required'] if not any(anchor_matches(e, anchor) for e in selected)]
                result = {'case':case['id'],'mode':mode,'baseline_found':[anchor for anchor in case['required'] if any(anchor_matches(e, anchor) for e in baseline)],
                    'required':case['required'],'missing':missing,'selected_locators':[e.locator for e in selected],
                    'issues':metadata,'passages':len(selected),'characters':characters,'passed':not missing,
                    'elapsed_from_case_start_seconds':round(time.monotonic()-started,2)}
                results.append(result)
                print(json.dumps({key:result[key] for key in ('case','mode','missing','passages','passed')}), flush=True)
    finally:
        repository.close()
    report = {'checked_at':datetime.now(timezone.utc).isoformat(),'scope':fixture['review_status'],
        'limits':'Checks source-anchor recall on six engineering cases; not semantic relevance, answer quality, clinical/legal accuracy, or a held-out benchmark.',
        'results':results,'passed':all(result['passed'] for result in results)}
    (ROOT / 'planning/stage3/retrieval-report.json').write_text(json.dumps(report,indent=2),encoding='utf-8')
    if not report['passed']:
        raise SystemExit(1)


if __name__ == '__main__':
    main()
