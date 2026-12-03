"""Add narrowly scoped, provenance-checked official excerpts to the base corpus.

Run after fetch_corpus.py. PDF passages are manually transcribed from the cited
pages; only whitespace/typographic quotation marks are normalized. Never treat
the 2016 AYUSH compilation as a complete current-law consolidation.
"""
import hashlib
import json
import re
from pathlib import Path

import httpx
from bs4 import BeautifulSoup

ROOT = Path(__file__).resolve().parents[1]
PDF_CHECKSUMS = {
    'ayush-drug-definitions': '45dc5c0e80906bd38c959cf63ffd92290bf3eb8f4835ece2d0c5bb9c8cba2edd',
    'fssai-aahara-definition': '2f80cb3525007fb86f47a522eb041fd177c35e0ecb837c23d5c44243d4da88da',
}


def main():
    path = ROOT / 'data/processed/corpus.json'
    corpus = json.loads(path.read_text(encoding='utf-8'))
    additions = [
        {
            'id': 'ayush-drug-definitions', 'authority': 'Ministry of Ayush',
            'title': 'AYUSH · Drugs and Cosmetics Act, 1940 · selected definitions',
            'url': 'https://ayush.gov.in/assets/pdf/quality_standards/Drugs-and-Cosmetics-Act-Rules.pdf',
            'topic': 'ayush', 'version': 'Compilation through 31 December 2016; definitions only, not current licensing guidance',
            'file': 'data/bootstrap/ayush-drugs-rules.pdf',
            'passages': [
                ('ayush-3-a', 'Section 3(a) · PDF page 6',
                 '(a) "Ayurvedic, Siddha or Unani drug" includes all medicines intended for internal or external use for or in the diagnosis, treatment, mitigation or prevention of disease or disorder in human beings or animals, and manufactured exclusively in accordance with the formulae described in, the authoritative books of Ayurvedic, Siddha and Unani Tibb systems of medicine, specified in the First Schedule;'),
                ('ayush-3-h', 'Section 3(h)(i) · PDF page 8',
                 '(h) "patent or proprietary medicine" means,— (i) in relation to Ayurvedic, Siddha or Unani Tibb systems of medicine all formulations containing only such ingredients mentioned in the formulae described in the authoritative books of Ayurveda, Siddha or Unani Tibb systems of medicine specified in the First Schedule, but does not include a medicine which is administered by parenteral route and also a formulation included in the authoritative books as specified in clause (a);'),
            ],
        },
        {
            'id': 'fssai-aahara-definition', 'authority': 'FSSAI',
            'title': 'FSSAI · Ayurveda Aahara order · selected definition',
            'url': 'https://www.fssai.gov.in/upload/advisories/2025/09/68b67efa6f47520250902103601289.pdf',
            'topic': 'food', 'version': 'Order dated 1 September 2025; paragraph (b) only; scanned page visually checked',
            'file': 'data/bootstrap/fssai-ayurveda-licensing-2025.pdf',
            'passages': [
                ('fssai-aahara-b', 'Order paragraph (b) · PDF page 1',
                 '(b) Definition: "Ayurveda Aahara" means a food prepared in accordance with the recipes or ingredients or processes as per method described in the authoritative books of Ayurveda listed under \'Schedule A\' of these regulations including products which have other botanical ingredients in accordance with the concept of Ayurveda Aahara but does not include Ayurvedic drugs or proprietary Ayurvedic medicines and medicinal products, cosmetics, narcotic or psychotropic substances, herbs listed under Schedule E-1 of Drug and Cosmetics Act, 1940 and the Drug and Cosmetics Rules, 1945, metals based Ayurvedic drugs or medicines, bhasma or pishti and any other ingredients notified by the Authority from time to time.'),
            ],
        },
    ]
    url = 'https://www.nbaindia.nic.in/about-us/faqs?page=0'
    response = httpx.get(url, follow_redirects=True, timeout=45)
    response.raise_for_status()
    (ROOT / 'data/raw/nba-faq.html').write_bytes(response.content)
    soup = BeautifulSoup(response.content, 'html.parser')
    for tag in soup(['script', 'style', 'nav', 'header', 'footer']):
        tag.decompose()
    text = ' '.join(soup.get_text(' ', strip=True).split())
    start = text.index('In compliance with our obligations under CBD,')
    end = re.search(r'3\.\s*Has India', text[start:])
    if not end:
        raise ValueError('NBA FAQ structure changed; inspect extraction.')
    objectives = text[start:start + end.start()].strip()
    if 'fair and equitable sharing' not in objectives or len(objectives) > 1000:
        raise ValueError('NBA objective extraction needs review.')
    additions.append({
        'id': 'nba-biodiversity-faq', 'authority': 'National Biodiversity Authority',
        'title': 'NBA · Biodiversity FAQ · core objectives', 'url': url,
        'topic': 'biodiversity', 'version': 'Official FAQ snapshot 3 December 2026; FAQ 2 only, not approval or exemption advice',
        'file': 'data/raw/nba-faq.html',
        'passages': [('nba-faq-objectives', 'FAQ 2 · Why was the Biological Diversity Act enacted?', objectives)],
    })
    ids = {s['id'] for s in additions}
    corpus['sources'] = [s for s in corpus['sources'] if s['id'] not in ids]
    corpus['chunks'] = [c for c in corpus['chunks'] if c['source_id'] not in ids]
    for item in additions:
        passages = item.pop('passages')
        file = ROOT / item.pop('file')
        checksum = hashlib.sha256(file.read_bytes()).hexdigest()
        if item['id'] in PDF_CHECKSUMS and checksum != PDF_CHECKSUMS[item['id']]:
            raise ValueError('PDF changed; visually review its transcription before activation.')
        corpus['sources'].append({**item, 'jurisdiction': 'India', 'checked_on': '2026-12-03',
                                  'review_status': 'technical_checked', 'active': True,
                                  'sha256': checksum})
        corpus['chunks'].extend({'id': ident, 'source_id': item['id'], 'locator': locator, 'text': body}
                                for ident, locator, body in passages)
    for source in corpus['sources']:
        source.setdefault('authority', 'IP India' if source['topic'] == 'patent' else 'WIPO')
    corpus['scope'] = 'Selected patent/PCT provisions, AYUSH definitions, FSSAI Ayurveda Aahara definition and NBA objectives. Dated snapshots; no independent legal review, complete amendment coverage or eligibility decisions.'
    path.write_text(json.dumps(corpus, indent=2, ensure_ascii=False), encoding='utf-8')
    print(f"Prepared {len(corpus['sources'])} documents from {len({s['authority'] for s in corpus['sources']})} authorities, {len(corpus['chunks'])} passages.")


if __name__ == '__main__':
    main()
