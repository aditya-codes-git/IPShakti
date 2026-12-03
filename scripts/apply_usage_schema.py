from pathlib import Path
from backend.config import Settings
import psycopg
settings = Settings()
with psycopg.connect(settings.database_url, sslmode='require') as conn:
    conn.execute(Path('database/usage.sql').read_text())
    print('RLS:', conn.execute("select relrowsecurity from pg_class where oid='ipshakti.provider_usage'::regclass").fetchone()[0])
