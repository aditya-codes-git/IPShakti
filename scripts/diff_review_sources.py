"""Compare two hash-pinned captures locally. No network, DB or approval side effects."""
import argparse
from difflib import SequenceMatcher
import hashlib
import io
import json
from pathlib import Path
import re

ARCHIVE = Path(__file__).resolve().parents[1]/'data/processed/review-snapshots'


def pages(sha):
    if not re.fullmatch('[a-f0-9]{64}',sha):
        raise ValueError('Supply two archived SHA-256 identifiers.')
    body = (ARCHIVE/sha).read_bytes()
    if hashlib.sha256(body).hexdigest()!=sha:
        raise ValueError('Archive mismatch.')
    if body.startswith(b'%PDF-'):
        from pypdf import PdfReader
        return [p.extract_text() or '' for p in PdfReader(io.BytesIO(body)).pages]
    from bs4 import BeautifulSoup
    return [BeautifulSoup(body,'html.parser').get_text(' ',strip=True)]


def compare(before, after):
    left, right = [[' '.join(s.split()) for s in group] for group in (before,after)]
    changes = []
    for kind,i,j,k,l in SequenceMatcher(None,left,right,autojunk=False).get_opcodes():
        if kind!='equal':
            changes.append(dict(change=kind,previous_pages=list(range(i+1,j+1)),
                                next_pages=list(range(k+1,l+1))))
    return dict(changes=changes,inspect_sparse_pages=any(len(p)<40 for p in left+right),
                limitation='Page text comparison only. Inspect both originals for tables, graphics and legal effect.')


if __name__=='__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('previous')
    parser.add_argument('replacement')
    args = parser.parse_args()
    print(json.dumps(dict(previous=args.previous,replacement=args.replacement,
                          **compare(pages(args.previous),pages(args.replacement))),indent=2))
