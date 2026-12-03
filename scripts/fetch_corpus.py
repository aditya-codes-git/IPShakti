"""Acquire a narrow, auditable source snapshot. No bulk crawl or secret access."""
import hashlib
import json
import re
import sys
from pathlib import Path

import httpx
from bs4 import BeautifulSoup
from pypdf import PdfReader

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
RAW = ROOT / 'data' / 'raw'
OUT = ROOT / 'data' / 'processed'
CHECKED_ON = '2026-12-03'


def main():
    RAW.mkdir(parents=True, exist_ok=True)
    OUT.mkdir(parents=True, exist_ok=True)
    url = 'https://ipindia.gov.in/acts/patent-act-1970/section-3'
    response = httpx.get(url, follow_redirects=True, timeout=45, headers={'User-Agent': 'IPShakti POC source collection'})
    response.raise_for_status()
    raw = response.content
    (RAW / 'ipindia-section-3.html').write_bytes(raw)
    soup = BeautifulSoup(raw, 'html.parser')
    for tag in soup(['script', 'style', 'nav', 'header', 'footer']):
        tag.decompose()
    text = soup.get_text(' ', strip=True)
    text = ' '.join(text.split())
    # Locate body text rather than indexing the large duplicated navigation menus.
    begin = text.find('(a) an invention')
    end_marker = 'known properties of traditionally known component or components.'
    end = text.find(end_marker, begin)
    if begin < 0 or end < begin:
        raise ValueError('Official page structure changed; inspect manually before indexing.')
    section = text[begin:end + len(end_marker)]
    (RAW / 'ipindia-section-3-extracted.txt').write_text(section, encoding='utf-8')
    markers = list(re.finditer(r'\(([a-p])\)\s', section))
    selected = {'a', 'd', 'e', 'i', 'j', 'p'}
    chunks = []
    for i, match in enumerate(markers):
        letter = match.group(1)
        if letter not in selected:
            continue
        finish = markers[i + 1].start() if i + 1 < len(markers) else len(section)
        chunks.append({'id': f'patents-3-{letter}', 'source_id': 'ipindia-patents-section-3',
                       'locator': f'Section 3({letter})', 'text': section[match.start():finish].strip()})
    if {c['id'] for c in chunks} != {f'patents-3-{x}' for x in selected}:
        raise ValueError('Expected patent provisions were not extracted exactly once.')
    sources = [{'id': 'ipindia-patents-section-3', 'title': 'Patents Act, 1970 · What are not inventions',
                'url': url, 'jurisdiction': 'India', 'topic': 'patent', 'version': f'Official web snapshot {CHECKED_ON}',
                'checked_on': CHECKED_ON, 'review_status': 'technical_checked', 'active': True,
                'sha256': hashlib.sha256(raw).hexdigest()}]

    pdf = ROOT / 'data' / 'bootstrap' / 'pct-treaty.pdf'
    reader = PdfReader(pdf)
    # Skip cover and table of contents. Actual treaty text begins on PDF page 6.
    pages = []
    for page in reader.pages[5:]:
        page_text = page.extract_text() or ''
        page_text = re.sub(r'(?m)^Patent Cooperation Treaty\s*$', '', page_text)
        page_text = re.sub(r'(?m)^\s*\d+\s*$', '', page_text)
        pages.append(page_text)
    treaty = '\n'.join(pages)
    markers = list(re.finditer(r'(?m)^\s*Article\s+(\d+)\s*\n', treaty))
    selected_articles = {1, 3, 4, 11, 27, 33}
    for i, match in enumerate(markers):
        number = int(match.group(1))
        if number not in selected_articles:
            continue
        finish = markers[i + 1].start() if i + 1 < len(markers) else len(treaty)
        body = ' '.join(treaty[match.start():finish].split())
        # Preserve a long article whole; embedder's truncation is rejected in preparation if exceeded.
        chunks.append({'id': f'pct-article-{number}', 'source_id': 'wipo-pct-treaty',
                       'locator': f'Article {number}', 'text': body})
    if len([c for c in chunks if c['source_id'] == 'wipo-pct-treaty']) != len(selected_articles):
        raise ValueError('Treaty article extraction needs inspection.')
    sources.append({'id': 'wipo-pct-treaty', 'title': 'Patent Cooperation Treaty',
                    'url': 'https://www.wipo.int/documents/d/pct-system/docs-en-texts-pct.pdf',
                    'jurisdiction': 'International', 'topic': 'pct',
                    'version': 'Treaty modified 3 October 2001; checked 3 December 2026',
                    'checked_on': CHECKED_ON, 'review_status': 'technical_checked', 'active': True,
                    'sha256': hashlib.sha256(pdf.read_bytes()).hexdigest()})

    faq_url = 'https://www.wipo.int/en/web/pct-system/faqs/faqs'
    faq_response = httpx.get(faq_url, follow_redirects=True, timeout=45)
    faq_response.raise_for_status()
    (RAW / 'wipo-pct-faq.html').write_bytes(faq_response.content)
    faq_soup = BeautifulSoup(faq_response.content, 'html.parser')
    for tag in faq_soup(['script', 'style', 'nav', 'header', 'footer']):
        tag.decompose()
    faq_text = ' '.join(faq_soup.get_text(' ', strip=True).split())
    begin = faq_text.find('The PCT is an international treaty')
    end = faq_text.find('The PCT procedure includes:', begin)
    if begin < 0 or end < begin:
        raise ValueError('WIPO FAQ structure changed; inspect before indexing.')
    faq_passage = faq_text[begin:end].strip()
    if 'The granting of patents remains under the control of the national or regional patent Offices' not in faq_passage:
        raise ValueError('Required WIPO grant-versus-filing explanation was not found.')
    chunks.append({'id': 'pct-faq-1', 'source_id': 'wipo-pct-faq', 'locator': 'FAQ 1 · What is the PCT?', 'text': faq_passage})
    sources.append({'id': 'wipo-pct-faq', 'title': 'WIPO PCT FAQs · official explanatory guidance',
                    'url': faq_url, 'jurisdiction': 'International', 'topic': 'pct',
                    'version': 'FAQ updated August 2026; checked 3 December 2026',
                    'checked_on': CHECKED_ON, 'review_status': 'technical_checked', 'active': True,
                    'sha256': hashlib.sha256(faq_response.content).hexdigest()})
    payload = {'release': 'ipshakti-poc-2026-12-03', 'scope': 'Explanations of selected provisions only; no independent legal review or full amendment coverage.',
               'sources': sources, 'chunks': chunks}
    (OUT / 'corpus.json').write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding='utf-8')
    print(f'Prepared {len(chunks)} source passages from {len(sources)} official documents. Inspect before embedding.')
    for c in chunks:
        print(c['id'], len(c['text']), c['text'][:100])


if __name__ == '__main__':
    main()
