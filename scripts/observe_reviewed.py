"""Refresh only a sealed staging package. Each observation commits independently."""
import argparse
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from backend.config import Settings
from backend.monitor import observe
from backend.repository import Repository


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('digest')
    parser.add_argument('--record',action='store_true')
    args = parser.parse_args()
    settings = Settings(_env_file=ROOT/'.env.staging')
    if settings.app_env!='staging' or not settings.knowledge_enabled:
        parser.error('Requires isolated staging knowledge registry.')
    repo = Repository(settings)
    try:
        with repo.pool.connection() as conn:
            rows = conn.execute("""select distinct member->>'snapshot_id' as snapshot
                from ipshakti.review_manifests m, jsonb_array_elements(m.payload->'members') member
                where m.digest=%s""",(args.digest,)).fetchall()
        if not rows:
            parser.error('Unknown package.')
        alert = False
        for row in rows:
            with repo.pool.connection() as conn:
                outcome = observe(conn,row['snapshot']) if args.record else 'dry_run'
                print(row['snapshot'],outcome)
                alert |= outcome not in ('unchanged','dry_run')
        if alert:
            raise SystemExit(1)
    finally:
        repo.close()


if __name__=='__main__':
    main()
