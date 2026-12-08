"""Audit every frozen passage's provenance and dependency gaps, without activation."""
import json
from pathlib import Path
import re
import sys
from collections import Counter

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from backend.knowledge_models import canonical_locator,digest,identity,references


def main():
    corpus=json.loads((ROOT/'deployment/phase1-corpus.json').read_text(encoding='utf-8'))
    sources={s['id']:s for s in corpus['sources']}
    rows=[]
    for chunk in corpus['chunks']:
        source=sources[chunk['source_id']]
        pointers=references(chunk['text'])
        dependency=bool(re.search(r'\b(schedule|table|form|prescribed|provided that|explanation)\b',chunk['text'],re.I))
        rows.append({'chunk_id':chunk['id'],'topic':source['topic'],'source_id':source['id'],
            'locator':canonical_locator(chunk),'text_sha256':digest(chunk['text']),
            'source_checked_on':source['checked_on'],'source_declared_sha256':source['sha256'],
            'source_state':source['review_status'],'page_start':chunk.get('page_start'),
            'page_end':chunk.get('page_end'),'proposed_references':pointers,
            'dependency_review_needed':dependency,'effective_dates_verified':False,
            'legal_review':'pending; existing technical screening is not independent legal approval'})
    report={'serving_release':corpus['release'],'passages_audited':len(rows),
        'topic_counts':dict(Counter(r['topic'] for r in rows)),
        'dependency_review_candidates':sum(r['dependency_review_needed'] for r in rows),
        'legal_approvals':0,'rows':rows,
        'limits':'Metadata/dependency audit only. No legal-accuracy, OCR-accuracy or current-law completeness score.'}
    output=ROOT/'planning/stage2';output.mkdir(exist_ok=True)
    (output/'passage-audit.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    print(json.dumps({key:report[key] for key in ('passages_audited','topic_counts','dependency_review_candidates','legal_approvals')}))


if __name__=='__main__':main()
