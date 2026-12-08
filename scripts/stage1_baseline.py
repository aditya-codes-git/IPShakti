"""Validate the evaluation set, inventory APIs, or run an explicitly opted-in baseline.

Default mode performs no provider/database calls. Reports exclude questions and answers.
"""
import argparse
import ast
from collections import Counter
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import sys
from time import perf_counter
from statistics import median

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from evaluation.schema import Dataset


def inventory():
    endpoints = []
    for filename in ('main.py','conversations.py','media.py'):
        path = ROOT / 'backend' / filename
        tree = ast.parse(path.read_text(encoding='utf-8'))
        prefix = ''
        for node in ast.walk(tree):
            if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id == 'APIRouter':
                prefix = next((keyword.value.value for keyword in node.keywords
                    if keyword.arg == 'prefix' and isinstance(keyword.value, ast.Constant)), '')
        for node in ast.walk(tree):
            if not isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                continue
            for decorator in node.decorator_list:
                if (isinstance(decorator, ast.Call) and isinstance(decorator.func, ast.Attribute)
                    and decorator.func.attr in ('get','post','delete','patch','put') and decorator.args
                    and isinstance(decorator.args[0], ast.Constant)):
                    owner = getattr(decorator.func.value, 'id', '')
                    endpoints.append({'method':decorator.func.attr.upper(),
                        'path':(prefix if owner == 'router' else '')+decorator.args[0].value,
                        'file':'backend/'+filename,'function':node.name})
    paths = sorted((ROOT/'backend').glob('*.py')) + [ROOT/'database/schema.sql',ROOT/'database/chat_history.sql']
    hashes = {str(path.relative_to(ROOT)).replace('\\','/'):hashlib.sha256(path.read_bytes()).hexdigest() for path in paths}
    return {'endpoints':endpoints,'source_fingerprints':hashes}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--dataset', type=Path, default=ROOT/'evaluation/stage1-candidates.json')
    parser.add_argument('--output', type=Path, default=ROOT/'planning/stage1/baseline-report.json')
    parser.add_argument('--live', action='store_true', help='Explicitly consume provider quota/read the selected database.')
    parser.add_argument('--env-file', type=Path, default=ROOT/'.env.staging')
    parser.add_argument('--allow-unreviewed', action='store_true')
    parser.add_argument('--split', choices=['development','holdout'], default='development')
    parser.add_argument('--max-cases', type=int, default=5)
    args = parser.parse_args()
    if args.max_cases < 1 or args.max_cases > 20:
        parser.error('Use 1–20 cases per explicitly opted-in run.')
    dataset = Dataset.model_validate_json(args.dataset.read_text(encoding='utf-8'))
    manifest = json.loads((ROOT/'deployment/phase1-corpus.json').read_text(encoding='utf-8'))
    report = {'created_at':datetime.now(timezone.utc).isoformat(),
        'dataset_version':dataset.version,'dataset_sha256':hashlib.sha256(args.dataset.read_bytes()).hexdigest(),
        'corpus_release':manifest['release'],'corpus_sha256':hashlib.sha256((ROOT/'deployment/phase1-corpus.json').read_bytes()).hexdigest(),
        'passages':len(manifest['chunks']), 'source_records':len(manifest['sources']),
        'review_counts':dict(Counter(case.review_status for case in dataset.cases)),
        'split_counts':dict(Counter(case.split for case in dataset.cases)),
        'execution_counts':dict(Counter(case.execution for case in dataset.cases)),
        **inventory(),'measurements':[], 'legal_accuracy':None,
        'note':'Inventory is not an executed quality test. Candidate labels are not expert-approved.'}
    if args.live:
        selected = [case for case in dataset.cases if case.split == args.split and case.execution == 'pipeline'][:args.max_cases]
        if not args.allow_unreviewed and any(case.review_status != 'expert_reviewed' for case in selected):
            parser.error('Cases need independent review. Use --allow-unreviewed only for explicitly provisional development runs.')
        from backend.config import Settings
        from backend.embeddings import create_embedder
        from backend.generation import Generator
        from backend.models import ChatRequest
        from backend.repository import Repository
        from backend.service import ChatService
        from backend.telemetry import trace_request
        settings = Settings(_env_file=args.env_file)
        if settings.app_env != 'staging':
            parser.error('Live Stage 1 diagnostics require APP_ENV=staging and an isolated staging configuration.')
        if settings.corpus_release != dataset.source_release:
            parser.error('Selected source release does not match the evaluation dataset.')
        repository = Repository(settings)
        service = ChatService(settings,repository,create_embedder(settings),Generator(settings),
            fallback_generator=Generator(settings,provider='nvidia') if settings.nvidia_api_key else None,
            fallback_only_capacity=True)
        try:
            for case in selected:
                started = perf_counter()
                with trace_request() as trace:
                    try:
                        answer = service.chat(ChatRequest(question=case.question,jurisdiction=case.jurisdiction,language=case.language))
                        row = {'id':case.id,'status':answer.status,'evidence_locators':[e.locator for e in answer.evidence],
                            'retrieval_mode':answer.retrieval.get('mode'),'routing':answer.routing,
                            'review_status':case.review_status,'latency_ms':round((perf_counter()-started)*1000,2),
                            'expected_disposition':case.expected_disposition,
                            'required_locators_present':(all(any(locator.casefold() in e.locator.casefold() for e in answer.evidence) for locator in case.required_locators) if case.required_locators else None),
                            'required_locator_count':len(case.required_locators),**trace.report()}
                    except Exception as error:
                        row = {'id':case.id,'status':'execution_error','exception_type':type(error).__name__,**trace.report()}
                report['measurements'].append(row)
        finally:
            repository.close()
        report['note'] = 'Executed provisional diagnostics; dispositions and locator presence do not establish legal correctness. Missing usage/cost remains unknown.'
    rows = report['measurements']
    latencies = [row['latency_ms'] for row in rows if 'latency_ms' in row]
    usage = [item for row in rows for item in row.get('providers', [])]
    report['summary'] = {'executed_cases':len(rows),
        'application_statuses':dict(Counter(row['status'] for row in rows)),
        'retrieval_modes':dict(Counter(row.get('retrieval_mode','unknown') for row in rows)),
        'median_latency_ms':median(latencies) if latencies else None,
        'max_latency_ms':max(latencies) if latencies else None,
        'provider_attempts':sum(len(row.get('attempts', [])) for row in rows),
        'reported_input_tokens':sum(item['input_tokens'] for item in usage if item['input_tokens'] is not None) if usage else None,
        'reported_output_tokens':sum(item['output_tokens'] for item in usage if item['output_tokens'] is not None) if usage else None,
        'usage_records_with_unknown_tokens':sum(item['input_tokens'] is None or item['output_tokens'] is None for item in usage),
        'cost_usd':None,
        'cost_note':'No verified account price card; reported token totals are partial and exclude unreported usage. No legal accuracy score.'}
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    print(json.dumps({'report':str(args.output),'cases':len(dataset.cases),'executed':len(report['measurements']),
        'review_counts':report['review_counts'],'legal_accuracy':None}))


if __name__ == '__main__':
    main()
