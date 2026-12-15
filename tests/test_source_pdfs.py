from hashlib import sha256

from fastapi import FastAPI
from fastapi.testclient import TestClient

from backend.config import ROOT
from backend.request_safety import RequestSafetyMiddleware
from backend.source_pdfs import catalog, router


def test_archive_matches_published_sources_and_serves_byte_ranges():
    archive, sources, ranges = catalog()
    assert set(archive) == {source['sha256'] for source in sources.values()}
    for digest, filename in archive.items():
        body = (ROOT / filename).read_bytes()
        assert body.startswith(b'%PDF-')
        assert sha256(body).hexdigest() == digest

    app = FastAPI()
    app.add_middleware(RequestSafetyMiddleware)
    app.include_router(router)
    client = TestClient(app)
    source = next(source for source in sources.values() if source['id'] in ranges)
    evidence_id, pages = next(iter(ranges[source['id']].items()))
    params = {key: source[key] for key in ('url', 'version', 'checked_on')}
    lookup = client.get('/api/source-pdfs', params={**params, 'evidence_id': evidence_id})
    assert lookup.status_code == 200
    assert lookup.json()['pages'] == pages
    url = lookup.json()['pdf_url']
    assert client.head(url).headers['Accept-Ranges'] == 'bytes'
    response = client.get(url, headers={'Range': 'bytes=0-4'})
    assert response.status_code == 206 and response.content == b'%PDF-'
    assert response.headers['ETag'] == f'"{source["sha256"]}"'
    assert client.get('/api/source-pdfs', params={**params, 'version': 'different version'}).status_code == 404
    assert client.get('/api/source-pdfs/' + 'f' * 64).status_code == 404
    assert client.get(url, headers={'Range': 'bytes=0-1,4-5'}).status_code == 416
