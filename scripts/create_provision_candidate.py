"""Extract one explicitly bounded provision from an archived official PDF.

Markers must be copied from the actual source, never generated summaries.
Technical and independent legal review are separate later actions.
"""
import argparse
from io import BytesIO
from pathlib import Path
import sys
from pypdf import PdfReader

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from backend.config import Settings
from backend.repository import Repository
from backend.knowledge import KnowledgeStore
from backend.knowledge_models import digest,identity,references


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--snapshot',required=True)
    parser.add_argument('--locator',required=True)
    parser.add_argument('--pages',required=True)
    parser.add_argument('--start',required=True,help='Exact source start marker')
    parser.add_argument('--end',required=True,help='Exact next-provision marker; excluded')
    parser.add_argument('--table-id',action='append',default=[])
    args=parser.parse_args()
    pages=sorted(set(int(p) for p in args.pages.split(',')))
    if not pages or len(pages)>8 or min(pages)<1 or pages!=list(range(min(pages),max(pages)+1)):
        parser.error('Use a contiguous interval of 1–8 source pages.')
    settings=Settings(_env_file=ROOT/'.env.staging')
    if settings.app_env!='staging':parser.error('Isolated staging required.')
    repository=Repository(settings);store=KnowledgeStore(repository)
    try:
        body,media=store.original(args.snapshot)
        if media!='application/pdf':parser.error('Archived PDF required.')
        pdf=PdfReader(BytesIO(body))
        text='\n'.join(pdf.pages[n-1].extract_text() or '' for n in pages)
        if text.count(args.start)!=1:parser.error('Start marker must be unique in selected pages.')
        start=text.index(args.start)
        finish=text.index(args.end,start+len(args.start))
        text=text[start:finish].strip()
        if not 30<=len(text)<=12000:parser.error('Select a complete bounded subsection of 30–12,000 characters.')
        with repository.pool.connection() as conn:
            snapshot=conn.execute('select document_id,state from ipshakti.knowledge_snapshots where id=%s for update',(args.snapshot,)).fetchone()
            if snapshot['state']=='quarantined':parser.error('Quarantined snapshot cannot receive new extraction candidates.')
            provision=identity(snapshot['document_id'],' '.join(args.locator.split()).casefold())
            version=identity(args.snapshot,provision,digest(text),'explicit-source-markers')
            conn.execute('insert into ipshakti.knowledge_provisions(id,document_id,locator) values (%s,%s,%s) on conflict do nothing',
                (provision,snapshot['document_id'],args.locator))
            created=conn.execute('''insert into ipshakti.knowledge_versions(id,provision_id,snapshot_id,original_text,text_sha256,
              page_start,page_end,extraction_method,state,table_based) values (%s,%s,%s,%s,%s,%s,%s,'pypdf exact bounded source markers','extracted',%s)
              on conflict do nothing returning id''',(version,provision,args.snapshot,text,digest(text),min(pages),max(pages),bool(args.table_id))).fetchone()
            for table in args.table_id:
                bound=conn.execute('''update ipshakti.knowledge_tables set version_id=%s where id=%s and snapshot_id=%s
                  and (version_id is null or version_id=%s) returning id''',(version,table,args.snapshot,version)).fetchone()
                if not bound:raise ValueError('Table cannot be attached to this source provision.')
            for reference in references(text):
                conn.execute('''insert into ipshakti.knowledge_links(id,from_version,target_locator,kind,source_text)
                  values (%s,%s,%s,'cross_reference',%s) on conflict do nothing''',(identity(version,reference),version,reference,reference))
            if created:store.event(conn,'version',version,'extracted',None,{'pages':pages,'source_markers':True,'table_ids':args.table_id,'review_required':True})
            if snapshot['state']=='discovered':
                conn.execute("update ipshakti.knowledge_snapshots set state='extracted' where id=%s",(args.snapshot,))
                store.event(conn,'snapshot',args.snapshot,'extracted',None,{'partial_provision_candidate':version})
        print('Unreviewed provision candidate:',version)
    finally:repository.close()


if __name__=='__main__':
    try:main()
    except Exception as error:
        print('Provision extraction stopped:',type(error).__name__)
        raise SystemExit(1) from None
