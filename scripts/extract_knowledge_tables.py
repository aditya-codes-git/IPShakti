"""Compare PDF text/layout and preserve table geometry as unreviewed artifacts.

Runs locally, never in the Render request path. No OCR or parser output is
automatically promoted. Rows, cell spans, page coordinates and page-tail text
are retained for human comparison with the archived original.
"""
import argparse
from io import BytesIO
import json
from pathlib import Path
import re
import sys
from time import perf_counter

from pypdf import PdfReader
import pdfplumber
from psycopg.types.json import Jsonb

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from backend.config import Settings
from backend.repository import Repository
from backend.knowledge import KnowledgeStore
from backend.knowledge_models import Cell,StructuredTable,digest,identity


def page_tables(page,number):
    result=[]
    for table in page.find_tables():
        bounds=[b for b in table.cells if b]
        if not bounds:continue
        xs=sorted(set(round(x,3) for b in bounds for x in (b[0],b[2])))
        ys=sorted(set(round(y,3) for b in bounds for y in (b[1],b[3])))
        cells=[]
        for bbox in bounds:
            x0,y0,x1,y1=[round(v,3) for v in bbox]
            row,column=ys.index(y0),xs.index(x0)
            text=page.crop(bbox,strict=False).extract_text() or ''
            cells.append(Cell(row=row,column=column,text=text,bbox=(x0,y0,x1,y1),
                row_span=ys.index(y1)-row,column_span=xs.index(x1)-column))
        below=page.crop((0,min(table.bbox[3],page.height),page.width,page.height),strict=False).extract_text() or ''
        units=sorted(set(re.findall(r'(?<!\w)(?:mg|kg|mL|ml|g|%)(?!\w)',' '.join(c.text for c in cells))))
        result.append(StructuredTable(page=number,bbox=table.bbox,cells=cells,
            headers=[c.text for c in cells if c.row==0],units=units,footnotes=[below] if below else [],
            extraction_method='pdfplumber 0.11.11 line-grid; units/headers/page-tail are UNREVIEWED candidates; coordinates in PDF points'))
    return result


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--snapshot',required=True)
    parser.add_argument('--pages',required=True,help='Comma-separated 1-based pages; at most 8 per run.')
    parser.add_argument('--store',action='store_true')
    args=parser.parse_args()
    pages=sorted(set(int(p) for p in args.pages.split(',')))
    if not pages or len(pages)>8 or min(pages)<1:parser.error('Select 1–8 valid pages.')
    settings=Settings(_env_file=ROOT/'.env.staging')
    if settings.app_env!='staging':parser.error('Isolated staging required.')
    repository=Repository(settings);store=KnowledgeStore(repository)
    report=[]
    artifacts=[]
    try:
        body,media=store.original(args.snapshot)
        if media!='application/pdf':parser.error('Archived PDF required.')
        reader=PdfReader(BytesIO(body))
        if max(pages)>len(reader.pages):parser.error('Requested page exceeds the original document.')
        with pdfplumber.open(BytesIO(body)) as pdf:
            for number in pages:
                started=perf_counter();plain=reader.pages[number-1].extract_text() or '';plain_ms=(perf_counter()-started)*1000
                started=perf_counter();layout=reader.pages[number-1].extract_text(extraction_mode='layout') or '';layout_ms=(perf_counter()-started)*1000
                started=perf_counter();tables=page_tables(pdf.pages[number-1],number);table_ms=(perf_counter()-started)*1000
                report.append({'page':number,'plain_ms':round(plain_ms,2),'layout_ms':round(layout_ms,2),'table_ms':round(table_ms,2),
                    'plain_characters':len(plain),'layout_characters':len(layout),'detected_tables':len(tables),
                    'plain_sha256':digest(plain),'layout_sha256':digest(layout),'quality':'not scored; no reviewed ground truth'})
                artifacts.extend(t.model_dump(mode='json') for t in tables)
        if args.store:
            with repository.pool.connection() as conn:
                for payload in artifacts:
                    sha=identity(payload);ident=identity(args.snapshot,payload['page'],sha)
                    created=conn.execute('''insert into ipshakti.knowledge_tables(id,snapshot_id,page,payload,payload_sha256)
                      values (%s,%s,%s,%s,%s) on conflict do nothing returning id''',(ident,args.snapshot,payload['page'],Jsonb(payload),sha)).fetchone()
                    if created:store.event(conn,'table',ident,'extracted',None,{'parser':'pdfplumber 0.11.11','review_required':True})
                changed=conn.execute("update ipshakti.knowledge_snapshots set state='extracted' where id=%s and state='discovered' returning id",(args.snapshot,)).fetchone()
                if changed:store.event(conn,'snapshot',args.snapshot,'extracted',None,{'selected_pages':pages,'scope':'partial extraction candidates only; not technical or legal approval'})
        output=ROOT/'planning/stage2'
        output.mkdir(exist_ok=True)
        (output/f'extraction-{args.snapshot[:12]}.json').write_text(json.dumps({'snapshot_id':args.snapshot,'source_byte_sha256':digest(body),'benchmark':report,
            'artifacts':artifacts,'legally_approved_tables':0,'limits':'No inference of eligibility, rates or legal meaning; no OCR accuracy claim. Footnote candidates include all text below each table. Quarantine uncertain cells; re-extract into a new immutable artifact.'},ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
        print(json.dumps({'pages':len(pages),'tables':len(artifacts),'stored_unreviewed':args.store,'legal_approvals':0}))
    finally:repository.close()


if __name__=='__main__':
    try:main()
    except Exception as error:
        print('Table extraction stopped:',type(error).__name__)
        raise SystemExit(1) from None
