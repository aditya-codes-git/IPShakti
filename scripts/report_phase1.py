"""Validate staging provenance and produce a compact teammate review inventory."""
import json
import sys
from pathlib import Path
from urllib.parse import urljoin

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from scripts.collect_phase1 import CACHE, OUTPUT, ROOT, allowed, digest, html_content


def main():
    corpus_path = OUTPUT / 'corpus.json'
    report_path = ROOT / 'planning/phase1-collection-report.json'
    corpus = json.loads(corpus_path.read_text(encoding='utf-8'))
    report = json.loads(report_path.read_text(encoding='utf-8'))
    titles = {}
    for meta_path in CACHE.glob('*.json'):
        meta = json.loads(meta_path.read_text(encoding='utf-8'))
        raw_path = meta_path.with_suffix('.bin')
        if not raw_path.exists() or raw_path.read_bytes().startswith(b'%PDF'):
            continue
        try:
            _, _, links = html_content(raw_path.read_bytes())
        except ValueError:
            continue
        for label, href in links:
            if label:
                titles.setdefault(urljoin(meta['resolved_url'], href).split('#')[0], label)
        from bs4 import BeautifulSoup
        for row in BeautifulSoup(raw_path.read_bytes(), 'html.parser').select('main tr'):
            cells = row.find_all('td', recursive=False)
            if len(cells) >= 3:
                title = cells[1].get_text(' ', strip=True)
                for anchor in row.select('a[href]'):
                    titles[urljoin(meta['resolved_url'], anchor['href']).split('#')[0]] = title
    sources = {s['id']: s for s in corpus['sources']}
    assert len(sources) == len(corpus['sources']), 'Duplicate source IDs'
    assert len({c['id'] for c in corpus['chunks']}) == len(corpus['chunks']), 'Duplicate passage IDs'
    for source in sources.values():
        assert allowed(source['url']), 'Source outside official host allowlist'
        assert digest((ROOT / source['path']).read_bytes()) == source['sha256'], 'Source checksum mismatch'
        assert source['review_status'] == 'pending' and source['active'] is False
        if source['kind'] == 'pdf':
            source['title'] = titles.get(source['url'], source['title'])
        source['document_status'] = 'draft_exclude_from_binding_guidance' if 'draft' in source['title'].lower() else 'version_review_required'
    for chunk in corpus['chunks']:
        assert chunk['source_id'] in sources and chunk['review_status'] == 'pending'
        assert 60 <= len(chunk['text']) <= 2200
        assert '\ufffd' not in chunk['text']
    corpus_path.write_text(json.dumps(corpus, indent=2, ensure_ascii=False), encoding='utf-8')
    report['sources'] = corpus['sources']
    report['provenance_checks'] = 'passed: source hashes, allowlist, unique IDs, page locators, pending status, chunk bounds'
    report_path.write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding='utf-8')
    lines = ['# Phase 1 data collection', '',
             '**Bulk collection status: local review backlog. Candidate counts below are not active answer coverage.**', '',
             'A separately screened subset is described in [the release guide](../docs/phase1-release.md). See its activation and evaluation reports for runtime status.', '',
             f"- Official documents: **{report['documents']}**",
             f"- PDF pages: **{report['pdf_pages']}**",
             f"- Candidate passages: **{report['passages']}**",
             f"- Pages requiring OCR or extraction review: **{report['pages_needing_attention']}**",
             f"- Extracted passage text: **{report['text_bytes'] / 1_000_000:.1f} MB**",
             f"- Estimated raw 1,024-dimensional vectors: **{report['raw_vector_bytes_estimate'] / 1_000_000:.1f} MB**, excluding indexes and overhead.",
             '', '## Passages by topic', '', '| Topic | Candidate passages |', '| --- | ---: |']
    lines.extend(f'| {topic} | {count} |' for topic, count in report['topics'].items())
    lines.extend(['', '## Document review inventory', '',
                  'All rows need extraction and version review before activation. Directory pages are acquisition aids, not legal authority for product decisions.', '',
                  '| Document | Topic | Passages | Pages flagged |', '| --- | --- | ---: | ---: |'])
    for source in sources.values():
        title = source['title'].replace('|', '/').replace('\n', ' ')
        flagged = sum(p['status'] != 'extracted' for p in source['pages'])
        lines.append(f"| [{title}]({source['url']}) | {source['topic']} | {source['chunk_count']} | {flagged} |")
    lines.extend(['', '## Collection failures', ''])
    lines.extend(f"- {f['status']}: {f['url']} ({f.get('error_type', 'not available')})" for f in report['failures'])
    lines.extend(['', '## Next gates', '',
                  'Review OCR, tables, historical consolidations and amendment relationships. Split accepted provisions with headings and exceptions. Embed accepted text through Cloudflare BGE-M3 with tokenizer checks and resumable caching. Load a separate Supabase release, broaden routing and topic constraints, then validate retrieval and answers before activation.', '',
                  'Production still uses the existing 17-passage release. These candidate counts are not production coverage or a legal accuracy claim.', ''])
    (ROOT / 'planning/phase1-summary.md').write_text('\n'.join(lines), encoding='utf-8')
    print('Staging provenance checks passed. Wrote planning/phase1-summary.md.')


if __name__ == '__main__':
    main()
