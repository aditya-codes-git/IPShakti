"""Apply only the additive research schema to the explicitly named staging project."""
from pathlib import Path
from urllib.parse import unquote, urlparse
import psycopg
from dotenv import dotenv_values

ROOT = Path(__file__).resolve().parents[1]
STAGING_PROJECT = 'raduqtmoskgtedxikbgp'


def main():
    values = dotenv_values(ROOT / '.env.staging')
    url = values.get('DATABASE_URL', '')
    parsed = urlparse(url)
    username = unquote(parsed.username or '')
    if values.get('APP_ENV') != 'staging' or STAGING_PROJECT not in values.get('SUPABASE_URL', ''):
        raise SystemExit('Staging project/environment mismatch. No migration applied.')
    direct = parsed.hostname == f'db.{STAGING_PROJECT}.supabase.co'
    pooled = (parsed.hostname or '').endswith('.pooler.supabase.com') and username == f'postgres.{STAGING_PROJECT}'
    if not (direct or pooled):
        raise SystemExit('Database URL does not identify the staging project. No migration applied.')
    try:
        with psycopg.connect(url, sslmode='require', connect_timeout=15) as connection:
            connection.execute((ROOT / 'database/research_workspaces.sql').read_text(encoding='utf-8'))
            count = connection.execute("select count(*) from information_schema.tables where table_schema='ipshakti' and table_name in ('research_workspaces','workspace_conversations','research_findings','research_tasks')").fetchone()[0]
            assert count == 4
        print('Staging only: four private research tables verified. Migration committed.')
    except Exception as error:
        raise SystemExit(f'Migration failed ({type(error).__name__}); no credential details logged.') from None


if __name__ == '__main__':
    main()
