"""Staging-only DB boundary and source-revocation proof. All writes roll back."""
from contextlib import contextmanager
from datetime import datetime, timezone
import json
from pathlib import Path
import sys
from types import SimpleNamespace

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
import psycopg
from psycopg.rows import dict_row
from backend.config import Settings
from backend.repository import Repository


def main():
    settings=Settings(_env_file=ROOT/'.env.staging')
    if settings.app_env!='staging':raise SystemExit('Isolated staging required.')
    conn=psycopg.connect(settings.database_url,sslmode='require',connect_timeout=12,row_factory=dict_row)
    try:
        tables=conn.execute("""select tablename,rowsecurity from pg_tables where schemaname='ipshakti'""").fetchall()
        unsafe=[]
        for role in ('anon','authenticated'):
            access=conn.execute("select has_schema_privilege(%s,'ipshakti','USAGE') as allowed",(role,)).fetchone()['allowed']
            if access:unsafe.append({'role':role,'permission':'schema_usage'})
            for table in tables:
                allowed=conn.execute("select has_table_privilege(%s,%s,'SELECT,INSERT,UPDATE,DELETE') as allowed",
                    (role,'ipshakti.'+table['tablename'])).fetchone()['allowed']
                if allowed:unsafe.append({'role':role,'table':table['tablename'],'permission':'table_access'})
        @contextmanager
        def connection():
            with conn.transaction():yield conn
        repo=Repository(settings);repo._pool=SimpleNamespace(connection=connection)
        before=repo.count();inventory=repo.source_inventory()
        candidate=next(row for row in inventory if row['eligible_passages']>0)
        conn.execute('update ipshakti.sources set active=false where id=%s',(candidate['id'],))
        after=repo.count()
        checks={'private_roles_have_no_direct_access':not unsafe,
            'all_private_tables_rls_enabled':all(table['rowsecurity'] for table in tables),
            'inventory_matches_eligible_count':before==sum(row['eligible_passages'] for row in inventory),
            'readiness_excludes_revoked_source':after==before-candidate['eligible_passages']}
        result={'checked_at':datetime.now(timezone.utc).isoformat(),'checks':checks,'passed':all(checks.values()),
            'private_tables_checked':len(tables),'eligible_before':before,'eligible_during_rollback_probe':after,
            'permission_findings':unsafe,
            'scope':'Isolated staging transaction; source deactivation rolled back. No production writes or persistent source changes. Does not prove every account or Auth lifecycle property.'}
    finally:conn.rollback();conn.close()
    path=ROOT/'planning/stage7/database-check.json';path.parent.mkdir(parents=True,exist_ok=True)
    path.write_text(json.dumps(result,indent=2),encoding='utf-8')
    print(json.dumps({'passed':result['passed'],'checks':checks,'report':str(path)}))
    if not result['passed']:raise SystemExit(1)


if __name__=='__main__':main()
