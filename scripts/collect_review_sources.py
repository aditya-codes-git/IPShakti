"""Collect bytes and review leads. This command has no database or generation path."""
import argparse
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
import io
import json
from pathlib import Path
import re
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from backend.knowledge_models import digest, official_url
from backend.source_watch import fetch_official

ARCHIVE = ROOT/'data/processed/review-snapshots'


def extract(body, media, terms):
    from pypdf import PdfReader
    from bs4 import BeautifulSoup
    if media == 'application/pdf':
        pages = PdfReader(io.BytesIO(body)).pages
        texts = (page.extract_text() or '' for page in pages)
    else:
        texts = [BeautifulSoup(body,'html.parser').get_text(' ',strip=True)]
    hits, hashes, empty = {}, [], []
    for page, raw in enumerate(texts, 1):
        text = ' '.join(raw.split()).lower()
        hashes.append(digest(raw))
        if len(text) < 40:
            empty.append(page)
        for term in terms:
            if term in text:
                hits.setdefault(term,[]).append(page)
    return dict(pages=len(hashes), page_text_digest=digest(json.dumps(hashes)),
                sparse_pages=empty, page_leads={term:pages[:12] for term,pages in hits.items()})


def collect(item):
    from scripts.report_review_coverage import HOLDS
    result = {**item, 'review':'pending','serving':False}
    if item['id'] in HOLDS:
        result.update(review='hold', hold_reason=HOLDS[item['id']])
    try:
        url = official_url(item['url'])
        pin = item.get('expected_sha256')
        path = ARCHIVE/(pin or 'absent')
        if pin and not re.fullmatch('[0-9a-f]{64}',pin):
            raise ValueError('Invalid digest')
        if not path.exists() and item.get('local'):
            path = (ROOT/item['local']).resolve()
            if not path.is_relative_to(ROOT/'data') or not pin:
                raise ValueError('Unpinned local candidate')
        if path.is_file() and pin:
            body = path.read_bytes()
            media = 'application/pdf' if body.startswith(b'%PDF-') else 'text/html'
            result['origin'] = 'pinned_local'
        else:
            if item.get('document_path'):
                from bs4 import BeautifulSoup
                from urllib.parse import urlsplit
                # Resolve the issuer's temporary link on each run. Never persist query credentials.
                page,_,_ = fetch_official(url,timeout=35)
                urls = [a.get('href') or a.get('src') for a in BeautifulSoup(page,'html.parser').select('a[href],iframe[src]')]
                matches = [link for link in urls if link and urlsplit(link).hostname=='wipolex-res.wipo.int'
                           and urlsplit(link).path==item['document_path']]
                if not matches:
                    raise ValueError('Expected document link is missing.')
                url=official_url(matches[0])
            body,media,final = fetch_official(url,item['format']=='pdf',timeout=50)
            result.update(origin='official_fetch', final_url=final.split('?')[0])
        sha = digest(body)
        if pin and pin != sha:
            result.update(status='hash_changed', observed=sha)
            return result
        if item['format']=='pdf' and media != 'application/pdf':
            raise ValueError('Expected PDF')
        target = ARCHIVE/sha
        if not target.exists():
            target.write_bytes(body)
        if digest(target.read_bytes()) != sha:
            raise ValueError('Archive mismatch')
        result.update(sha256=sha, bytes=len(body), media_type=media, status='archived')
        result.update(extract(body,media,item['terms']))
        if not result['page_leads']:
            result['status']='inspect_identity_or_ocr'
    except Exception as exc:
        result.update(status='extraction_failed' if 'sha256' in result else 'capture_failed',
                      error=type(exc).__name__)
    return result


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('output',type=Path)
    parser.add_argument('--catalog',type=Path,default=ROOT/'deployment/review-sources.json')
    args = parser.parse_args()
    ARCHIVE.mkdir(exist_ok=True,parents=True)
    items=json.loads(args.catalog.read_bytes())
    if len({item['id'] for item in items}) != len(items):
        raise ValueError('Duplicate source key')
    with args.output.open('x',encoding='utf8') as output, ThreadPoolExecutor(max_workers=3) as pool:
        rows=[]
        for row in pool.map(collect,items):
            print(row['id'],row['status'],flush=True)
            rows.append(row)
        json.dump(dict(checked_at=datetime.now(timezone.utc).isoformat(),sources=rows,
                       approved=0, published=0),output,indent=2,ensure_ascii=False)
        output.write('\n')
    if any(row['status']!='archived' for row in rows):
        raise SystemExit(1)


if __name__=='__main__':
    main()
