"""Collect official knowledge into a reproducible, reviewable staging corpus.

Never changes .env, the production corpus, or database rows. Downloads are cached;
page locators, hashes, extraction failures and legal currency remain explicit.
"""
import argparse
import hashlib
import json
import re
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urljoin, urlparse

import httpx
from bs4 import BeautifulSoup
from pypdf import PdfReader

ROOT = Path(__file__).resolve().parents[1]
CACHE = ROOT / 'data/phase1/raw'
OUTPUT = ROOT / 'data/processed/phase1'
SEEDS = [
    ('patent', 'IP India', 'https://ipindia.gov.in/resource/patents-resources-act'),
    ('patent', 'IP India', 'https://ipindia.gov.in/resource/patents-resources-rules'),
    ('patent', 'IP India', 'https://ipindia.gov.in/resource/patents-resources-guidelines'),
    ('patent', 'IP India', 'https://ipindia.gov.in/resource/patents-resources-manuals'),
    ('patent', 'IP India', 'https://ipindia.gov.in/basics-of-patents'),
    ('patent', 'IP India', 'https://ipindia.gov.in/page-content/filing-process-1'),
    ('trademark', 'IP India', 'https://ipindia.gov.in/trade-marks-resources-act'),
    ('trademark', 'IP India', 'https://ipindia.gov.in/trade-marks-resources-rules'),
    ('trademark', 'IP India', 'https://ipindia.gov.in/page-content/basics-of-trademarks'),
    ('trademark', 'IP India', 'https://ipindia.gov.in/application-workflow/trademark-filing-process'),
    ('gi', 'IP India', 'https://ipindia.gov.in/geographical-indications-resources-rules'),
    ('gi', 'IP India', 'https://ipindia.gov.in/page-content/application-filing-guidelines-1'),
    ('design', 'IP India', 'https://ipindia.gov.in/designs-resources-act'),
    ('design', 'IP India', 'https://ipindia.gov.in/designs-resources-rules'),
    ('pct', 'WIPO', 'https://www.wipo.int/en/web/pct-system/faqs/faqs'),
    ('biodiversity', 'National Biodiversity Authority', 'https://www.nbaindia.nic.in/about-us/faqs?page=0'),
    ('biodiversity', 'National Biodiversity Authority', 'https://www.nbaindia.nic.in/index.php/acts-and-rules/rules'),
    ('food', 'FSSAI', 'https://fssai.gov.in/food-law/regulations'),
    ('food', 'FSSAI', 'https://www.fssai.gov.in/upload/advisories/2025/07/68835f872eaf4Order%20dated%2025-07-2025%20enclosing%20Ayurveda%20Aahara.pdf'),
    ('food', 'FSSAI', 'https://www.fssai.gov.in/upload/notifications/2022/05/62789a20b54bdGazette_Notification_Ayurveda_Aahara_09_05_2022.pdf'),
    ('food', 'FSSAI', 'https://stg-old.fssai.gov.in/upload/notifications/2022/05/62789a20b54bdGazette_Notification_Ayurveda_Aahara_09_05_2022.pdf'),
    ('food', 'FSSAI', 'https://stg-old.fssai.gov.in/upload/notifications/2020/12/5fd87c6a0f6adGazette_Notification_Labelling_Display_14_12_2020.pdf'),
    ('food', 'FSSAI', 'https://stg-old.fssai.gov.in/upload/uploadfiles/files/Gazette_Notification_Advertising_Claims_27_11_2018.pdf'),
    ('food', 'FSSAI', 'https://stg-old.fssai.gov.in/upload/uploadfiles/files/Licensing_Regulations.pdf'),
    ('food', 'FSSAI', 'https://stg-old.fssai.gov.in/upload/uploadfiles/files/Nutraceuticals_Regulations.pdf'),
]
OFFICIAL = {'ipindia.gov.in', 'wipo.int', 'nbaindia.nic.in', 'fssai.gov.in',
            'ayush.gov.in', 'cdsco.gov.in', 'wto.org', 'meity.gov.in'}


def allowed(url):
    parsed = urlparse(url)
    return parsed.scheme == 'https' and any(
        parsed.hostname == host or (parsed.hostname or '').endswith('.' + host)
        for host in OFFICIAL)


def digest(body):
    return hashlib.sha256(body).hexdigest()


def split_text(text, max_chars=2200, overlap=250):
    """Character-bounded windows preserve Unicode and page provenance.

    Embedding must additionally enforce the embedding model's tokenizer limit.
    These windows are extraction candidates, never an automatic approval gate.
    """
    text = re.sub(r'\s+', ' ', text).strip()
    start = 0
    while start < len(text):
        end = min(start + max_chars, len(text))
        if end < len(text):
            boundary = text.rfind(' ', start + max_chars // 2, end)
            if boundary > start:
                end = boundary
        piece = text[start:end].strip()
        if piece:
            yield piece
        if end == len(text):
            break
        start = max(start + 1, end - overlap)


def html_content(raw):
    soup = BeautifulSoup(raw, 'html.parser')
    main = soup.find('main') or soup.find('article')
    if main is None:
        # Never index a whole government site's navigation as legal evidence.
        main = soup.select_one('.block-system-main-block, .field--name-body, .journal-content-article, #content')
    if main is None:
        raise ValueError('No bounded content container; manual extraction required')
    links = [(a.get_text(' ', strip=True), a.get('href')) for a in main.select('a[href]')]
    for tag in main.select('script, style, nav, header, footer, aside, form, button'):
        tag.decompose()
    return soup.title.get_text(' ', strip=True) if soup.title else '', main.get_text(' ', strip=True), links


def extract_pdf(path):
    extraction_path = OUTPUT / ('pages-' + digest(path.read_bytes()) + '.json')
    if extraction_path.exists():
        return json.loads(extraction_path.read_text(encoding='utf-8'))
    reader = PdfReader(path)
    pages = []
    for number, page in enumerate(reader.pages, 1):
        try:
            text = page.extract_text() or ''
            status = 'needs_ocr' if len(text.strip()) < 60 else 'extracted'
            if '\ufffd' in text:
                status = 'encoding_review'
            pages.append({'page': number, 'text': text, 'status': status})
        except Exception as exc:
            pages.append({'page': number, 'text': '', 'status': 'extraction_failed', 'error_type': type(exc).__name__})
    extraction_path.write_text(json.dumps(pages, ensure_ascii=False), encoding='utf-8')
    return pages


def collect(offline=False, max_pdfs=60, extend_topics=None):
    CACHE.mkdir(parents=True, exist_ok=True)
    OUTPUT.mkdir(parents=True, exist_ok=True)
    checked = datetime.now(timezone.utc).date().isoformat()
    sources, chunks, failures, seen_hashes = [], [], [], set()
    if extend_topics:
        previous = json.loads((OUTPUT / 'corpus.json').read_text(encoding='utf-8'))
        previous_report = json.loads((ROOT / 'planning/phase1-collection-report.json').read_text(encoding='utf-8'))
        sources, chunks = previous['sources'], previous['chunks']
        seen_hashes = {s['sha256'] for s in sources}
        failures = [f for f in previous_report['failures'] if f['url'] not in {s[2] for s in SEEDS if s[0] in extend_topics}]

    def add(source, pages):
        if source['sha256'] in seen_hashes:
            return
        seen_hashes.add(source['sha256'])
        source.update(review_status='pending', active=False, legal_review_status='unreviewed')
        source['pages'] = [{k: v for k, v in p.items() if k != 'text'} for p in pages]
        for page in pages:
            if page['status'] != 'extracted':
                continue
            for i, text in enumerate(split_text(page['text']), 1):
                if len(text) < 60:
                    continue
                chunks.append({'id': f"{source['id']}-p{page['page']}-{i}",
                               'source_id': source['id'], 'locator': f"PDF page {page['page']}" if source['kind'] == 'pdf' else f"Web content · part {i}",
                               'text': text, 'review_status': 'pending'})
        source['chunk_count'] = sum(c['source_id'] == source['id'] for c in chunks)
        sources.append(source)
        print('EXTRACTED', source['id'], source['chunk_count'], flush=True)

    manifest = json.loads((ROOT / 'data/bootstrap/manifest.json').read_text(encoding='utf-8'))
    for row in manifest:
        if extend_topics:
            continue
        path = ROOT / 'data/bootstrap' / (row['id'] + '.pdf')
        if not path.exists():
            failures.append({'url': row['url'], 'status': 'bootstrap_missing'})
            continue
        raw = path.read_bytes()
        if digest(raw) != row['sha256']:
            raise ValueError('Bootstrap checksum mismatch: ' + row['id'])
        topic, authority = ('ayush', 'Ministry of Ayush')
        for prefix, pair in {'nba': ('biodiversity', 'National Biodiversity Authority'),
                             'pct': ('pct', 'WIPO'), 'trips': ('international_ip', 'WTO'),
                             'fssai': ('food', 'FSSAI'), 'cdsco': ('drug', 'CDSCO'),
                             'dpdp': ('privacy', 'MeitY')}.items():
            if row['id'].startswith(prefix):
                topic, authority = pair
        add({'id': 'phase1-' + row['id'], 'title': row['id'].replace('-', ' '),
             'url': row['url'], 'topic': topic, 'authority': authority, 'kind': 'pdf',
             'sha256': digest(raw), 'path': path.relative_to(ROOT).as_posix(),
             'checked_on': row['checked_on'], 'currency_status': row['currency_status'],
             'jurisdiction': 'International' if topic in ('pct', 'international_ip') else 'India'}, extract_pdf(path))

    queue = [s for s in SEEDS if not extend_topics or s[0] in extend_topics]
    visited, pdf_count = set(), 0
    discovered_titles = {}
    with httpx.Client(timeout=30, follow_redirects=True, headers={'User-Agent': 'IPShakti official-document research/1.0'}) as client:
        while queue:
            topic, authority, url = queue.pop(0)
            if url in visited or not allowed(url):
                continue
            visited.add(url)
            key = digest(url.encode())[:20]
            meta_path = CACHE / (key + '.json')
            raw_path = CACHE / (key + '.bin')
            try:
                if raw_path.exists() and meta_path.exists():
                    meta = json.loads(meta_path.read_text(encoding='utf-8'))
                    raw = raw_path.read_bytes()
                    if digest(raw) != meta['sha256']:
                        raise ValueError('Cached source checksum mismatch')
                elif offline:
                    failures.append({'url': url, 'status': 'not_cached'})
                    continue
                else:
                    # A redirect is followed only within the explicit official allowlist.
                    target = url
                    for _ in range(8):
                        response = client.get(target, follow_redirects=False)
                        if response.is_redirect:
                            target = urljoin(target, response.headers['location'])
                            if not allowed(target):
                                raise ValueError('Non-allowlisted redirect')
                        else:
                            break
                    response.raise_for_status()
                    raw = response.content
                    if len(raw) > 35_000_000:
                        raise ValueError('Source exceeds collection file size boundary')
                    meta = {'url': url, 'resolved_url': str(response.url), 'sha256': digest(raw), 'checked_on': checked}
                    raw_path.write_bytes(raw)
                    meta_path.write_text(json.dumps(meta, indent=2), encoding='utf-8')
                source = {'id': 'phase1-' + key, 'title': discovered_titles.get(url) or urlparse(url).path.rsplit('/', 1)[-1],
                          'topic': topic, 'authority': authority, 'path': raw_path.relative_to(ROOT).as_posix(),
                          'jurisdiction': 'International' if topic == 'pct' else 'India',
                          'currency_status': 'amendment_and_commencement_check_required', **meta}
                if raw.startswith(b'%PDF'):
                    pdf_count += 1
                    source['kind'] = 'pdf'
                    add(source, extract_pdf(raw_path))
                else:
                    title, text, links = html_content(raw)
                    if len(text.strip()) < 100:
                        raise ValueError('Empty or challenge HTML')
                    source.update(title=title, kind='html')
                    add(source, [{'page': 1, 'text': text, 'status': 'extracted'}])
                    if url in {s[2] for s in SEEDS}:
                        for label, href in links:
                            linked = urljoin(url, href).split('#')[0]
                            if allowed(linked) and re.search(r'\.pdf(?:\?|$)', linked, re.I):
                                discovered_titles.setdefault(linked, label)
                                if pdf_count + sum('.pdf' in q[2].lower() for q in queue) < max_pdfs:
                                    queue.append((topic, authority, linked))
            except Exception as exc:
                failures.append({'url': url, 'status': 'failed', 'error_type': type(exc).__name__})
                print('FAILED', url, type(exc).__name__, flush=True)
    corpus = {'release': 'ipshakti-phase1-staging-' + checked, 'status': 'staging_not_active',
              'sources': sources, 'chunks': chunks}
    (OUTPUT / 'corpus.json').write_text(json.dumps(corpus, ensure_ascii=False, indent=2), encoding='utf-8')
    report = {'release': corpus['release'], 'status': corpus['status'],
              'documents': len(sources), 'passages': len(chunks),
              'pdf_pages': sum(len(s['pages']) for s in sources if s['kind'] == 'pdf'),
              'pages_needing_attention': sum(p['status'] != 'extracted' for s in sources for p in s['pages']),
              'text_bytes': sum(len(c['text'].encode()) for c in chunks),
              'raw_vector_bytes_estimate': len(chunks) * 4104,
              'storage_note': 'Raw vectors only; text, indexes and database overhead are additional.',
              'topics': {t: sum(s['chunk_count'] for s in sources if s['topic'] == t) for t in sorted({s['topic'] for s in sources})},
              'failures': failures, 'sources': sources}
    (ROOT / 'planning/phase1-collection-report.json').write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding='utf-8')
    print(json.dumps({k: v for k, v in report.items() if k not in ('sources', 'failures')}, indent=2))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--offline', action='store_true')
    parser.add_argument('--max-pdfs', type=int, default=60)
    parser.add_argument('--extend-topics', nargs='+', help='Append selected topic acquisitions to an existing staging corpus; skip bootstrap re-extraction')
    args = parser.parse_args()
    collect(args.offline, args.max_pdfs, args.extend_topics)
