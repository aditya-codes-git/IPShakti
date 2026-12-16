"""Prepare local official-source review packets; never index or approve evidence.

Uses existing archived PDFs. --fetch-official additionally caches the CDSCO Act
from an allowlisted official URL. Full pages and adjacent context are preserved.
"""
import argparse
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import re
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from backend.knowledge_models import official_url

ACT_URL = 'https://cdsco.gov.in/opencms/resources/UploadCDSCOWeb/2022/acts_and_rules/Drugs%20and%20Cosmetics%20Act%2C%201940.pdf'


def fetch_pdf(url, destination):
    import httpx
    url = official_url(url)
    if destination.exists():
        return
    with httpx.Client(timeout=40) as client:
        for _ in range(6):
            response = client.get(url, follow_redirects=False)
            if response.is_redirect:
                url = official_url(str(response.url.join(response.headers['location'])))
                continue
            response.raise_for_status()
            body = response.content
            if len(body) > 35_000_000 or not body.startswith(b'%PDF'):
                raise ValueError('Official response is not an allowed-size PDF.')
            destination.write_bytes(body)
            return
    raise ValueError('Official source exceeded redirect limit.')


def packet(path, url, authority, ranges, patterns, *, table_review=False, historical=False):
    from pypdf import PdfReader
    raw = path.read_bytes()
    reader = PdfReader(path)
    matches = []
    for start,end in ranges:
        for number in range(start, min(end, len(reader.pages))+1):
            text = reader.pages[number-1].extract_text() or ''
            found = [label for label,pattern in patterns.items() if re.search(pattern,text,re.I)]
            if found:
                matches.append((number,found))
    selected = sorted({p for number,_ in matches for p in range(max(1,number-1),min(len(reader.pages),number+1)+1)})
    pages = [{'page':number,'text':reader.pages[number-1].extract_text() or ''} for number in selected]
    return {'authority':authority, 'url':official_url(url), 'path':path.relative_to(ROOT).as_posix(),
        'sha256':hashlib.sha256(raw).hexdigest(), 'page_count':len(reader.pages),
        'matching_pages':[{'page':number,'concepts':found} for number,found in matches], 'pages':pages,
        'review_state':'unreviewed', 'active_answer_evidence':False,
        'legal_currency':'historical_compilation_not_current_alone' if historical else 'amendments_and_effective_dates_unverified',
        'required_checks':['Exact provision boundaries, amendments, commencement and cross-references',
            'Independent category interpretation and preservation of exceptions'] +
            (['Compare every table cell, continuation and footnote against the original PDF'] if table_review else []),
        'extraction_boundary':'Full matched pages plus adjacent pages; not approved provision spans.'}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--fetch-official',action='store_true')
    args = parser.parse_args()
    cache = ROOT/'data/processed/category-sources'
    cache.mkdir(exist_ok=True,parents=True)
    output = ROOT/'planning/category-assessment'
    output.mkdir(exist_ok=True,parents=True)
    report = {'prepared_at':datetime.now(timezone.utc).isoformat(),
        'publication':'None. Local review candidates only; no database connection or model calls.', 'sources':[], 'failures':[]}
    act = cache/'cdsco-drugs-cosmetics-act.pdf'
    if args.fetch_official:
        try:
            fetch_pdf(ACT_URL,act)
        except Exception as error:
            report['failures'].append({'url':ACT_URL,'error_type':type(error).__name__})
    manifest = json.loads((ROOT/'data/bootstrap/manifest.json').read_text(encoding='utf-8'))
    ayush = next(row for row in manifest if row['id']=='ayush-drugs-rules')
    ndct = next(row for row in manifest if row['id']=='cdsco-ndct-consolidation')
    specs = [
        (act, ACT_URL,'CDSCO',[(1,9)], {'cosmetic_definition':r'\(\s*aaa\s*\).*cosmetic',
            'drug_definition':r'\(\s*a\s*\).*Ayurvedic', 'proprietary_definition':r'patent or proprietary'}),
        (ROOT/'data/bootstrap/ayush-drugs-rules.pdf',ayush['url'],'Ministry of Ayush',[(180,186)],
            {'licensing_safety_effectiveness':r'158\s*[-.(]*\s*B\b|evidence of effectiveness|patent or proprietary'}),
        (ROOT/'data/bootstrap/cdsco-ndct-consolidation.pdf',ndct['url'],'CDSCO',[(1,14)],
            {'phytopharmaceutical':r'phytopharmaceutical', 'new_drug_definition':r'[“"]new drug[”"]'}),
    ]
    for path,url,authority,ranges,patterns in specs:
        if not path.exists():
            report['failures'].append({'url':url,'error_type':'MissingLocalOriginal'})
            continue
        try:
            report['sources'].append(packet(path,url,authority,ranges,patterns,
                table_review=authority=='Ministry of Ayush',historical=authority=='Ministry of Ayush'))
        except Exception as error:
            report['failures'].append({'url':url,'error_type':type(error).__name__})
    report['review_pages']=sum(len(source['pages']) for source in report['sources'])
    (output/'source-review-packet.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    print(json.dumps({'sources':len(report['sources']),'review_pages':report['review_pages'],
        'failures':report['failures'],'published_passages':0}),flush=True)


if __name__=='__main__':
    main()
