"""Apply only additive reviewer support and expanded topic vocabulary on confirmed staging."""
import argparse
from backend.config import Settings
from backend.repository import Repository
from scripts.stage_intake import ROOT


def state(conn):
    return conn.execute("""select count(*) n,md5(string_agg(id||md5(content||embedding::text),''
                           order by id)) fingerprint from ipshakti.chunks""").fetchone()


def install(conn):
    conn.execute("set local lock_timeout='4s'")
    conn.execute("select pg_advisory_xact_lock(hashtext('ipshakti stage2 migration'))")
    before=state(conn)
    for filename in ('expand_source_topics','review_search','reviewed_release'):
        conn.execute((ROOT/'database'/(filename+'.sql')).read_text(encoding='utf8'))
    if state(conn)!=before:
        raise RuntimeError('Serving chunks changed')
    return before


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--apply',action='store_true')
    args=parser.parse_args()
    settings=Settings(_env_file=ROOT/'.env.staging')
    if settings.app_env!='staging' or settings.staging_project_ref!='raduqtmoskgtedxikbgp':
        raise SystemExit('Confirmed staging required')
    repo=Repository(settings)
    try:
        with repo.pool.connection() as conn,conn.transaction(force_rollback=not args.apply):
            print(install(conn))
        print('applied' if args.apply else 'rolled back')
    finally:
        repo.close()
