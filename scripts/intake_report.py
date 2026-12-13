"""Recompute diagnostic metrics. Never adjudicates the correctness of law."""
from collections import Counter
import json
import statistics
from scripts.prepare_intake import OUT, read


def scores():
    batch=read(OUT/'intake.json')
    origins={u['id']:doc['key'] for doc in batch for u in doc['units']}
    targets=read(OUT/'retrieval.json')['targets']
    results={}
    for name in ('coverage-first','coverage'):
        query=read(OUT/(name+'.json'))['review_search']
        ranks={k:next((i for i,hit in enumerate(query[k],1)
                      if origins[hit['id']]==doc and hit['locator'] in locators),None)
               for k,(doc,*locators) in targets.items()}
        results[name]=dict(ranks=ranks,hit1=sum(n==1 for n in ranks.values()),
                           hit5=sum(bool(n) for n in ranks.values()),denominator=len(ranks))
    for key in ('before','after','final','holdout-results'):
        rows=list(map(json.loads,(OUT/(key+'.jsonl')).read_bytes().splitlines()))
        turns=[r for r in rows if r['case'] in query]
        results[key]=dict(outcomes=Counter(r['status'] for r in rows),
            packet_valid=sum(bool(r.get('valid')) for r in rows),
            topics_attempted=len(turns),topic_hits=sum(r['case'] in (r['domains'] or []) for r in turns),
            claims=sum(len(r['claims']) for r in rows),median=statistics.median(r['seconds'] for r in rows),
            median_answer=statistics.median(r['seconds'] for r in rows if r['status']=='answered'),
            slowest=max(r['seconds'] for r in rows))
    return results


if __name__=='__main__':
    (OUT/'metrics.json').write_text(json.dumps(scores(),indent=2)+'\n',encoding='utf8')
