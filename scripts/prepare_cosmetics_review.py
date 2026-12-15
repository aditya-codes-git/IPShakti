"""Prepare pinned cosmetics provisions and schedule dependencies for staging review."""
import argparse
from bisect import bisect_right
from io import BytesIO
import json
from pathlib import Path
import re

import httpx
from pypdf import PdfReader

from backend.knowledge_models import SourceCandidate, digest, identity, references
from scripts.prepare_intake import ARCHIVE, manifest


ROOT = Path(__file__).resolve().parents[1]
BASE_URL = 'https://cdsco.gov.in/opencms/resources/UploadCDSCOWeb/2022/cos_rules/Cosmetics%20Rules%202020.pdf'
AMENDMENT_URL = ('https://cdsco.gov.in/opencms/resources/UploadCDSCOWeb/2018/UploadGazette_NotificationsFiles/'
                 '2025.07.29_G.S.R.%20513%28E%29_Certain%20amendments%20in%20Cosmetics%20Rule%202020.pdf')
EDITION = 'cosmetics-release-review-2026-12-15-v1'
PDFS = (
    ('cosmetics-manufacturing-dependencies', 'Cosmetics Rules 2020', BASE_URL,
     'baf622fd41acd2bd42333ceba332362a9223c60b32cb8544ad408b5ae57e6e0f', 112),
    ('cosmetics-final-amendment-2025', 'Cosmetics (Amendment) Rules 2025, G.S.R. 513(E)', AMENDMENT_URL,
     '4f475d3d3290da11e693774e6743e566341f1551eec109cb21276901a86c4295', 6),
)


def pinned_pdf(url, sha, total):
    path = ARCHIVE / sha
    if path.exists():
        body = path.read_bytes()
    else:
        response = httpx.get(url, timeout=35, follow_redirects=False)
        response.raise_for_status()
        body = response.content
    if digest(body) != sha or not body.startswith(b'%PDF-'):
        raise ValueError('Official PDF bytes differ from the pinned snapshot.')
    pdf = PdfReader(BytesIO(body))
    if len(pdf.pages) != total:
        raise ValueError('Official PDF page count differs.')
    ARCHIVE.mkdir(parents=True, exist_ok=True)
    if not path.exists():
        path.write_bytes(body)
    return [page.extract_text() or '' for page in pdf.pages]


def amendment_ranges(text):
    markers = list(re.finditer(r'^\s*(\d{1,2})\.\s+(?:Short title and commencement|In the (?:Cosmetics|said rules))', text, re.M))
    if [int(m[1]) for m in markers] != list(range(1, 19)):
        raise ValueError('Cannot locate all 18 clauses of the final Gazette amendment.')
    end = unique_start(text, r'^\[F\. No\. X\.11014/16/2021-DR\]')
    stops = [m.start() for m in markers[1:]] + [end]
    for m, stop in zip(markers, stops, strict=True):
        yield f'Amendment rule {m[1]}', m.start(), stop, False


def unique_start(text, pattern, *, start=0):
    matches = list(re.compile(pattern, re.M).finditer(text, start))
    if len(matches) != 1:
        raise ValueError(f'Expected one source heading for {pattern}, got {len(matches)}.')
    return matches[0].start()


def base_ranges(text):
    documents = unique_start(text, r'^Part-II\s*$', start=unique_start(text, r'^SECOND SCHEDULE\s*$'))
    undertaking = unique_start(text, r'^\(2\) Undertaking to declare that', start=documents)
    fees = unique_start(text, r'^THIRD SCHEDULE\s*$')
    next_schedule = unique_start(text, r'^FOURTH SCHEDULE\s*$')
    yield 'Second Schedule Part II(1)', documents, undertaking, False
    yield 'Second Schedule Part II(2)', undertaking, fees, False
    yield 'Third Schedule · fee table', fees, next_schedule, True

    general = unique_start(text, r'^I\. General requirements\s*$')
    waste = unique_start(text, r'^\(E\)\s+Disposal of waste', start=general)
    testing = unique_start(text, r'^\(I\)\s+Testing and release', start=waste)
    equipment = unique_start(text, r'^II\. Requirements of plant and equipment\s*$', start=testing)
    records = unique_start(text, r'^EIGHTH SCHEDULE\s*$')
    standards = unique_start(text, r'^NINTH SCHEDULE\s*$')
    colours = unique_start(text, r'^TENTH SCHEDULE\s*$')
    yield 'Seventh Schedule I(A)–(D)', general, waste, False
    yield 'Seventh Schedule I(E)–(H)', waste, testing, False
    yield 'Seventh Schedule I(I)–(K)', testing, equipment, False
    yield 'Eighth Schedule · manufacturing records', records, standards, False
    yield 'Ninth Schedule · standards table', standards, colours, True

    forms = [unique_start(text, rf'^FORM COS-\s*{n}\s*$') for n in range(5, 11)]
    for n, first, last in zip(range(5, 10), forms[:-1], forms[1:], strict=True):
        yield f'Form COS-{n}', first, last, False


def prepare():
    for key, title, url, sha, total in PDFS:
        pages = pinned_pdf(url, sha, total)
        start_page = 4 if total == 6 else 1
        pages = pages[start_page - 1:]
        offsets = [0]
        for page in pages:
            offsets.append(offsets[-1] + len(page) + 1)
        text = '\n'.join(pages)
        bounds = amendment_ranges(text) if total == 6 else base_ranges(text)
        source = SourceCandidate(title=title, authority='CDSCO', url=url, document_type='rules', topic='cosmetics')
        document = identity(source.authority, source.url, source.jurisdiction)
        snapshot = identity(document, sha, EDITION)
        units = []
        for locator, first, last, tables in bounds:
            raw = text[first:last]
            first += len(raw) - len(raw.lstrip())
            body = raw.strip()
            last = first + len(body)
            if not 40 <= len(body) <= 12000 or '\ufffd' in body:
                raise ValueError(f'Cannot confirm a bounded source excerpt for {locator}.')
            lo, hi = bisect_right(offsets, first) - 1, bisect_right(offsets, last - 1) - 1
            provision = identity(document, locator.casefold())
            units.append(dict(locator=locator, body=body, sha=digest(body), first=start_page+lo,
                              last=start_page+hi, start=first-offsets[lo], stop=last-offsets[hi],
                              next_heading='pinned clause or schedule boundary', links=references(body), tables=tables,
                              provision=provision, id=identity(snapshot, provision, digest(body))))
        yield dict(key=key, source=source.model_dump(mode='json'), document=document, snapshot=snapshot,
                   hash=sha, capture='2026-12-15', media='application/pdf', units=units)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--register-staging', action='store_true')
    parser.add_argument('--commit', action='store_true', help='Commit extraction candidates in staging only.')
    args = parser.parse_args()
    if args.commit and not args.register_staging:
        parser.error('--commit requires --register-staging')
    batch = list(prepare())
    destination = ROOT / 'planning/corpus-release/cosmetics-candidates.json'
    destination.parent.mkdir(parents=True, exist_ok=True)
    destination.write_text(json.dumps(manifest(batch), indent=2, ensure_ascii=False)+'\n', encoding='utf8')
    print(json.dumps({'candidates': sum(len(doc['units']) for doc in batch), 'registered': args.commit}))
    if args.register_staging:
        from backend.config import Settings
        from backend.repository import Repository
        from scripts.stage_intake import register
        settings = Settings(_env_file=ROOT/'.env.staging')
        if settings.app_env != 'staging' or settings.staging_project_ref != 'raduqtmoskgtedxikbgp' or not settings.knowledge_enabled:
            raise ValueError('Expected the isolated staging registry.')
        repository = Repository(settings)
        try:
            with repository.pool.connection() as conn, conn.transaction(force_rollback=not args.commit):
                print(json.dumps(register(conn, batch)))
        finally:
            repository.close()


if __name__ == '__main__':
    main()
