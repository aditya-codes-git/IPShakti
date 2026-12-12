"""Verify archived originals and reconcile previous inventory. Run from repository root."""
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
REPORT = ROOT/'planning/sih26045-m2'
ARCHIVE = ROOT/'data/processed/review-snapshots'
HOLDS = {
    'ipindia-patents-section-3':'New capture. Missing staging baseline. Independently establish identity.',
    'nba-biodiversity-faq':'Changed bytes. Confirm substantive difference before adopting.',
    'wipo-pct-faq':'Changed bytes. Confirm substantive difference before adopting.',
    'tkdl-pointer':'Public access information only. No protected collection rights inferred.',
    'patents-rules-b':'GSR 689(E) is a 2020 notice. Reject the 2024 label.',
    'patents-rules-d':'GSR 08(E) draft. Exclude from operative rules.',
    'pct-status':'Official use marking. Check access and reproduction rights before any use.',
    'gratk':'Status sheet only. See gratk-text for article review.',
    'judgment-wipo':'Record page only. Judgment PDF retrieval failed.',
    'gi-registry-index':'Index only. See gi-register for list review.'
}


def read(path):
    return json.loads(path.read_bytes())


def verify():
    inventory = read(ROOT/'planning/sih26045-m1/source-inventory.json')
    watched = {r['url']:r for r in read(ROOT/'deployment/knowledge-watch.json')['sources']}
    records = {}
    for name in ('candidates','alternates','records','pages','retry'):
        for row in read(REPORT/(name+'.json'))['sources']:
            if row['id'] not in records or row.get('sha256'):
                records[row['id']] = row
    queue = []
    for key,r in sorted(records.items()):
        sha = r.get('sha256')
        if sha and sha256((ARCHIVE/sha).read_bytes()).hexdigest()!=sha:
            raise ValueError('Archive mismatch for '+key)
        reason = HOLDS.get(key)
        if not sha:
            reason = 'Capture failed. Check original or obtain permitted copy.'
        elif r.get('sparse_pages') or r['status']!='archived':
            reason = reason or 'Manual page and OCR reconciliation required.'
        queue.append(dict(id=key,package=r['package'],sha256=sha,
                          state='hold' if reason else 'pending',reason=reason,serving=False))
    old = []
    for row in inventory['staging']:
        w = watched[row['url']]
        old.append(dict(id=row['id'],snapshot=w['snapshot_id'],baseline=w['body_sha256'],
                        owner=w['owner'],review='pending'))
    leads = {r['url']:r['sha256'] for r in inventory['unapproved_candidates']}
    if not leads.items() <= {(r['url'],r.get('sha256')) for r in records.values()}:
        raise ValueError('Prior candidate evidence missing or changed.')
    if not set(watched) <= {r['url'] for r in records.values() if r.get('sha256')}:
        raise ValueError('Missing watched source capture.')
    return dict(staging_records=old,prior_leads_matched=len(leads),distinct_watched=len(watched),
                verified_by_package=Counter(r['package'] for r in queue if r['sha256']),
                distinct_hashes=len({r['sha256'] for r in queue if r['sha256']}),
                states=Counter(r['state'] for r in queue),approved=0,queue=queue)


if __name__=='__main__':
    print(json.dumps(verify(),indent=2))
