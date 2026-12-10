"""Build and optionally register the July 2025 FSSAI scan as unreviewed evidence.

Run OCR locally first. This command never embeds, approves, activates or changes
the serving corpus. Missing pages, duplicate recipes and incomplete continuations
fail closed. Publication remains the existing reviewer-authorized operation.
"""
import argparse
import json
from pathlib import Path
import re
import sys
import unicodedata

from pypdf import PdfReader

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from backend.knowledge_models import Cell, StructuredTable, digest, identity

URL = 'https://www.fssai.gov.in/upload/advisories/2025/07/68835f872eaf4Order%20dated%2025-07-2025%20enclosing%20Ayurveda%20Aahara.pdf'
PDF_SHA = '498d6f579357e7bb8e8d7b9f7741db5863f6eea8d29ffd559ff9add7d32d7edc'
TITLE = 'FSSAI · Category A Ayurveda Aahara recipes · order dated 25 July 2025'
# Checked against the rendered original, page 159. OCR dropped the decimal point.
ID_CORRECTIONS = {159: ('223', '22.3')}
CONTINUATIONS = {31: [32], 73: [74], 75: [76], 96: [97], 139: [140]}


def recipe_id(value):
    major, minor = value.split('.')
    return f'{int(major):02}.{int(minor)}'


def bounds(line):
    words = line['words']
    return (min(w['x'] for w in words), min(w['y'] for w in words),
            max(w['x']+w['width'] for w in words), max(w['y']+w['height'] for w in words))


def visual_rows(page):
    """Preserve horizontal proximity without guessing ingredient/quantity pairs."""
    rows = []
    for line in sorted(page['lines'], key=lambda line: (bounds(line)[1], bounds(line)[0])):
        box = bounds(line)
        if not rows or abs(box[1]-rows[-1][0]) > 12:
            rows.append((box[1], []))
        rows[-1][1].append(line)
    return [sorted(lines, key=lambda line: bounds(line)[0]) for _, lines in rows]


def reading_lines(page):
    return [' | '.join(line['text'] for line in lines) for lines in visual_rows(page)]


def index_ids(pages):
    result = []
    for number in range(3, 11):
        for line in pages[number]['lines']:
            if re.fullmatch(r'\d{1,2}\.\d{1,2}', line['text'].strip()):
                result.append(recipe_id(line['text'].strip()))
    if len(result) != 91 or len(set(result)) != 91:
        raise ValueError('The 91-entry index requires reinspection; do not guess missing entries.')
    return set(result)


def recipe_header(page):
    if page['page'] <= 10 or not re.search(r'Ingredients', page['text'], re.I):
        return None
    for line in page['lines']:
        x, y, _, _ = bounds(line)
        if x < page['width']*.30 or y > page['height']*.40:
            continue
        text = line['text']
        match = re.match(r'^(\d{1,2}\.\d{1,2})\s+(.+)', text)
        correction = ID_CORRECTIONS.get(page['page'])
        if not match and correction and text.startswith(correction[0]+' '):
            text = correction[1]+text[len(correction[0]):]
            match = re.match(r'^(\d{1,2}\.\d{1,2})\s+(.+)', text)
        if match:
            # Include a wrapped recipe name up to the reference row.
            reference = [bounds(l)[1] for l in page['lines'] if l['text'].strip().lower() == 'reference']
            end = min((v for v in reference if v > y), default=y+35)
            parts = [l['text'] for l in sorted(page['lines'], key=lambda l: bounds(l)[1])
                     if bounds(l)[0] >= x-5 and y-3 <= bounds(l)[1] < end-3]
            name = re.sub(r'^\d+[.]?\d*\s+', '', ' '.join(parts)).strip()
            return recipe_id(match[1]), name
    return None


def table_candidate(page):
    # These are OCR line boxes, not verified table cells. No invented row spans.
    cells = []
    for i, lines in enumerate(visual_rows(page)):
        boxes = [bounds(line) for line in lines]
        box = (min(b[0] for b in boxes), min(b[1] for b in boxes), max(b[2] for b in boxes), max(b[3] for b in boxes))
        cells.append(Cell(row=i, column=0, text=' | '.join(line['text'] for line in lines),
                          bbox=tuple(round(v, 1) for v in box)))
    return StructuredTable(page=page['page'], bbox=(0, 0, page['width'], page['height']), cells=cells,
        headers=['UNREVIEWED OCR lines; column and ingredient/ratio associations must be checked'],
        footnotes=['All original page content is retained. Printed page numbers differ from PDF page numbers.'],
        extraction_method='Windows.Media.Ocr en-US; pixel-coordinate line boxes, NOT verified table-grid extraction').model_dump(mode='json')


def build(pdf, ocr_directory, image_directory):
    body = pdf.read_bytes()
    if digest(body) != PDF_SHA:
        raise ValueError('PDF does not match the verified official snapshot.')
    reader = PdfReader(pdf)
    if len(reader.pages) != 172:
        raise ValueError('Original page count changed.')
    pages = {}
    for number in range(1, 173):
        page = json.loads((ocr_directory/f'page-{number:03}.json').read_text(encoding='utf-8'))
        image = image_directory/f'page-{number:03}.png'
        if page['page'] != number or digest(image.read_bytes()) != page['image_sha256']:
            raise ValueError('OCR page/image provenance does not match.')
        pages[number] = page
    expected = index_ids(pages)
    records = []
    for number, page in pages.items():
        header = recipe_header(page)
        if not header:
            continue
        ident, name = header
        selected = [number, *CONTINUATIONS.get(number, [])]
        if any(not pages[p]['text'].strip() for p in selected):
            raise ValueError('Recipe continuation has no OCR text.')
        text = '\n\n'.join(f'PDF page {p}\n'+'\n'.join(reading_lines(pages[p])) for p in selected)
        tables = [table_candidate(pages[p]) for p in selected]
        records.append({'recipe_id': ident, 'name': name, 'locator': f'Recipe {ident} · {name}',
            'text': text, 'page_start': number, 'page_end': max(selected), 'pages': selected,
            'table_based': True, 'tables': tables, 'review_status': 'extracted',
            'review_flags': ['Verify name, references, ingredient/ratio associations, units and all precautions.',
                'Traditional properties/benefits do not authorize label claims or establish clinical efficacy.',
                *(['Recipe identifier corrected against original page 159: OCR 223, printed 22.3.'] if number in ID_CORRECTIONS else [])]})
    found = [record['recipe_id'] for record in records]
    if len(found) != len(set(found)) or set(found) != expected:
        raise ValueError('Recipe pages do not cover the index exactly once.')
    # Preserve actual native English order text, not the English OCR of Hindi text.
    native = ' '.join(unicodedata.normalize('NFKC', '\n'.join(reader.pages[p].extract_text() or '' for p in (0, 1))).split())
    patterns = [r'This is in reference.*?time to time\.',
                r'In this regard,.*?manufacturing of\s+Ayurveda Aahara\s*\.',
                r'Further, in case of.*?notified\s+separately\.']
    for number, pattern in enumerate(patterns, 1):
        match = re.search(pattern, native, re.S)
        if not match:
            raise ValueError('Order extraction boundary changed.')
        text = ' '.join(match[0].split())
        records.append({'locator': f'Order paragraph {number}', 'text': text,
            'page_start': 1 if number < 3 else 2, 'page_end': 1 if number < 3 else 2,
            'table_based': False, 'tables': [], 'review_status': 'extracted',
            'review_flags': ['Check applicability and effective dates; notification date is not verified legal effect.']})
    document = identity('FSSAI', URL, 'India')
    snapshot = identity(document, PDF_SHA, 'windows-ocr-v1')
    for record in records:
        record['provision_id'] = identity(document, record['locator'].casefold())
        record['id'] = identity(snapshot, record['provision_id'], digest(record['text']))
        record['text_sha256'] = digest(record['text'])
    return {'format': 'aahara-candidates-v1', 'document_id': document, 'snapshot_id': snapshot,
        'title': TITLE, 'authority': 'FSSAI', 'url': URL, 'sha256': PDF_SHA, 'notification_date': '2025-07-25',
        'pages': 172, 'recipe_count': 91, 'records': records, 'serving_eligible': False,
        'review_required': 'Original/table verification, independent legal review and explicit publication are pending.'}


def register(manifest, pdf, settings):
    """Add immutable candidates to isolated staging, preserving every serving row."""
    import psycopg
    from psycopg.types.json import Jsonb
    from backend.knowledge import role_ids
    if settings.app_env != 'staging' or not settings.knowledge_enabled:
        raise ValueError('Enabled isolated staging required.')
    admins = role_ids(settings.knowledge_admin_user_ids)
    if len(admins) != 1:
        raise ValueError('One configured staging source manager is required for the import audit.')
    if digest(pdf.read_bytes()) != manifest['sha256'] or manifest['sha256'] != PDF_SHA:
        raise ValueError('Archived bytes differ.')
    actor = next(iter(admins))
    with psycopg.connect(settings.database_url, sslmode='require', connect_timeout=15) as conn:
        signature = "select count(*),md5(string_agg(id||md5(content||embedding::text),'' order by id)) from ipshakti.chunks"
        before = conn.execute(signature).fetchone()
        exists = conn.execute('select body_sha256 from ipshakti.knowledge_snapshots where id=%s', (manifest['snapshot_id'],)).fetchone()
        size = conn.execute('select pg_database_size(current_database())').fetchone()[0]
        if not exists and size+len(pdf.read_bytes())+len(json.dumps(manifest).encode())*3 > 450_000_000:
            raise ValueError('Conservative free-tier storage margin exceeded.')
        conn.execute('''insert into ipshakti.knowledge_documents(id,title,authority,document_type,jurisdiction,language,topic,canonical_url)
          values (%s,%s,'FSSAI','notification','India','en','food',%s) on conflict do nothing''',
          (manifest['document_id'], TITLE, URL))
        conn.execute('''insert into ipshakti.knowledge_snapshots(id,document_id,official_url,declared_hash,hash_kind,body,body_sha256,media_type,state,notification_date,metadata)
          values (%s,%s,%s,%s,'raw_document',%s,%s,'application/pdf','extracted','2025-07-25',%s) on conflict do nothing''',
          (manifest['snapshot_id'], manifest['document_id'], URL, PDF_SHA, pdf.read_bytes(), PDF_SHA,
           Jsonb({'extraction': 'Windows.Media.Ocr en-US; unreviewed', 'manifest_sha256': identity(manifest),
                  'recipes': 91, 'original_verified_against_official_download': True})))
        saved = conn.execute('select body_sha256,metadata from ipshakti.knowledge_snapshots where id=%s', (manifest['snapshot_id'],)).fetchone()
        if saved[0] != PDF_SHA or saved[1].get('manifest_sha256') != identity(manifest):
            raise ValueError('Existing immutable snapshot differs; use a new extraction identity.')
        for record in manifest['records']:
            conn.execute('insert into ipshakti.knowledge_provisions(id,document_id,locator) values (%s,%s,%s) on conflict do nothing',
                         (record['provision_id'], manifest['document_id'], record['locator']))
            conn.execute('''insert into ipshakti.knowledge_versions(id,provision_id,snapshot_id,original_text,text_sha256,page_start,page_end,extraction_method,table_based,state)
              values (%s,%s,%s,%s,%s,%s,%s,%s,%s,'extracted') on conflict do nothing''',
              (record['id'], record['provision_id'], manifest['snapshot_id'], record['text'], record['text_sha256'],
               record['page_start'], record['page_end'], 'native text' if not record['table_based'] else 'Windows OCR line boxes; unreviewed', record['table_based']))
            for table in record['tables']:
                table_id = identity(record['id'], table['page'], identity(table))
                conn.execute('''insert into ipshakti.knowledge_tables(id,snapshot_id,version_id,page,payload,payload_sha256)
                  values (%s,%s,%s,%s,%s,%s) on conflict do nothing''',
                  (table_id, manifest['snapshot_id'], record['id'], table['page'], Jsonb(table), identity(table)))
        if conn.execute(signature).fetchone() != before:
            raise ValueError('Serving corpus changed; transaction rolls back.')
        counts = conn.execute('''select count(*),count(*) filter(where chunk_id is not null)
          from ipshakti.knowledge_versions where snapshot_id=%s''', (manifest['snapshot_id'],)).fetchone()
        if counts[0] != len(manifest['records']):
            raise ValueError('Candidate registry count differs.')
        prior = conn.execute("select 1 from ipshakti.knowledge_events where entity_id=%s and action='aahara_candidates_imported'", (manifest['snapshot_id'],)).fetchone()
        if not prior:
            conn.execute('''insert into ipshakti.knowledge_events(entity_type,entity_id,action,actor_id,details)
              values ('snapshot',%s,'aahara_candidates_imported',%s,%s)''',
              (manifest['snapshot_id'], actor, Jsonb({'recipes': 91, 'versions': counts[0], 'serving_corpus_preserved': True})))
    return {'snapshot_id': manifest['snapshot_id'], 'recipes': 91, 'versions': counts[0],
            'indexed_versions': counts[1], 'serving_corpus_preserved': True, 'status': 'staging_candidates_only'}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--pdf', type=Path, default=ROOT/'data/phase1/raw/aahara-2025.pdf')
    parser.add_argument('--ocr', type=Path, default=ROOT/'data/processed/aahara-2025/ocr')
    parser.add_argument('--images', type=Path, default=ROOT/'tmp/pdfs/aahara-pages')
    parser.add_argument('--register-staging', action='store_true')
    args = parser.parse_args()
    manifest = build(args.pdf, args.ocr, args.images)
    output = ROOT/'planning/aahara-2025'
    output.mkdir(exist_ok=True)
    (output/'candidates.json').write_text(json.dumps(manifest, ensure_ascii=False, indent=2)+'\n', encoding='utf-8')
    tables = [t for r in manifest['records'] for t in r['tables']]
    report = {'recipes': 91, 'versions': len(manifest['records']), 'table_candidates': len(tables),
        'snapshot_id': manifest['snapshot_id'], 'official_sha256': PDF_SHA,
        'manifest_sha256': identity(manifest), 'status': 'prepared_unreviewed', 'serving_eligible': False,
        'oversized_table_versions': [r['locator'] for r in manifest['records']
             if sum(len(json.dumps(t)) for t in r['tables']) > 12000]}
    if args.register_staging:
        from backend.config import Settings
        report.update(register(manifest, args.pdf, Settings(_env_file=ROOT/'.env.staging')))
    (output/'import-report.json').write_text(json.dumps(report, indent=2)+'\n', encoding='utf-8')
    print(json.dumps(report))


if __name__ == '__main__':
    main()
