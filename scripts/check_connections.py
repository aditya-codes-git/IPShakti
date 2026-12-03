"""Read-only connection diagnostics. Never print keys, passwords or connection URIs."""
import json
import sys
from pathlib import Path
from urllib.parse import urlsplit, unquote

import httpx
import psycopg

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from backend.config import Settings


def main():
    settings = Settings()
    uri = urlsplit(settings.database_url)
    secrets = [s for s in [settings.database_url, settings.gemini_api_key, uri.password, unquote(uri.password or '')] if s]

    def safe(message):
        result = str(message)
        for secret in secrets:
            result = result.replace(secret, '[REDACTED]')
        return result[:500]

    print('Database host type:', 'pooler' if 'pooler' in (uri.hostname or '') else 'direct', 'port:', uri.port or 5432, flush=True)
    try:
        with psycopg.connect(settings.database_url, sslmode='require', connect_timeout=15) as conn:
            print('Database SELECT 1:', conn.execute('select 1').fetchone()[0], flush=True)
    except Exception as exc:
        print('Database diagnostic:', type(exc).__name__, safe(exc), flush=True)
    if settings.gemini_api_key:
        try:
            response = httpx.get(f'https://generativelanguage.googleapis.com/v1beta/models/{settings.gemini_model}',
                                 headers={'x-goog-api-key': settings.gemini_api_key}, timeout=20)
            print('Gemini model metadata HTTP:', response.status_code, flush=True)
            if not response.is_success:
                print('Gemini diagnostic:', safe(response.json().get('error', {}).get('message', 'No provider message')), flush=True)
            else:
                print('Gemini supported methods:', response.json().get('supportedGenerationMethods', []), flush=True)
        except Exception as exc:
            print('Gemini metadata diagnostic:', type(exc).__name__, safe(exc), flush=True)


if __name__ == '__main__':
    main()
