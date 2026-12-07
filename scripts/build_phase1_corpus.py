"""Build technically screened provisions from explicit official snapshots.

No draft, directory page, OCR guess, table flattening, or automatic claim of
current legal completeness is permitted in this release. No database mutation.
"""
import hashlib
import json
import re
import sys
from pathlib import Path

from bs4 import BeautifulSoup
from pypdf import PdfReader
from tokenizers import Tokenizer

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from backend.corpus_profiles import PHASE1_RELEASE, PHASE1_LIMITS
from backend.embeddings import CF_MODEL, CF_REVISION

OUT = ROOT / 'data/processed/phase1'
TOKENIZER = ROOT / 'data/models/bge-m3/5617a9f61b028005a4858fdac845db406aefb181'


def clean_page(text):
    # Footnotes in the chosen Act PDFs are separated by a wide blank rule.
    text = re.split(r'\n[ \t]{20,}\n(?=[ \t]*\d+\.[ \t]*(?:Ins\.|Subs\.|Omitted|The proviso|The words|Clause|Sub-clause|\d+-\d+-\d+))', text, maxsplit=1)[0]
    lines = []
    for line in text.splitlines():
        if re.match(r'^\s*(?:\d+\s*$|Patent Cooperation Treaty\s*$|P\s*atent Cooperation Treaty\s*$|Page \d+ of \d+\s*$)', line):
            continue
        if re.search(r'THE GAZETTE OF INDIA|भारत का|\[भाग|PART III—SEC|PART II—SEC', line):
            continue
        if re.match(r'^\s*\d+\.\s+(?:Ins\.|Subs\.|Omitted|The words|Clause|Sub-clause|Sub-section|Chapter|The Explanation)', line):
            continue
        lines.append(line.rstrip())
    return '\n'.join(lines).strip()


def read_pages(source, first, last, start=None, end=None):
    path = ROOT / source['path']
    if hashlib.sha256(path.read_bytes()).hexdigest() != source['sha256']:
        raise ValueError('Source hash changed: ' + source['id'])
    reader = PdfReader(path)
    parts, offsets = [], []
    size = 0
    for number in range(first, last + 1):
        text = clean_page(reader.pages[number - 1].extract_text() or '')
        offsets.append((size, number))
        parts.append(text)
        size += len(text) + 1
    text = '\n'.join(parts)
    begin = text.index(start) if start else 0
    finish = text.index(end, begin) if end else len(text)
    return text[begin:finish], [(offset - begin, page) for offset, page in offsets]


def page_at(offsets, position):
    return max((x for x in offsets if x[0] <= position), default=offsets[0])[1]


def sections(text, pattern, offsets, expected=None):
    markers = list(re.finditer(pattern, text, re.M))
    ids = [m.group(1) for m in markers]
    if len(ids) != len(set(ids)):
        raise ValueError('Duplicate provision markers: ' + str(ids))
    if expected is not None and set(ids) != {str(i) for i in expected}:
        raise ValueError('Provision count changed: ' + str(ids))
    for i, marker in enumerate(markers):
        end = markers[i + 1].start() if i + 1 < len(markers) else len(text)
        yield marker.group(1), text[marker.start():end].strip(), page_at(offsets, marker.start()), page_at(offsets, max(marker.start(), end - 1))


def split_provision(body, prefix, tokenizer, limit=950):
    """Sentence-aware windows, bounded using the pinned tokenizer including context."""
    body = ' '.join(body.split())
    words, start, result = body.split(), 0, []
    while start < len(words):
        end = min(start + 550, len(words))
        while len(tokenizer.encode(prefix + ' '.join(words[start:end])).ids) > limit:
            end -= 10
            if end <= start:
                raise ValueError('Provision/context cannot fit embedding input')
        if end < len(words):
            sentence_end = next((i for i in range(end, max(start + 60, end - 120), -1)
                                 if words[i - 1].endswith(('.', ';'))), None)
            if sentence_end:
                end = sentence_end
        piece = ' '.join(words[start:end])
        if len(piece) < 30:
            raise ValueError('Truncated short provision')
        result.append(piece)
        if end == len(words):
            break
        start = max(start + 1, end - 90)
    return result


def build():
    OUT.mkdir(parents=True, exist_ok=True)
    staged = json.loads((OUT / 'corpus.json').read_text(encoding='utf-8'))
    inventory = {s['id']: s for s in staged['sources']}
    base = json.loads((ROOT / 'deployment/corpus.json').read_text(encoding='utf-8'))
    # Load only tokenizer JSON. No model weights, Torch import or network access.
    tokenizer = Tokenizer.from_file(str(TOKENIZER / 'tokenizer.json'))
    sources = list(base['sources'])
    chunks = [{k: v for k, v in c.items() if k != 'embedding'} for c in base['chunks']]
    decisions = []

    def add(ident, title, topic, version, first, last, pattern, label,
            expected=None, start=None, end=None, omit=(), only=None):
        original = inventory[ident]
        source_id = ident + '-screened-v1'
        source = {k: original[k] for k in ('authority', 'url', 'jurisdiction', 'sha256', 'checked_on')}
        source.update(id=source_id, title=title, topic=topic, version=version + ' ' + PHASE1_LIMITS[topic],
                      review_status='technical_checked', active=True)
        text, offsets = read_pages(original, first, last, start, end)
        units = list(sections(text, pattern, offsets, expected))
        accepted, rejected = [], []
        for number, body, page_start, page_end in units:
            if len(' '.join(body.split())) < 40:
                rejected.append(number)  # Structural heading without substantive text.
                continue
            if number in {str(n) for n in omit} or (only is not None and number not in {str(n) for n in only}):
                rejected.append(number)
                continue
            if '\ufffd' in body or re.search(r'[\x00-\x08\x0b\x0c\x0e-\x1f]', body):
                raise ValueError('Encoding failure in ' + ident + ' ' + number)
            if len(re.findall(r'[\u0900-\u097f]', body)) > len(body) * .01:
                raise ValueError('Unreviewed mixed-language extraction in ' + ident + ' ' + number)
            locator = f'{label} {number} · PDF pages {page_start}–{page_end}'
            pieces = split_provision(body, title + '\n' + locator + '\n', tokenizer)
            for index, piece in enumerate(pieces, 1):
                chunks.append({'id': f'{source_id}-{number.lower()}-{index}', 'source_id': source_id,
                               'locator': locator + (f' · excerpt {index}/{len(pieces)}' if len(pieces) > 1 else ''),
                               'text': piece, 'parent_provision': f'{label} {number}',
                               'page_start': page_start, 'page_end': page_end})
            accepted.append(number)
        sources.append(source)
        decisions.append({'source_id': source_id, 'title': title, 'source_sha256': original['sha256'],
                          'pages_examined': [first, last], 'accepted_provisions': accepted,
                          'omitted_provisions': rejected, 'review': 'technical extraction screening; no independent legal review',
                          'version': source['version']})

    heading = r'^[ \t]*(?:\d+\[)?(\d{1,3}[A-Z]{0,2})\.[ \t]*(?=[A-Z\[])'
    add('phase1-dccb9293854ca3107c1b', 'Patents Act, 1970 · consolidation through 1 August 2024', 'patent',
        'Official consolidated snapshot through 1 August 2024.', 7, 66, heading, 'Section',
        start='1. Short title', omit=[3])  # Existing pinpoint Section 3 excerpts are retained.
    add('phase1-4f5b80e3d87f9abd4cfc', 'IP India · Guidelines for Examination of Ayush Related Inventions, 2025', 'patent',
        'Final guidelines 2025; explanatory guidance, not an independent statutory instrument.', 5, 14,
        r'^[ \t]*([123](?:\.[1-4])?)\.?[ \t]+(?!Section\b)(?=[A-Z])', 'Guideline',
        expected=['1', '2', '2.1', '2.2', '2.3', '3', '3.1', '3.2', '3.3', '3.4'], start='1. Introduction')
    add('phase1-pct-treaty', 'Patent Cooperation Treaty · complete article text', 'pct',
        'Treaty modified 3 October 2001.', 6, 53, r'^\s*Article\s+(\d+)\s*\n', 'Article',
        expected=range(1, 70), omit=[1, 3, 4, 11, 27, 33])
    add('phase1-5f5de99bea8321a5f45a', 'FSSAI · Ayurveda Aahara Regulations, 2022 · regulations 1–14', 'food',
        'Original notification 5 May 2022; English text; schedule tables excluded.', 15, 17,
        r'^[ \t]*(\d+)\.[ \t]*(?=[A-Z(])', 'Regulation', expected=range(1, 15),
        start='1.  (1)', end='\nSchedule A\n')
    add('phase1-nba-rules-2024', 'Biological Diversity Rules, 2024 · rule text excluding superseded Rule 19', 'biodiversity',
        'G.S.R. 665(E), 22 October 2024. Rule 19 excluded because replaced effective 1 November 2025.', 50, 61,
        heading, 'Rule', expected=range(1, 27), start='1. Short title', end='THE FIRST SCHEDULE', omit=[19])
    add('phase1-nba-amendment-rules-2025', 'Biological Diversity (Amendment) Rules, 2025 · substituted Rule 19', 'biodiversity',
        'G.S.R. 295(E), 6 May 2025; effective 1 November 2025. Substituted Rule 19 only.', 4, 4,
        heading, 'Rule', start='19. Procedure', end='3.         In the First Schedule', expected=[19])
    add('phase1-nba-abs-regulations-2025', 'Biological Diversity ABS Regulations, 2025 · selected text provisions', 'biodiversity',
        'Notification 29 April 2025. Regulations 3–6 contain tables or fee context and are excluded pending structured review.', 16, 22,
        r'^[ \t]*(\d+)\.[ \t]*(?!Up to|Above)(?=[A-Z])', 'Regulation', start='1. Short title', end='FORM A',
        only=[1, 2, 7, 8, 9, 10, 11, 12, 13, 14])

    # Preserve historical AYUSH scope instead of silently enabling stale licensing rules.
    decisions.append({'source_id': 'phase1-ayush-drugs-rules', 'decision': 'Only existing checked drug definitions retained. Historical licensing rules and medical tables quarantined.'})
    for chunk in chunks:
        chunk['origin_id'] = chunk['id']
        chunk['id'] += '-phase1-v1'
        source = next(s for s in sources if s['id'] == chunk['source_id'])
        text = source['title'] + '\n' + chunk['locator'] + '\n' + chunk['text']
        if len(tokenizer.encode(text).ids) > 1024:
            raise ValueError('Embedding would truncate: ' + chunk['id'])
    assert len({c['id'] for c in chunks}) == len(chunks)
    corpus = {'release': PHASE1_RELEASE, 'embedding_model': CF_MODEL, 'embedding_revision': CF_REVISION,
              'embedding_format': 'title-locator-body-v1', 'scope': PHASE1_LIMITS,
              'sources': sources, 'chunks': chunks}
    (OUT / 'screened-corpus.json').write_text(json.dumps(corpus, indent=2, ensure_ascii=False), encoding='utf-8')
    report = {'release': PHASE1_RELEASE, 'source_count': len(sources), 'passage_count': len(chunks),
              'model': CF_MODEL, 'revision': CF_REVISION, 'dimensions': 1024,
              'selection_decisions': decisions, 'legal_review': 'No independent legal review; explicit dated source scope only.',
              'remaining': 'OCR pages, tables, drafts, historical alternatives, trademark/GI/design and later amendment completeness remain quarantined.'}
    (ROOT / 'planning/phase1-screening-report.json').write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding='utf-8')
    print(f'Prepared {len(chunks)} screened passages from {len(sources)} sources. No index or activation changed.')


if __name__ == '__main__':
    build()
