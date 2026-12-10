"""Copy only the sealed public Aahara release from staging into production.

No account, chat or provider credential data is exported. Existing corpus rows
are fingerprinted and preserved. Default rolls back; --apply commits after all
source, vector, eligibility and private-schema checks pass.
"""
import argparse
import json
from pathlib import Path
import sys
from urllib.parse import urlparse

import psycopg
from psycopg import sql
from psycopg.rows import dict_row
from psycopg.types.json import Jsonb

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from backend.config import Settings
from backend.knowledge import eligibility_sql
from backend.knowledge_models import digest,identity
from scripts.prepare_aahara import PDF_SHA
from scripts.release_aahara import RELEASE,NOTE


def project(url,ref):
    parsed=urlparse(url)
    return (parsed.hostname==f'db.{ref}.supabase.co' or
            (parsed.hostname or '').endswith('.pooler.supabase.com') and parsed.username==f'postgres.{ref}')


def export(settings,manifest):
    if settings.app_env!='staging' or not project(settings.database_url,'raduqtmoskgtedxikbgp'):
        raise ValueError('Expected the existing isolated staging project.')
    with psycopg.connect(settings.database_url,sslmode='require',connect_timeout=15,row_factory=dict_row) as conn:
        conn.execute('set transaction read only')
        seal=conn.execute("select details from ipshakti.knowledge_events where entity_type='publication' and entity_id=%s and action='sealed'",(RELEASE,)).fetchone()
        if not seal or sorted(seal['details']['versions'])!=sorted(r['id'] for r in manifest['records']):
            raise ValueError('Exact staged publication seal is required.')
        data={}
        data['knowledge_documents']=conn.execute('select * from ipshakti.knowledge_documents where id=%s',(manifest['document_id'],)).fetchall()
        data['sources']=conn.execute('select * from ipshakti.sources where id=%s',('knowledge-'+manifest['snapshot_id'],)).fetchall()
        data['knowledge_snapshots']=conn.execute('select * from ipshakti.knowledge_snapshots where id=%s',(manifest['snapshot_id'],)).fetchall()
        data['knowledge_provisions']=conn.execute('select * from ipshakti.knowledge_provisions where document_id=%s',(manifest['document_id'],)).fetchall()
        data['chunks']=conn.execute('''select id,source_id,locator,content,release,embedding_revision,embedding::text as embedding
          from ipshakti.chunks where release=%s order by id''',(RELEASE,)).fetchall()
        data['knowledge_versions']=conn.execute('select * from ipshakti.knowledge_versions where snapshot_id=%s',(manifest['snapshot_id'],)).fetchall()
        data['knowledge_tables']=conn.execute('select * from ipshakti.knowledge_tables where snapshot_id=%s',(manifest['snapshot_id'],)).fetchall()
        if len(data['chunks'])!=94 or len(data['knowledge_versions'])!=94 or len(data['knowledge_tables'])!=96:
            raise ValueError('Staging publication count changed.')
        if digest(bytes(data['knowledge_snapshots'][0]['body']))!=PDF_SHA:
            raise ValueError('Staging archive hash mismatch.')
        if any(r['state']!='active' or not r['dates_verified'] for r in data['knowledge_versions']):
            raise ValueError('Staging review state changed.')
        if any(r['state']!='legal_reviewed' for r in data['knowledge_tables']):
            raise ValueError('Staging table review state changed.')
        from backend.embeddings import CF_MODEL,CF_REVISION
        from scripts.index_phase1 import valid_vector
        expected={'knowledge-'+r['id']:r for r in manifest['records']}
        if (seal['details'].get('model'),seal['details'].get('revision'),seal['details'].get('dimensions'))!=(CF_MODEL,CF_REVISION,1024):
            raise ValueError('Staging publication profile differs.')
        for chunk in data['chunks']:
            record=expected.get(chunk['id'])
            if (not record or chunk['content']!=record['text'] or chunk['embedding_revision']!=CF_REVISION
                or chunk['source_id']!='knowledge-'+manifest['snapshot_id'] or not valid_vector(json.loads(chunk['embedding']))):
                raise ValueError('Staging index differs from the reviewed manifest or normalized vector profile.')
    return data,seal['details']


def promote(data,seal,manifest,settings,apply=False):
    if not project(settings.database_url,'xommarllszldagpeeija'):
        raise ValueError('Expected the existing production project.')
    with psycopg.connect(settings.database_url,sslmode='require',connect_timeout=15,row_factory=dict_row) as conn:
        conn.execute("set local lock_timeout='5s'")
        conn.execute("select pg_advisory_xact_lock(hashtext('ipshakti aahara promotion'))")
        query="select count(*) as n,md5(string_agg(id||md5(content||embedding::text),'' order by id)) as sha from ipshakti.chunks where release<>%s"
        before=conn.execute(query,(RELEASE,)).fetchone()
        if conn.execute('select pg_database_size(current_database()) as n').fetchone()['n']+15_000_000>450_000_000:
            raise ValueError('Conservative free-tier storage margin exceeded.')
        # Fixed table names and server-controlled column names; all values parameterized.
        for table,rows in data.items():
            if not rows:raise ValueError('Incomplete staging export.')
            columns=list(rows[0])
            statement=sql.SQL('insert into ipshakti.{} ({}) values ({}) on conflict do nothing').format(
                sql.Identifier(table),sql.SQL(',').join(map(sql.Identifier,columns)),
                sql.SQL(',').join(sql.Placeholder() for _ in columns))
            values=[tuple(Jsonb(row[key]) if isinstance(row[key],(dict,list)) else row[key] for key in columns) for row in rows]
            with conn.cursor() as cursor:cursor.executemany(statement,values)
        if conn.execute(query,(RELEASE,)).fetchone()!=before:
            raise ValueError('Existing corpus preservation failed.')
        copied=conn.execute('''select id,source_id,locator,content,release,embedding_revision,embedding::text as embedding
          from ipshakti.chunks where release=%s order by id''',(RELEASE,)).fetchall()
        if copied!=data['chunks']:raise ValueError('Production vectors/content do not match the staged seal.')
        eligible=conn.execute('''select count(*) as n from ipshakti.chunks c join ipshakti.sources s on s.id=c.source_id
          where c.release=%(release)s and s.active and s.review_status='technical_checked' '''+eligibility_sql(None),
          {'release':RELEASE}).fetchone()['n']
        if eligible!=94:raise ValueError('Production eligibility differs from staging.')
        private=conn.execute("""select bool_and(relrowsecurity and not has_table_privilege('anon',c.oid,'SELECT,INSERT,UPDATE,DELETE')
          and not has_table_privilege('authenticated',c.oid,'SELECT,INSERT,UPDATE,DELETE')) as ok from pg_class c
          join pg_namespace n on n.oid=c.relnamespace where n.nspname='ipshakti' and c.relkind='r'
          and c.relname in ('sources','chunks','knowledge_documents','knowledge_snapshots','knowledge_versions','knowledge_tables')""").fetchone()['ok']
        if not private:raise ValueError('Private data boundary failed.')
        if not conn.execute("select 1 from ipshakti.knowledge_events where entity_id=%s and action='sealed'",(RELEASE,)).fetchone():
            conn.execute("insert into ipshakti.knowledge_events(entity_type,entity_id,action,details) values ('publication',%s,'sealed',%s)",
                         (RELEASE,Jsonb(seal)))
            conn.execute("insert into ipshakti.knowledge_events(entity_type,entity_id,action,details) values ('publication',%s,'promoted_from_staging',%s)",
                         (RELEASE,Jsonb({'manifest_sha256':identity(manifest),'notes':NOTE,'review_scope':'owner attestation','professional_qualification_verified':False})))
        report={'release':RELEASE,'status':'promoted_not_selected' if apply else 'rehearsal_rolled_back',
            'passages':94,'recipes':91,'existing_corpus_preserved':True,'vectors_identical_to_staging':True,
            'eligible_passages':eligible,'registry_private':private,'old_passages':before['n']}
        if apply:conn.commit()
        else:conn.rollback()
    return report


def main():
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--apply',action='store_true');args=parser.parse_args()
    manifest=json.loads((ROOT/'planning/aahara-2025/candidates.json').read_text(encoding='utf-8'))
    data,seal=export(Settings(_env_file=ROOT/'.env.staging'),manifest)
    report=promote(data,seal,manifest,Settings(_env_file=ROOT/'.env'),args.apply)
    (ROOT/'planning/aahara-2025'/('production-import.json' if args.apply else 'production-rehearsal.json')).write_text(json.dumps(report,indent=2)+'\n',encoding='utf-8')
    print(json.dumps(report))


if __name__=='__main__':main()
