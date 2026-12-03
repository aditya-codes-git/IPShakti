"""Small development-only retrieval check. Not a gold legal-answer benchmark."""
import argparse
import json
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from backend.config import Settings
from backend.embeddings import Embedder
from backend.repository import Repository

CASES = [
    ('What does AYUSH mean by an Ayurvedic drug?', 'India', 'ayush', 'ayush-3-a'),
    ('What does patent or proprietary medicine mean?', 'India', 'ayush', 'ayush-3-h'),
    ('What is the FSSAI definition of Ayurveda Aahara?', 'India', 'food', 'fssai-aahara-b'),
    ('Why was the Biological Diversity Act enacted?', 'India', 'biodiversity', 'nba-faq-objectives'),
    ('Can traditional knowledge be patented?', 'India', 'patent', 'patents-3-p'),
    ('Can a mere admixture of known herbal ingredients be an invention?', 'India', 'patent', 'patents-3-e'),
    ('Can a method of medicinal treatment of humans be patented?', 'India', 'patent', 'patents-3-i'),
    ('Are plants and seeds patentable inventions?', 'India', 'patent', 'patents-3-j'),
    ('What must an international PCT application contain?', 'International', 'pct', 'pct-article-3'),
    ('Is international preliminary examination a preliminary non-binding opinion?', 'International', 'pct', 'pct-article-33'),
    ('Can each country prescribe its substantive conditions of patentability?', 'International', 'pct', 'pct-article-27'),
]


def main():
    parser = argparse.ArgumentParser(); parser.add_argument('--offline', action='store_true'); args = parser.parse_args()
    settings = Settings(); embedder = Embedder(settings)
    repository = None if args.offline else Repository(settings)
    corpus = json.loads((ROOT / 'data' / 'processed' / 'indexed-corpus.json').read_text(encoding='utf-8'))
    source_map = {s['id']: s for s in corpus['sources']}
    results = []
    for question, jurisdiction, topic, expected in CASES:
        vector = embedder.encode([question])[0]
        if args.offline:
            eligible = [c for c in corpus['chunks'] if source_map[c['source_id']]['jurisdiction'] == jurisdiction and source_map[c['source_id']]['topic'] == topic]
            scores = np.array([c['embedding'] for c in eligible]) @ np.array(vector)
            order = np.argsort(-scores)[:3]
            ids = [eligible[i]['id'] for i in order]
        else:
            ids = [e.id for e in repository.search(question, vector, jurisdiction, topic)][:3]
        passed = any(i.startswith(expected + '-') for i in ids)
        results.append({'question': question, 'jurisdiction': jurisdiction, 'expected_parent': expected, 'top3': ids, 'passed': passed})
        print('PASS' if passed else 'FAIL', expected, ids, flush=True)
    report = {'mode': 'offline_dense_only' if args.offline else 'live_supabase_hybrid',
              'dataset': f'{len(CASES)} development questions, not held-out and not independently legally reviewed',
              'passed': sum(r['passed'] for r in results), 'total': len(results),
              'embedding_revision': settings.embedding_revision, 'corpus_release': corpus['release'], 'results': results}
    (ROOT / 'planning' / ('retrieval-offline.json' if args.offline else 'retrieval-live.json')).write_text(json.dumps(report, indent=2), encoding='utf-8')
    if repository:
        repository.close()
    if not all(r['passed'] for r in results):
        raise SystemExit(1)


if __name__ == '__main__':
    main()
