"""Bounded official-URL discovery. Detected changes never activate legal evidence."""
from urllib.parse import urljoin
import httpx
from psycopg.types.json import Jsonb

from .knowledge_models import official_url,digest,identity

MAX_BYTES=20*1024*1024


def fetch_official(url,expected_pdf=False,*,timeout=15):
    current=official_url(url)
    with httpx.Client(timeout=httpx.Timeout(timeout,connect=min(timeout,20)),follow_redirects=False) as client:
        for _ in range(4):
            with client.stream('GET',current,headers={'User-Agent':'IPShakti-source-review/1.0'}) as response:
                if response.status_code in (301,302,303,307,308):
                    current=official_url(urljoin(current,response.headers.get('location','')))
                    continue
                response.raise_for_status()
                data=bytearray()
                for piece in response.iter_bytes():
                    if len(data)+len(piece)>MAX_BYTES:
                        raise ValueError('Official source exceeds the bounded snapshot size.')
                    data.extend(piece)
                body=bytes(data)
                if not body or (expected_pdf and not body.startswith(b'%PDF-')):
                    raise ValueError('Official source format changed; manual inspection required.')
                media='application/pdf' if body.startswith(b'%PDF-') else 'text/html'
                return body,media,current
    raise ValueError('Too many official redirects.')


def record_change(store,snapshot_id,body,media,actor=None):
    sha=digest(body)
    with store.repository.pool.connection() as conn:
        conn.execute("select pg_advisory_xact_lock(hashtext('ipshakti source snapshot storage'))")
        original=conn.execute('select * from ipshakti.knowledge_snapshots where id=%s',(snapshot_id,)).fetchone()
        if not original:
            raise ValueError('Unknown source snapshot.')
        if original['body_sha256']==sha:
            return {'status':'unchanged','snapshot_id':snapshot_id}
        if conn.execute('select pg_database_size(current_database()) as size').fetchone()['size']+len(body)>450_000_000:
            raise ValueError('Conservative staging storage margin exceeded.')
        ident=identity(original['document_id'],original['official_url'],sha,'watch-candidate')
        created=conn.execute('''insert into ipshakti.knowledge_snapshots(id,document_id,official_url,declared_hash,hash_kind,body,body_sha256,media_type,state,metadata)
          values (%s,%s,%s,%s,'raw_document',%s,%s,%s,'discovered',%s) on conflict do nothing returning id''',
          (ident,original['document_id'],original['official_url'],sha,body,sha,media,Jsonb({'previous_snapshot':snapshot_id,
              **({'proposed_edition':original['metadata']['proposed_edition']} if 'proposed_edition' in original['metadata'] else {}),
              'review':'unreviewed source-change candidate; never auto-activated'}))).fetchone()
        if created:
            store.event(conn,'snapshot',ident,'source_change_detected',actor,{'previous_snapshot':snapshot_id,'body_sha256':sha,'previous_hash_available':original['body_sha256'] is not None})
        return {'status':'candidate_created' if created else 'candidate_already_recorded','snapshot_id':ident,'body_sha256':sha}
