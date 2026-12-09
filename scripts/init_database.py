"""Apply the dedicated app schema, only after the user identifies the target project."""
import argparse
import sys
from pathlib import Path
from urllib.parse import urlsplit, unquote

import psycopg

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from backend.config import Settings


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--project-ref', required=True, help='Reference of the user-selected new IPShakti project')
    parser.add_argument('--chat-history', action='store_true', help='Add private account-owned chat tables only')
    args = parser.parse_args()
    settings = Settings()
    if not settings.database_url:
        raise SystemExit('Set DATABASE_URL in .env first.')
    uri = urlsplit(settings.database_url)
    username = unquote(uri.username or '')
    project_matches = uri.hostname == f'db.{args.project_ref}.supabase.co' or (
        (uri.hostname or '').endswith('.pooler.supabase.com') and username == f'postgres.{args.project_ref}')
    if not project_matches:
        raise SystemExit('Database connection does not match the selected project reference. No changes made.')
    try:
        with psycopg.connect(settings.database_url, sslmode='require', connect_timeout=15) as conn:
            existing = conn.execute("select table_schema, table_name from information_schema.tables where table_schema='ipshakti'").fetchall()
            print(f'Inspected target project: {len(existing)} existing IPShakti tables.', flush=True)
            conn.execute((ROOT / 'database' / ('chat_history.sql' if args.chat_history else 'schema.sql')).read_text(encoding='utf-8'))
            if args.chat_history:
                conn.execute((ROOT/'database/chat_tools.sql').read_text(encoding='utf-8'))
                invalid=conn.execute('select count(*) from ipshakti.chat_turns where length(btrim(question)) not between 1 and 3000').fetchone()[0]
                if not invalid:conn.execute('alter table ipshakti.chat_turns validate constraint chat_turns_question_check')
                else:print(f'Preserved {invalid} legacy non-conforming questions; new writes use the updated constraint.')
            vector_version = conn.execute("select extversion from pg_extension where extname='vector'").fetchone()[0]
            print(f'Private schema applied. pgvector {vector_version}; transaction committed on successful exit.')
    except Exception as exc:
        raise SystemExit(f'Database initialization failed ({type(exc).__name__}); no credential details printed.') from None


if __name__ == '__main__':
    main()
