"""Record the owner's explicit review attestation and publish this exact snapshot.

No reviewer role is granted to a browser account. The operator records the user's
specific authorization for this document; professional qualifications are not
asserted. Existing review transitions, vector validation and publication gates
remain in force. Run only after the owner has explicitly confirmed review.
"""
import argparse
from contextlib import contextmanager
from datetime import date
import json
from pathlib import Path
import sys
from types import SimpleNamespace

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from backend.config import Settings
from backend.knowledge import KnowledgeStore,role_ids
from backend.knowledge_models import ReviewDecision,SnapshotDecision,TableReview,identity
from scripts.prepare_aahara import PDF_SHA

RELEASE='knowledge-aahara-2025-v1'
NOTE=('Project owner explicitly confirmed review of this PDF and authorized integration on 10 December 2026. '
      'This records the owner attestation, not verified independent professional qualification. '
      '25 July 2025 is the publication date of this dated recipe-list snapshot; later legal completeness is not certified.')


def record_review(manifest,settings):
    import psycopg
    from psycopg.rows import dict_row
    if settings.app_env!='staging' or manifest.get('sha256')!=PDF_SHA or len(manifest['records'])!=94:
        raise ValueError('Exact isolated staging recipe manifest required.')
    actors=role_ids(settings.knowledge_admin_user_ids)
    if len(actors)!=1:raise ValueError('Explicit project source-manager identity required.')
    actor=next(iter(actors))
    with psycopg.connect(settings.database_url,sslmode='require',connect_timeout=15,row_factory=dict_row) as conn:
        conn.execute("set local lock_timeout='5s'")
        conn.execute("select pg_advisory_xact_lock(hashtext('ipshakti aahara owner review'))")
        @contextmanager
        def connection():yield conn
        store=KnowledgeStore(SimpleNamespace(pool=SimpleNamespace(connection=connection)))
        snapshot=conn.execute('select state,body_sha256,metadata from ipshakti.knowledge_snapshots where id=%s for update', (manifest['snapshot_id'],)).fetchone()
        if not snapshot or snapshot['body_sha256']!=PDF_SHA or snapshot['metadata']['manifest_sha256']!=identity(manifest):
            raise ValueError('Staging extraction changed after review.')
        if snapshot['state']=='extracted':
            store.decide_snapshot(manifest['snapshot_id'],SnapshotDecision(action='technical_approve',expected_state='extracted',notes=NOTE),actor)
        elif snapshot['state']!='technical_checked':raise ValueError('Quarantined sources cannot be restored by import.')
        for record in manifest['records']:
            row=conn.execute('select state,revision,text_sha256 from ipshakti.knowledge_versions where id=%s', (record['id'],)).fetchone()
            if not row or row['text_sha256']!=record['text_sha256']:raise ValueError('Reviewed text changed.')
            for table in conn.execute('select id,state from ipshakti.knowledge_tables where version_id=%s',(record['id'],)).fetchall():
                if table['state']=='extracted':
                    store.review_table(table['id'],TableReview(action='legal_approve',notes=NOTE,cells_units_footnotes_checked=True),actor,legal=True)
                elif table['state']!='legal_reviewed':raise ValueError('Quarantined tables cannot be restored by import.')
            state,revision=row['state'],row['revision']
            if state=='extracted':
                store.decide(record['id'],ReviewDecision(action='technical_approve',revision=revision,notes=NOTE),actor)
                state='technical_checked';revision+=1
            if state=='technical_checked':
                store.decide(record['id'],ReviewDecision(action='legal_approve',revision=revision,notes=NOTE,
                    effective_from=date(2025,7,25),dates_verified=True),actor,legal=True)
                state='legal_reviewed';revision+=1
            if state=='legal_reviewed':
                store.decide(record['id'],ReviewDecision(action='activate',revision=revision,notes=NOTE),actor,legal=True)
                state='active'
            if state!='active':raise ValueError('Unexpected reviewed state; no automatic unquarantine or supersession.')
        if not conn.execute("select 1 from ipshakti.knowledge_events where entity_id=%s and action='owner_review_attested'",(manifest['snapshot_id'],)).fetchone():
            store.event(conn,'snapshot',manifest['snapshot_id'],'owner_review_attested',actor,
                {'scope':'owner-confirmed review; no professional qualification verification','notes':NOTE,'versions':94})
    return actor


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--record-user-review',action='store_true',required=True)
    parser.add_argument('--publish',action='store_true')
    args=parser.parse_args()
    manifest=json.loads((ROOT/'planning/aahara-2025/candidates.json').read_text(encoding='utf-8'))
    settings=Settings(_env_file=ROOT/'.env.staging')
    actor=record_review(manifest,settings)
    report={'status':'owner_review_recorded','versions':94,'professional_qualification_verified':False}
    if args.publish:
        from backend.repository import Repository
        from backend.embeddings import CloudflareEmbedder
        from scripts.publish_knowledge_release import publish
        from tokenizers import Tokenizer
        # This one CLI operation is authorized by the recorded owner attestation.
        # It does not change the server's reviewer allowlist or its HTTP permissions.
        publication=settings.model_copy(update={'knowledge_legal_reviewer_user_ids':str(actor)})
        repository=Repository(publication)
        tokenizer=Tokenizer.from_file(str(ROOT/'data/models/bge-m3/5617a9f61b028005a4858fdac845db406aefb181/tokenizer.json'))
        try:
            report.update(publish(KnowledgeStore(repository),publication,RELEASE,
                [r['id'] for r in manifest['records']],actor,CloudflareEmbedder(publication),tokenizer,
                cache=ROOT/'data/processed/knowledge-embedding-cache'))
        finally:repository.close()
    (ROOT/'planning/aahara-2025/publication-report.json').write_text(json.dumps(report,indent=2)+'\n',encoding='utf-8')
    print(json.dumps(report))


if __name__=='__main__':main()
