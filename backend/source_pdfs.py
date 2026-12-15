"""Serve only pinned public PDF originals used by the published corpus."""
from functools import lru_cache
import json

from fastapi import APIRouter, HTTPException, Query
from fastapi.responses import FileResponse

from .config import ROOT

router = APIRouter(prefix='/api/source-pdfs')


@lru_cache(maxsize=1)
def catalog():
    manifest = json.loads((ROOT / 'deployment/source-pdfs.json').read_bytes())
    archive = manifest['files']
    corpus = json.loads((ROOT / 'deployment/phase1-corpus.json').read_bytes())
    sources = {(s['url'], s['version'], s['checked_on']): s for s in corpus['sources']
               if s['active'] and s.get('sha256') in archive}
    return archive, sources, manifest['page_ranges']


@router.get('')
def locate_pdf(url: str = Query(max_length=2048), version: str = Query(max_length=1000),
               checked_on: str = Query(max_length=32), evidence_id: str = Query('', max_length=200)):
    _, sources, ranges = catalog()
    source = sources.get((url, version, checked_on))
    if source is None:
        raise HTTPException(404, 'No archived PDF for this source version.')
    return {'pdf_url': '/api/source-pdfs/' + source['sha256'],
            'pages': ranges.get(source['id'], {}).get(evidence_id)}


@router.get('/{digest}')
@router.head('/{digest}', include_in_schema=False)
def original_pdf(digest: str):
    archive, _, _ = catalog()
    filename = archive.get(digest)
    if filename is None or not (path := ROOT / filename).is_file():
        raise HTTPException(404, 'No archived PDF with this digest.')
    return FileResponse(path, media_type='application/pdf', headers={
        'Cache-Control': 'public, max-age=31536000, immutable',
        'ETag': f'"{digest}"',
        'X-Content-Type-Options': 'nosniff',
        'Content-Security-Policy': "default-src 'none'; sandbox",
    })
