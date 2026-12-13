"""Rebuild a local reviewer-only full text index. No serving or promotion path."""
import argparse
from collections import Counter
from pathlib import Path
import json
import sqlite3
from bs4 import BeautifulSoup
from pypdf import PdfReader
from scripts.report_review_coverage import ARCHIVE, REPORT, read, verify

INDEX = ARCHIVE.parent / 'review-only.sqlite'
OUTPUT = REPORT.parent / 'sih26045-m3'


def pages(path, media):
    if media == 'application/pdf':
        for page in PdfReader(path).pages:
            yield page.extract_text() or ''
    else:
        yield BeautifulSoup(path.read_bytes(), 'html.parser').get_text(' ', strip=True)


def build():
    queue = verify()['queue']
    records = {r['id']:r for name in ('candidates','alternates','records','pages','retry')
               for r in read(REPORT/(name+'.json'))['sources'] if r.get('sha256')}
    with sqlite3.connect(INDEX) as db:
        db.execute('BEGIN')
        db.execute('DROP TABLE IF EXISTS candidates')
        db.execute('CREATE VIRTUAL TABLE candidates USING fts5(source UNINDEXED,sha UNINDEXED,page UNINDEXED,body)')
        for row in queue:
            if row['state'] != 'pending':
                continue
            key,sha = row['id'],row['sha256']
            record = records[key]
            assert sha == record['sha256']
            sizes=[]
            for n,raw in enumerate(pages(ARCHIVE/sha,record['media_type']),1):
                sizes.append(len(raw.strip()))
                db.execute('insert into candidates values (?,?,?,?)',(key,sha,n,raw))
            if len(sizes)!=record['pages']:
                raise ValueError(key)
            row.update(pages=len(sizes),short_pages=sum(x<120 for x in sizes),
                       long_pages=sum(x>6000 for x in sizes),url=record['url'])
        print(Counter(row['state'] for row in queue),db.execute('select count(*) from candidates').fetchone())
    (OUTPUT/'review-library.json').write_text(json.dumps(queue,indent=2)+'\n',encoding='utf8')


def find(phrase):
    if not phrase.strip():
        raise ValueError("Enter a phrase")
    with sqlite3.connect(INDEX.as_uri()+'?mode=ro',uri=True) as db:
        rows=db.execute("""select source,sha,page,snippet(candidates,3,'[',']','...',20)
            from candidates where candidates match ? order by rank limit 12""",
            ('"'+phrase.replace('"','""')+'"',))
        for key,sha,page,excerpt in rows:
            print(json.dumps(dict(review_only=True,source=key,sha256=sha,page=page,excerpt=excerpt)))


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--find')
    args=parser.parse_args()
    if args.find is None:
        build()
    else:
        find(args.find)
